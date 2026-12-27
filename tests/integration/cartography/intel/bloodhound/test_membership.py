import pytest

from cartography.intel.bloodhound import sync
from tests.data.bloodhound.collection import OTHER
from tests.data.bloodhound.collection import SID
from tests.data.bloodhound.collection import snapshot
from tests.data.bloodhound.collection import write_zip
from tests.integration.util import check_nodes
from tests.integration.util import check_rels


@pytest.fixture(autouse=True)
def clear_ad(neo4j_session):
    neo4j_session.run("MATCH (n:ADObject) DETACH DELETE n").consume()


def test_domain_admins(neo4j_session, tmp_path):
    # Arrange
    source = write_zip(tmp_path / "ad.zip", snapshot())

    # Act
    sync(neo4j_session, source, 1)

    # Assert
    assert check_nodes(neo4j_session, "ADDomain", ["id"]) == {(SID,)}
    assert check_rels(
        neo4j_session, "ADDomain", "id", "ADObject", "id", "RESOURCE"
    ) == {(SID, f"{SID}-{rid}") for rid in (512, 513, 515, 1100, 1101, 1200)}
    rows = neo4j_session.run(
        """
        MATCH (p:ADObject)-[r:MEMBER_OF]->(g:ADGroup)
        RETURN p.id, g.id, r.is_primary_group
    """
    )
    assert {tuple(row) for row in rows} == {
        (f"{SID}-1100", f"{SID}-1200", False),
        (f"{SID}-1200", f"{SID}-512", False),
        (f"{SID}-1101", f"{SID}-512", False),
        (f"{SID}-1100", f"{SID}-513", True),
        (f"{SID}-1101", f"{SID}-515", True),
    }
    assert (
        set(
            neo4j_session.run(
                """
        MATCH (p:ADObject)-[:MEMBER_OF*1..]->(:ADGroup {id: $admins})
        WHERE p:ADUser OR p:ADComputer
        RETURN DISTINCT p.name
    """,
                admins=f"{SID}-512",
            ).value()
        )
        == {"ALICE@EXAMPLE.TEST", "PC.EXAMPLE.TEST"}
    )
    assert check_nodes(
        neo4j_session, "ADUser", ["email", "userpassword", "source_uri"]
    ) == {("alice@example.test", None, f"{source}!20261012143015_users.json")}


def test_reimport_and_primary_group_precedence(neo4j_session, tmp_path):
    # Arrange
    data = snapshot()
    data["groups"][2]["Members"] = data["groups"][1]["Members"]
    source = write_zip(tmp_path / "ad.zip", data)
    sync(neo4j_session, source, 1)

    # Act
    sync(neo4j_session, source, 2)

    # Assert
    assert neo4j_session.run("MATCH (n:ADObject) RETURN count(n)").value() == [7]
    assert neo4j_session.run(
        "MATCH (:ADObject)-[r:MEMBER_OF]->() RETURN count(r)"
    ).value() == [5]
    assert (
        neo4j_session.run(
            """
        MATCH (:ADUser)-[r:MEMBER_OF]->(:ADGroup {id: $id})
        RETURN r.is_primary_group
    """,
            id=f"{SID}-513",
        ).value()
        == [True]
    )


def test_cleanup_is_domain_scoped(neo4j_session, tmp_path):
    # Arrange
    path = tmp_path / "ad.zip"
    sync(neo4j_session, write_zip(path, snapshot(OTHER)), 1)
    data = snapshot()
    sync(neo4j_session, write_zip(path, data), 2)
    data["groups"][1]["Members"] = []
    data["computers"] = []
    data["users"][0]["PrimaryGroupSID"] = f"{SID}-512"

    # Act
    sync(neo4j_session, write_zip(path, data), 3)

    # Assert
    assert check_nodes(neo4j_session, "ADComputer", ["id"]) == {(f"{OTHER}-1101",)}
    assert check_rels(neo4j_session, "ADUser", "id", "ADGroup", "id", "MEMBER_OF") == {
        (f"{SID}-1100", f"{SID}-512"),
        (f"{OTHER}-1100", f"{OTHER}-1200"),
        (f"{OTHER}-1100", f"{OTHER}-513"),
    }


def test_invalid_last_file_leaves_previous_snapshot(neo4j_session, tmp_path):
    # Arrange
    path = tmp_path / "ad.zip"
    data = snapshot()
    sync(neo4j_session, write_zip(path, data), 1)
    data["groups"][-1]["Members"] = None

    # Act
    with pytest.raises(ValueError, match="Members"):
        sync(neo4j_session, write_zip(path, data), 2)

    # Assert
    assert check_nodes(neo4j_session, "ADObject", ["lastupdated"]) == {(1,)}
    assert neo4j_session.run(
        "MATCH (:ADObject)-[r:MEMBER_OF]->() RETURN count(r)"
    ).value() == [5]


def test_member_from_previously_imported_domain(neo4j_session, tmp_path):
    # Arrange
    path = tmp_path / "ad.zip"
    sync(neo4j_session, write_zip(path, snapshot(OTHER)), 1)
    data = snapshot()
    data["groups"][1]["Members"] = [
        {"ObjectIdentifier": f"{OTHER}-1100", "ObjectType": "User"}
    ]

    # Act
    sync(neo4j_session, write_zip(path, data), 2)

    # Assert
    assert check_rels(neo4j_session, "ADUser", "id", "ADGroup", "id", "MEMBER_OF") == {
        (f"{SID}-1100", f"{SID}-513"),
        (f"{OTHER}-1100", f"{SID}-1200"),
        (f"{OTHER}-1100", f"{OTHER}-1200"),
        (f"{OTHER}-1100", f"{OTHER}-513"),
    }


def test_two_domains_in_one_archive(neo4j_session, tmp_path):
    # Arrange
    path = tmp_path / "domains.zip"
    data = snapshot()
    for kind, rows in snapshot(OTHER).items():
        data[kind].extend(rows)
    data["domains"].insert(
        0, {"ObjectIdentifier": SID, "Properties": {"collected": True}}
    )
    sync(neo4j_session, write_zip(path, data), 1)
    assert check_nodes(neo4j_session, "ADDomain", ["id"]) == {(SID,), (OTHER,)}
    assert neo4j_session.run(
        "MATCH (:ADObject)-[r:MEMBER_OF]->() RETURN count(r)"
    ).value() == [10]
    data["groups"][1]["Members"] = []
    data["computers"].pop()

    # Act
    sync(neo4j_session, write_zip(path, data), 2)

    # Assert
    assert check_nodes(neo4j_session, "ADComputer", ["id"]) == {(f"{SID}-1101",)}
    assert check_rels(neo4j_session, "ADUser", "id", "ADGroup", "id", "MEMBER_OF") == {
        (f"{SID}-1100", f"{SID}-513"),
        (f"{OTHER}-1100", f"{OTHER}-1200"),
        (f"{OTHER}-1100", f"{OTHER}-513"),
    }


def test_uncollected_domain_is_not_cleaned(neo4j_session, tmp_path):
    # Arrange
    path = tmp_path / "domains.zip"
    sync(neo4j_session, write_zip(path, snapshot(OTHER)), 1)
    data = snapshot()
    data["domains"].append(
        {"ObjectIdentifier": OTHER, "Properties": {"collected": False}}
    )

    # Act
    sync(neo4j_session, write_zip(path, data), 2)

    # Assert
    assert check_nodes(neo4j_session, "ADUser", ["id", "lastupdated"]) == {
        (f"{SID}-1100", 2),
        (f"{OTHER}-1100", 1),
    }


@pytest.mark.parametrize("member_first", [False, True])
def test_cross_domain_membership_cleanup(neo4j_session, tmp_path, member_first):
    # Arrange
    path = tmp_path / "domains.zip"
    data = snapshot()
    data["groups"][1]["Members"] = [
        {"ObjectIdentifier": f"{OTHER}-1100", "ObjectType": "User"}
    ]
    for kind, rows in snapshot(OTHER).items():
        data[kind].extend(rows)
    if member_first:
        data["domains"].reverse()
    query = """
        MATCH (:ADUser {id: $user})-[r:MEMBER_OF]->(:ADGroup {id: $group})
        RETURN r._sub_resource_label, r._sub_resource_id, r.is_primary_group
    """
    params = {"user": f"{OTHER}-1100", "group": f"{SID}-1200"}

    # Act
    sync(neo4j_session, write_zip(path, data), 1)
    sync(neo4j_session, write_zip(path, snapshot(OTHER)), 2)

    # Assert
    assert neo4j_session.run(query, params).values() == [["ADDomain", SID, False]]

    # Only the sub-resource reporting the membership can expire the edge.
    sync(neo4j_session, write_zip(path, snapshot()), 3)
    assert neo4j_session.run(query, params).values() == []
