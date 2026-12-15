import copy
import json

import pytest

from cartography.intel.common.object_store import LocalReportReader
from cartography.intel.github import personal_access_token_snapshots as snapshots
from tests.data.github.personal_access_tokens import GHES_SERVER_URL
from tests.data.github.personal_access_tokens import GHES_TOKEN_SNAPSHOT


def _get(tmp_path, documents):
    for name, document in documents.items():
        (tmp_path / name).write_text(json.dumps(document))
    with LocalReportReader(str(tmp_path)) as reader:
        return snapshots.get(reader)


def _with(**changes):
    snapshot = copy.deepcopy(GHES_TOKEN_SNAPSHOT)
    snapshot.update(changes)
    return snapshot


def _with_token(**changes):
    snapshot = copy.deepcopy(GHES_TOKEN_SNAPSHOT)
    snapshot["personal_access_tokens"][0].update(changes)
    return snapshot


def test_get_keeps_the_newest_snapshot_of_each_instance(tmp_path):
    # Arrange
    newer = _with(collected_at="2026-12-02T02:00:00Z", personal_access_tokens=[])
    other = _with(server_url="https://ghes2.example.com")

    # Act
    result = _get(
        tmp_path, {"old.json": GHES_TOKEN_SNAPSHOT, "new.json": newer, "b.json": other}
    )

    # Assert
    assert result == {GHES_SERVER_URL: newer, "https://ghes2.example.com": other}


@pytest.mark.parametrize(
    "document",
    [
        _with(status="partial"),
        _with(schema_version="2.0"),
        _with(provider="onepassword"),
        ["not", "a", "snapshot"],
        _with(personal_access_tokens=None),
        _with(collected_at="not-a-timestamp"),
        _with(collected_at="2026-12-02T02:00:00"),
        _with(server_url=""),
        _with(server_url="ghes.example.com"),
        _with_token(id="501"),
        _with_token(scopes="repo"),
        _with_token(owner={"login": "hjsimpson"}),
        {
            **GHES_TOKEN_SNAPSHOT,
            "personal_access_tokens": [{"id": 503, "scopes": [], "created_at": None}],
        },
        _with_token(expires_at="2027-02-03T04:05:06"),
    ],
)
def test_get_rejects_snapshots_that_cannot_be_trusted(tmp_path, document):
    # Act and assert
    with pytest.raises(snapshots.SnapshotError, match="bad.json"):
        _get(tmp_path, {"good.json": GHES_TOKEN_SNAPSHOT, "bad.json": document})


def test_get_requires_a_snapshot(tmp_path):
    # Act and assert
    with pytest.raises(snapshots.SnapshotError, match="No GitHub Enterprise Server"):
        _get(tmp_path, {})
