import json
from pathlib import Path

import pytest

from cartography.intel.common.object_store import LocalReportReader
from cartography.intel.trufflehog import sync_trufflehog_from_report_reader
from tests.data.trufflehog import AWS_ACCESS_KEY_ID
from tests.data.trufflehog import AWS_RESULT
from tests.data.trufflehog import AWS_SECRET_ACCESS_KEY
from tests.data.trufflehog import GITHUB_RESULT
from tests.data.trufflehog import GITHUB_TOKEN
from tests.data.trufflehog import IMAGE_DIGEST
from tests.data.trufflehog import OTHER_IMAGE_DIGEST
from tests.data.trufflehog import OTHER_IMAGE_RESULT
from tests.data.trufflehog import TAG_ONLY_RESULT
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_UPDATE_TAG_2 = 123456790


def _seed_graph(neo4j_session) -> None:
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        """
        UNWIND $digests AS digest
        MERGE (i:Image {id: digest})
        SET i._ont_digest = digest
        """,
        digests=[IMAGE_DIGEST, OTHER_IMAGE_DIGEST],
    )
    neo4j_session.run(
        """
        MERGE (k:AWSAccountAccessKey {id: $key_id})
        SET k.accesskeyid = $key_id
        """,
        key_id=AWS_ACCESS_KEY_ID,
    )


def _write_report(directory: Path, name: str, results: list[dict]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        "".join(json.dumps(result) + "\n" for result in results),
    )


def _sync(neo4j_session, directory: Path, update_tag: int) -> None:
    sync_trufflehog_from_report_reader(
        neo4j_session,
        LocalReportReader(str(directory)),
        update_tag,
    )


def test_sync_links_findings_to_images_and_access_keys(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(
        tmp_path,
        "api.json",
        [AWS_RESULT, GITHUB_RESULT, TAG_ONLY_RESULT],
    )
    _write_report(tmp_path, "worker.json", [OTHER_IMAGE_RESULT])

    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    assert check_nodes(
        neo4j_session,
        "TruffleHogFinding",
        [
            "detector_name",
            "verified",
            "verification_error",
            "file_path",
            "image_digest",
            "aws_access_key_id",
            "arn",
        ],
    ) == {
        (
            "AWS",
            True,
            None,
            "/app/.env",
            IMAGE_DIGEST,
            AWS_ACCESS_KEY_ID,
            "arn:aws:iam::123456789012:user/deploy",
        ),
        (
            "Github",
            False,
            "context deadline exceeded",
            "image-metadata:history:4:created-by",
            IMAGE_DIGEST,
            None,
            None,
        ),
        (
            "Github",
            False,
            "context deadline exceeded",
            "/srv/config.yaml",
            OTHER_IMAGE_DIGEST,
            None,
            None,
        ),
    }
    assert check_rels(
        neo4j_session,
        "TruffleHogFinding",
        "detector_name",
        "Image",
        "_ont_digest",
        "AFFECTS",
    ) == {
        ("AWS", IMAGE_DIGEST),
        ("Github", IMAGE_DIGEST),
        ("Github", OTHER_IMAGE_DIGEST),
    }
    assert check_rels(
        neo4j_session,
        "TruffleHogFinding",
        "file_path",
        "AWSAccountAccessKey",
        "accesskeyid",
        "AFFECTS",
    ) == {("/app/.env", AWS_ACCESS_KEY_ID)}
    assert check_nodes(
        neo4j_session,
        "SecurityIssue",
        ["_ont_source", "_ont_title", "_ont_type"],
    ) == {
        ("trufflehog", "AWS credential", "AWS"),
        ("trufflehog", "Github credential", "Github"),
    }


def test_sync_never_stores_raw_secrets(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])

    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    stored_values = [
        str(value)
        for record in neo4j_session.run(
            "MATCH (f:TruffleHogFinding) RETURN properties(f) AS props",
        )
        for value in record["props"].values()
    ]
    assert stored_values
    for secret in (AWS_SECRET_ACCESS_KEY, GITHUB_TOKEN):
        assert not any(secret in value for value in stored_values)


def test_cleanup_removes_findings_no_longer_reported(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    _write_report(tmp_path, "api.json", [AWS_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert check_nodes(neo4j_session, "TruffleHogFinding", ["detector_name"]) == {
        ("AWS",),
    }


@pytest.mark.parametrize(
    ("removed_images", "expected"),
    [
        ([], {("AWS", IMAGE_DIGEST), ("Github", OTHER_IMAGE_DIGEST)}),
        ([OTHER_IMAGE_DIGEST], {("AWS", IMAGE_DIGEST)}),
    ],
    ids=["scan-failed", "image-removed"],
)
def test_cleanup_keeps_findings_of_unreported_images_still_in_graph(
    neo4j_session, tmp_path, removed_images, expected
):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT])
    _write_report(tmp_path, "worker.json", [OTHER_IMAGE_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    (tmp_path / "worker.json").unlink()
    neo4j_session.run(
        "MATCH (i:Image) WHERE i._ont_digest IN $digests DETACH DELETE i",
        digests=removed_images,
    )
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert (
        check_nodes(
            neo4j_session, "TruffleHogFinding", ["detector_name", "image_digest"]
        )
        == expected
    )


def test_unreadable_report_keeps_previous_findings(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    (tmp_path / "api.json").write_text("not json\n")
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert check_nodes(neo4j_session, "TruffleHogFinding", ["detector_name"]) == {
        ("AWS",),
        ("Github",),
    }
