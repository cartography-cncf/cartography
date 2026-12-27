"""Partial collections update only the property groups they collected."""

import pytest

from cartography.intel.bloodhound import sync
from cartography.intel.bloodhound.parser import CollectionMethod
from cartography.intel.common.object_store import LocalReportReader
from tests.data.bloodhound import collection as fixture


def _sync(session, path, data, tag, methods=fixture.ALL_METHODS):
    archive = fixture.write_zip(path, data, methods=methods)
    sync(session, LocalReportReader(str(archive)), tag)


@pytest.mark.parametrize(
    "methods",
    [CollectionMethod.GROUP, CollectionMethod.ACL, CollectionMethod.OBJECT_PROPS],
)
def test_partial_collection_preserves_other_property_groups(
    neo4j_session, tmp_path, methods
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    data = fixture.collection()
    data["users"][0]["IsACLProtected"] = True
    _sync(neo4j_session, tmp_path / "initial.zip", data, 1)
    alice = data["users"][0]
    alice["IsACLProtected"] = False
    if methods == CollectionMethod.OBJECT_PROPS:
        alice["Properties"]["enabled"] = False
        alice["Properties"]["email"] = None
        alice["Properties"]["pwdlastset"] = None
    else:
        for objects in data.values():
            for obj in objects:
                obj["Properties"] = {
                    key: value
                    for key, value in obj["Properties"].items()
                    if key
                    in (
                        "name",
                        "domain",
                        "domainsid",
                        "distinguishedname",
                        "samaccountname",
                    )
                }
    if methods != CollectionMethod.GROUP:
        for data_type in ("users", "computers"):
            for obj in data[data_type]:
                obj["PrimaryGroupSID"] = None

    # Act
    _sync(neo4j_session, tmp_path / "partial.zip", data, 2, int(methods))

    # Assert
    actual = neo4j_session.run(
        "MATCH (u:ADUser {id: $id}) RETURN properties(u) AS props", id=fixture.ALICE_SID
    ).single()["props"]
    assert actual["lastupdated"] == 2
    assert actual["primarygroupsid"] == fixture.DOMAIN_USERS_SID
    assert actual["isaclprotected"] is (methods != CollectionMethod.ACL)
    if methods == CollectionMethod.OBJECT_PROPS:
        assert actual["enabled"] is False
        assert "email" not in actual
        assert "pwdlastset" not in actual
        assert "_ont_email" not in actual
        assert actual["_ont_active"] is False
    else:
        assert actual["enabled"] is True
        assert actual["email"] == "alice@example.test"
        assert actual["pwdlastset"] is not None
        assert actual["_ont_email"] == "alice@example.test"
        assert actual["_ont_active"] is True
