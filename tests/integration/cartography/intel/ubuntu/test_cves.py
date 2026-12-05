from unittest.mock import patch

import pytest
from requests.exceptions import RetryError

import cartography.intel.ubuntu.cves
import cartography.intel.ubuntu.feed
import tests.data.ubuntu.cves
from tests.integration.util import check_nodes

TEST_UPDATE_TAG = 123456789
TEST_API_URL = "https://fake-ubuntu-api.example.com"


def _load_feed(neo4j_session):
    """Load the feed node so that CVE sub-resource relationships can be created."""
    cartography.intel.ubuntu.feed.sync(
        neo4j_session,
        TEST_API_URL,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )


@patch.object(
    cartography.intel.ubuntu.cves,
    "_fetch_cves",
    return_value=iter([tests.data.ubuntu.cves.UBUNTU_CVES_RESPONSE]),
)
def test_sync_ubuntu_cves(mock_api, neo4j_session):
    """
    Ensure that CVE nodes are created with correct properties, the extra CVE label,
    and CVSS v3 fields are populated from nested impact data.
    """
    neo4j_session.run("MATCH (s:UbuntuSyncMetadata) DETACH DELETE s")
    _load_feed(neo4j_session)
    cartography.intel.ubuntu.cves.sync(
        neo4j_session,
        TEST_API_URL,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    expected_nodes = {
        ("USV|CVE-2024-1234", "CVE-2024-1234", "high", 8.1),
        ("USV|CVE-2024-5678", "CVE-2024-5678", "medium", 5.3),
        ("USV|CVE-2024-9999", "CVE-2024-9999", "low", 3.7),
    }
    assert (
        check_nodes(neo4j_session, "UbuntuCVE", ["id", "cve_id", "priority", "cvss3"])
        == expected_nodes
    )

    assert check_nodes(neo4j_session, "CVE", ["id"]) == {
        ("USV|CVE-2024-1234",),
        ("USV|CVE-2024-5678",),
        ("USV|CVE-2024-9999",),
    }

    record = neo4j_session.run(
        "MATCH (n:UbuntuCVE {id: 'USV|CVE-2024-1234'}) "
        "RETURN n.cve_id, n.attack_vector, n.attack_complexity, "
        "n.base_score, n.base_severity, "
        "n._ont_cve_id, n._ont_attack_vector, n._ont_attack_complexity, "
        "n._ont_base_score, n._ont_base_severity, "
        "n._ont_published_date, n._ont_last_modified_date, n._ont_vuln_status, "
        "n._ont_source",
    ).single()
    assert record["n.cve_id"] == "CVE-2024-1234"
    assert record["n.attack_vector"] == "NETWORK"
    assert record["n.attack_complexity"] == "LOW"
    assert record["n.base_score"] == 8.1
    assert record["n.base_severity"] == "HIGH"
    assert record["n._ont_cve_id"] == "CVE-2024-1234"
    assert record["n._ont_attack_vector"] == "NETWORK"
    assert record["n._ont_attack_complexity"] == "LOW"
    assert record["n._ont_base_score"] == 8.1
    assert record["n._ont_base_severity"] == "high"
    assert record["n._ont_published_date"] == "2024-01-15T10:30:00"
    assert record["n._ont_last_modified_date"] == "2024-02-01T14:22:00"
    assert record["n._ont_vuln_status"] == "open"
    assert record["n._ont_source"] == "ubuntu"

    record = neo4j_session.run(
        "MATCH (n:UbuntuCVE {id: 'USV|CVE-2024-9999'}) RETURN n.attack_vector, n.base_score",
    ).single()
    assert record["n.attack_vector"] is None
    assert record["n.base_score"] is None


@patch.object(
    cartography.intel.ubuntu.cves,
    "_fetch_cves",
    return_value=iter([tests.data.ubuntu.cves.UBUNTU_CVES_RESPONSE]),
)
def test_sync_metadata_full_sync(mock_api, neo4j_session):
    """
    After a full sync, metadata should have full_sync_complete=True, offset reset
    to 0, and the watermark set to the max updated_at across all loaded CVEs.
    """
    neo4j_session.run("MATCH (s:UbuntuSyncMetadata) DETACH DELETE s")
    neo4j_session.run("MATCH (n:UbuntuCVE) DETACH DELETE n")
    _load_feed(neo4j_session)
    cartography.intel.ubuntu.cves.sync(
        neo4j_session,
        TEST_API_URL,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    mock_api.assert_called_once_with(TEST_API_URL, start_offset=0)

    record = neo4j_session.run(
        "MATCH (s:UbuntuSyncMetadata {id: 'UbuntuCVE_sync_metadata'}) "
        "RETURN s.last_updated_at AS last_updated_at, "
        "       s.full_sync_complete AS full_sync_complete, "
        "       s.full_sync_offset AS full_sync_offset",
    ).single()
    assert record["last_updated_at"] == "2024-03-25T12:00:00"
    assert record["full_sync_complete"] is True
    assert record["full_sync_offset"] == 0


@patch.object(
    cartography.intel.ubuntu.cves,
    "_fetch_cves",
    return_value=iter([tests.data.ubuntu.cves.UBUNTU_CVES_RESPONSE]),
)
def test_sync_incremental(mock_api, neo4j_session):
    """
    When full_sync_complete is True, sync takes the incremental path and only
    advances the watermark after all pages are processed.
    """
    neo4j_session.run("MATCH (s:UbuntuSyncMetadata) DETACH DELETE s")
    neo4j_session.run("MATCH (n:UbuntuCVE) DETACH DELETE n")
    _load_feed(neo4j_session)
    neo4j_session.run(
        """
        CREATE (s:UbuntuSyncMetadata {
            id: 'UbuntuCVE_sync_metadata',
            full_sync_complete: true,
            full_sync_offset: 0,
            last_updated_at: '2024-01-01T00:00:00'
        })
        """,
    )

    cartography.intel.ubuntu.cves.sync(
        neo4j_session,
        TEST_API_URL,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    mock_api.assert_called_once_with(
        TEST_API_URL,
        since="2024-01-01T00:00:00",
        start_offset=0,
    )

    expected_nodes = {
        ("USV|CVE-2024-1234", "high", 8.1),
        ("USV|CVE-2024-5678", "medium", 5.3),
        ("USV|CVE-2024-9999", "low", 3.7),
    }
    assert (
        check_nodes(neo4j_session, "UbuntuCVE", ["id", "priority", "cvss3"])
        == expected_nodes
    )

    record = neo4j_session.run(
        "MATCH (s:UbuntuSyncMetadata {id: 'UbuntuCVE_sync_metadata'}) "
        "RETURN s.last_updated_at AS last_updated_at, "
        "       s.full_sync_complete AS full_sync_complete",
    ).single()
    assert record["last_updated_at"] == "2024-03-25T12:00:00"
    assert record["full_sync_complete"] is True


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeUbuntuAPI:
    """
    In-memory stand-in for `GET /security/cves.json`. It uses the real endpoint's ordering
    (`updated_at` descending, then `id` descending) and records every offset requested.
    Set `fail_at_offset` to make the next request for that offset raise `RetryError`, as the
    HTTP session does when its 5xx retries are exhausted.
    """

    def __init__(self, updated_at_by_id):
        self.updated_at_by_id = dict(updated_at_by_id)
        self.requested_offsets = []
        self.fail_at_offset = None

    def get(self, url, params, timeout):
        offset = int(params["offset"])
        limit = int(params["limit"])
        self.requested_offsets.append(offset)
        if offset == self.fail_at_offset:
            self.fail_at_offset = None
            raise RetryError("too many 504 error responses")
        ordered = sorted(
            self.updated_at_by_id.items(),
            key=lambda item: (item[1], item[0]),
            reverse=True,
        )
        page = [
            {
                "id": cve_id,
                "updated_at": updated_at,
                "priority": "low",
                "status": "active",
            }
            for cve_id, updated_at in ordered[offset : offset + limit]
        ]
        return _FakeResponse({"cves": page, "total_results": len(ordered)})


OLD_WATERMARK = "2024-01-01T00:00:00"


def _ids_with_shared_timestamps(count, group_size=7):
    """
    CVE IDs with updated_at values shared by `group_size` consecutive CVEs. The group size does
    not divide the page size, so timestamp groups straddle page boundaries.
    """
    return {
        f"CVE-2024-{i:04d}": f"2024-02-01T{i // group_size:02d}:00:00"
        for i in range(count)
    }


def _seed_incremental_state(neo4j_session):
    neo4j_session.run("MATCH (s:UbuntuSyncMetadata) DETACH DELETE s")
    neo4j_session.run("MATCH (n:UbuntuCVE) DETACH DELETE n")
    _load_feed(neo4j_session)
    neo4j_session.run(
        """
        CREATE (s:UbuntuSyncMetadata {
            id: 'UbuntuCVE_sync_metadata',
            full_sync_complete: true,
            full_sync_offset: 0,
            last_updated_at: $watermark
        })
        """,
        watermark=OLD_WATERMARK,
    )


def _sync(neo4j_session, api):
    with patch.object(cartography.intel.ubuntu.cves, "retryable_session") as session:
        session.return_value = api
        cartography.intel.ubuntu.cves.sync(
            neo4j_session,
            TEST_API_URL,
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG},
        )


def _loaded_cve_ids(neo4j_session):
    return {row[0] for row in check_nodes(neo4j_session, "UbuntuCVE", ["cve_id"])}


def _read_metadata(neo4j_session):
    return neo4j_session.run(
        "MATCH (s:UbuntuSyncMetadata {id: 'UbuntuCVE_sync_metadata'}) "
        "RETURN s.last_updated_at AS last_updated_at, "
        "       s.incremental_offset AS incremental_offset, "
        "       s.incremental_watermark AS incremental_watermark, "
        "       s.incremental_anchor AS incremental_anchor",
    ).single()


def test_incremental_checkpoints_progress_when_a_page_fails(neo4j_session):
    """
    When a page fails after retries are exhausted, the pages already loaded are checkpointed
    (next offset, newest updated_at of the pass, and the updated_at of the last record loaded)
    and the watermark is left unchanged.
    """
    _seed_incremental_state(neo4j_session)
    api = _FakeUbuntuAPI(_ids_with_shared_timestamps(100))
    api.fail_at_offset = 60

    with pytest.raises(RetryError):
        _sync(neo4j_session, api)

    metadata = _read_metadata(neo4j_session)
    assert metadata["last_updated_at"] == OLD_WATERMARK
    assert metadata["incremental_offset"] == 60
    assert metadata["incremental_watermark"] == "2024-02-01T14:00:00"
    # Sorted newest first, the last record loaded is CVE-2024-0040, in timestamp group 40 // 7 = 5.
    assert metadata["incremental_anchor"] == "2024-02-01T05:00:00"
    assert len(_loaded_cve_ids(neo4j_session)) == 60


def test_incremental_resumes_after_overlap_instead_of_restarting(neo4j_session):
    """
    Retrying after a failure at offset 60 resumes two pages earlier, at offset 20. It must not
    start over at offset 0, and it must clear the checkpoint and advance the watermark.
    """
    _seed_incremental_state(neo4j_session)
    api = _FakeUbuntuAPI(_ids_with_shared_timestamps(100))
    api.fail_at_offset = 60
    with pytest.raises(RetryError):
        _sync(neo4j_session, api)

    api.requested_offsets.clear()
    _sync(neo4j_session, api)

    # One request to verify the resume position, then the pages from there.
    assert api.requested_offsets == [20, 20, 40, 60, 80, 100]
    assert _loaded_cve_ids(neo4j_session) == set(api.updated_at_by_id)
    metadata = _read_metadata(neo4j_session)
    assert metadata["last_updated_at"] == "2024-02-01T14:00:00"
    assert metadata["incremental_offset"] == 0
    assert metadata["incremental_watermark"] is None
    assert metadata["incremental_anchor"] is None


def test_resume_does_not_skip_same_timestamp_cves_inserted_before_the_checkpoint(
    neo4j_session,
):
    """
    A batch of CVEs sharing one timestamp is inserted ahead of the checkpoint while the sync is
    interrupted. The batch is large enough that the resumed pass starts inside it, so the pass
    never sees its first records. The resumed pass must not advance the watermark to the batch's
    timestamp, or those records would be rejected as already seen by every later run.
    """
    _seed_incremental_state(neo4j_session)
    api = _FakeUbuntuAPI(_ids_with_shared_timestamps(100))
    api.fail_at_offset = 60
    with pytest.raises(RetryError):
        _sync(neo4j_session, api)

    new_batch_updated_at = "2024-03-01T00:00:00"
    new_batch = {f"CVE-2025-{i:04d}": new_batch_updated_at for i in range(30)}
    api.updated_at_by_id.update(new_batch)

    # The resumed pass starts at offset 20, inside the new batch, so it skips the first 20 of it.
    _sync(neo4j_session, api)
    assert _read_metadata(neo4j_session)["last_updated_at"] == "2024-02-01T14:00:00"
    assert set(new_batch) - _loaded_cve_ids(neo4j_session)

    # The next pass starts at offset 0 and picks up everything newer than that watermark.
    api.requested_offsets.clear()
    _sync(neo4j_session, api)
    assert api.requested_offsets[0] == 0
    assert _loaded_cve_ids(neo4j_session) == set(api.updated_at_by_id)
    assert _read_metadata(neo4j_session)["last_updated_at"] == new_batch_updated_at


def test_resume_rewinds_when_cves_leave_the_result_set(neo4j_session):
    """
    The newest 50 CVEs leave the result set while the sync is interrupted (for example, their
    status changes), so everything shifts toward offset 0 and the saved offset now points past
    records that were never loaded. The resume must detect that and rewind instead of skipping them.
    """
    _seed_incremental_state(neo4j_session)
    api = _FakeUbuntuAPI(_ids_with_shared_timestamps(200))
    api.fail_at_offset = 160
    with pytest.raises(RetryError):
        _sync(neo4j_session, api)

    newest_first = sorted(
        api.updated_at_by_id.items(), key=lambda item: (item[1], item[0]), reverse=True
    )
    for cve_id, _ in newest_first[:50]:
        del api.updated_at_by_id[cve_id]

    api.requested_offsets.clear()
    _sync(neo4j_session, api)

    # Offset 120 is past the anchor, so the resume rewinds by 80 and starts at offset 80.
    assert api.requested_offsets[:2] == [120, 80]
    assert 0 not in api.requested_offsets
    # The 50 CVEs that left were already loaded; the 40 that were never loaded must be too.
    all_cve_ids = {f"CVE-2024-{i:04d}" for i in range(200)}
    assert _loaded_cve_ids(neo4j_session) == all_cve_ids


def test_resume_with_nothing_newer_clears_the_checkpoint(neo4j_session):
    """
    If the checkpoint no longer matches anything newer than the watermark, the sync starts over
    from offset 0, finds nothing, and must clear the checkpoint rather than resume forever.
    """
    _seed_incremental_state(neo4j_session)
    neo4j_session.run(
        "MATCH (s:UbuntuSyncMetadata {id: 'UbuntuCVE_sync_metadata'}) "
        "SET s.incremental_offset = 60, "
        "    s.incremental_watermark = '2024-02-01T14:00:00', "
        "    s.incremental_anchor = '2024-02-01T05:00:00'",
    )
    api = _FakeUbuntuAPI({})

    _sync(neo4j_session, api)

    metadata = _read_metadata(neo4j_session)
    assert metadata["last_updated_at"] == OLD_WATERMARK
    assert metadata["incremental_offset"] == 0
    assert metadata["incremental_watermark"] is None
    assert metadata["incremental_anchor"] is None
