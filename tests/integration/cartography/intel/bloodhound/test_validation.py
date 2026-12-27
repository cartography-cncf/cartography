"""Malformed collection values must be rejected before the first graph write."""

import pytest

from cartography.intel.bloodhound import sync
from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.common.object_store import LocalReportReader
from tests.data.bloodhound import collection as fixture
from tests.integration.util import check_nodes


def _sync(session, path, data, tag):
    archive = fixture.write_zip(path, data)
    sync(session, LocalReportReader(str(archive)), tag)


@pytest.mark.parametrize(
    "invalid",
    [{"nested": "object"}, [["nested"]], ["value", None], ["string", 1], 2**63],
)
def test_malformed_property_fails_before_any_graph_change(
    neo4j_session, tmp_path, invalid
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    data = fixture.collection()
    _sync(neo4j_session, tmp_path / "initial.zip", data, 1)
    original_domains = check_nodes(
        neo4j_session, "ADDomain", ["id", "functionallevel", "lastupdated"]
    )
    original_users = check_nodes(
        neo4j_session, "ADUser", ["id", "email", "lastupdated"]
    )
    data["domains"][0]["Properties"]["functionallevel"] = "2012"
    data["users"][0]["Properties"]["email"] = invalid

    # Act and assert
    expected = (
        "users.json: parse error: integer overflow"
        if isinstance(invalid, int)
        else "Malformed users object #1.*email"
    )
    with pytest.raises(BloodHoundImportError, match=expected):
        _sync(neo4j_session, tmp_path / "malformed.zip", data, 2)

    # Assert
    assert (
        check_nodes(neo4j_session, "ADDomain", ["id", "functionallevel", "lastupdated"])
        == original_domains
    )
    assert (
        check_nodes(neo4j_session, "ADUser", ["id", "email", "lastupdated"])
        == original_users
    )
