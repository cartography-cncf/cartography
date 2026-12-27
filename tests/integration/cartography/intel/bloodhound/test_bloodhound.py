import json

import pytest

from cartography.intel.bloodhound import BloodHoundImportError
from cartography.intel.bloodhound import sync
from cartography.intel.common.object_store import LocalReportReader
from tests.data.bloodhound import collection as fixture
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
NEXT_UPDATE_TAG = 123456790


def _sync(neo4j_session, path, update_tag=TEST_UPDATE_TAG):
    sync(neo4j_session, LocalReportReader(str(path)), update_tag)


@pytest.fixture(autouse=True)
def _reset_graph(neo4j_session):
    neo4j_session.run("MATCH (n:ADObject) DETACH DELETE n")


def test_sync_imports_nodes(neo4j_session, tmp_path):
    # Arrange
    archive = fixture.write_zip(tmp_path / "20261012143015_BloodHound.zip")

    # Act
    _sync(neo4j_session, archive)

    # Assert
    assert check_nodes(neo4j_session, "ADDomain", ["id", "name", "collected"]) == {
        (fixture.DOMAIN_SID, fixture.DOMAIN_NAME, True),
    }
    # objectid mirrors id on every node, as in BloodHound CE.
    mismatched = neo4j_session.run(
        "MATCH (n:ADObject) WHERE n.objectid IS NULL OR n.objectid <> n.id "
        "RETURN count(n) AS c",
    ).single()["c"]
    assert mismatched == 0
    assert check_nodes(neo4j_session, "ADUser", ["id", "samaccountname"]) == {
        (fixture.ALICE_SID, "alice"),
        (fixture.SVC_SID, "svc_app"),
    }
    assert check_rels(
        neo4j_session,
        "ADDomain",
        "id",
        "ADUser",
        "id",
        "RESOURCE",
    ) == {
        (fixture.DOMAIN_SID, fixture.ALICE_SID),
        (fixture.DOMAIN_SID, fixture.SVC_SID),
    }


def test_sync_records_provenance_and_ontology(neo4j_session, tmp_path):
    # Arrange
    archive = fixture.write_zip(tmp_path / "20261012143015_BloodHound.zip")

    # Act
    _sync(neo4j_session, archive)

    # Assert
    alice = neo4j_session.run(
        "MATCH (u:ADUser:ADObject:UserAccount {id: $id}) RETURN u",
        id=fixture.ALICE_SID,
    ).single()["u"]
    assert alice["source_uri"] == f"{archive}!20261012143015_users.json"
    assert alice["collected_at"] == fixture.COLLECTED_AT
    assert alice["collector_version"] == fixture.COLLECTOR_VERSION
    assert alice["_ont_email"] == "alice@example.test"
    assert alice["_ont_source"] == "bloodhound"
    assert "userpassword" not in alice
    assert check_nodes(neo4j_session, "Tenant", ["id"]) >= {(fixture.DOMAIN_SID,)}


def test_reimport_keeps_identity_and_removes_stale_objects(neo4j_session, tmp_path):
    # Arrange
    first = fixture.write_zip(tmp_path / "first" / "20261012143015_BloodHound.zip")
    _sync(neo4j_session, first)
    data = fixture.collection()
    data["users"] = [
        u for u in data["users"] if u["ObjectIdentifier"] != fixture.SVC_SID
    ]
    second = fixture.write_zip(
        tmp_path / "second" / "20261013090000_BloodHound.zip",
        data,
        timestamp="20261013090000",
    )

    # Act
    _sync(neo4j_session, second, NEXT_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "ADUser",
        ["id", "lastupdated", "collected_at"],
    ) == {(fixture.ALICE_SID, NEXT_UPDATE_TAG, "2026-10-13T09:00:00")}


def test_failed_import_keeps_previous_graph(neo4j_session, tmp_path):
    # Arrange
    first = fixture.write_zip(tmp_path / "first" / "20261012143015_BloodHound.zip")
    _sync(neo4j_session, first)
    data = fixture.collection()
    data.pop("users")
    users = json.dumps(fixture.document("users", fixture.collection()["users"]))
    broken = fixture.write_zip(
        tmp_path / "second" / "20261013090000_BloodHound.zip",
        data,
        timestamp="20261013090000",
        raw_members={"20261013090000_users.json": users[:-40].encode()},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="users.json"):
        _sync(neo4j_session, broken, NEXT_UPDATE_TAG)
    assert check_nodes(neo4j_session, "ADUser", ["id", "lastupdated"]) == {
        (fixture.ALICE_SID, TEST_UPDATE_TAG),
        (fixture.SVC_SID, TEST_UPDATE_TAG),
    }
    assert check_nodes(neo4j_session, "ADDomain", ["lastupdated"]) == {
        (TEST_UPDATE_TAG,)
    }


def test_empty_file_removes_stale_objects_of_its_type(neo4j_session, tmp_path):
    # Arrange
    first = fixture.write_zip(tmp_path / "first" / "20261012143015_BloodHound.zip")
    _sync(neo4j_session, first)
    data = fixture.collection()
    data["users"] = []
    second = fixture.write_zip(
        tmp_path / "second" / "20261013090000_BloodHound.zip",
        data,
        timestamp="20261013090000",
    )

    # Act
    _sync(neo4j_session, second, NEXT_UPDATE_TAG)

    # Assert
    assert check_nodes(neo4j_session, "ADUser", ["id"]) == set()


def test_duplicate_domain_records_are_merged(neo4j_session, tmp_path):
    # Arrange: a partial record without a name after the full one.
    data = fixture.collection()
    data["domains"].append(
        {
            **data["domains"][0],
            "Properties": {"domainsid": fixture.DOMAIN_SID},
            "Trusts": [],
        },
    )
    archive = fixture.write_zip(tmp_path / "20261012143015_BloodHound.zip", data)

    # Act
    _sync(neo4j_session, archive)

    # Assert
    assert (
        fixture.DOMAIN_SID,
        fixture.DOMAIN_NAME,
        "2016",
    ) in check_nodes(neo4j_session, "ADDomain", ["id", "name", "functionallevel"])


def test_cleanup_only_for_domains_with_user_data(neo4j_session, tmp_path):
    # Arrange
    data = fixture.collection()
    partner = {
        "ObjectIdentifier": fixture.PARTNER_SID,
        "Properties": {"name": fixture.PARTNER_NAME, "domainsid": fixture.PARTNER_SID},
    }
    data["domains"].append(partner)
    partner_user = f"{fixture.PARTNER_SID}-1105"
    data["users"].append(
        {
            "ObjectIdentifier": partner_user,
            "Properties": {"domainsid": fixture.PARTNER_SID, "name": "A@PARTNER.TEST"},
        }
    )
    _sync(neo4j_session, fixture.write_zip(tmp_path / "first.zip", data))
    data["users"] = data["users"][:1]

    # Act
    _sync(
        neo4j_session, fixture.write_zip(tmp_path / "second.zip", data), NEXT_UPDATE_TAG
    )

    # Assert
    assert check_rels(neo4j_session, "ADDomain", "id", "ADUser", "id", "RESOURCE") == {
        (fixture.DOMAIN_SID, fixture.ALICE_SID),
        (fixture.PARTNER_SID, partner_user),
    }
