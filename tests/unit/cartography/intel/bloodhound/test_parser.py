import datetime
import json
from pathlib import Path

import pytest

from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.bloodhound.collection import open_collection
from cartography.intel.bloodhound.collection import timestamp_from_filename
from cartography.intel.bloodhound.parser import CollectionMethod
from cartography.intel.bloodhound.parser import iter_edges
from cartography.intel.bloodhound.parser import Provenance
from cartography.intel.bloodhound.parser import transform_node
from cartography.intel.bloodhound.parser import validate_collection
from cartography.intel.common.object_store import LocalReportReader
from tests.data.bloodhound import collection as fixture

PROVENANCE = Provenance("test://source", fixture.COLLECTED_AT, "2.5.0.0")


def _validate(path: Path, collected_at: str | None = None):
    with open_collection(LocalReportReader(str(path))) as files:
        return validate_collection(files, collected_at)


def test_validate_collection_reads_zip_metadata(tmp_path):
    # Arrange
    archive = fixture.write_zip(tmp_path / "20261012143015_BloodHound.zip")

    # Act
    collection = _validate(archive)

    # Assert
    assert {f.data_type for f in collection.files} == {
        "domains",
        "users",
        "groups",
        "computers",
        "ous",
        "gpos",
        "containers",
    }
    assert collection.domains == {fixture.DOMAIN_SID: fixture.DOMAIN_NAME}
    assert collection.trust_targets == {fixture.PARTNER_SID: fixture.PARTNER_NAME}
    users_file = collection.files_of("users")[0]
    assert users_file.provenance == Provenance(
        f"{archive}!20261012143015_users.json",
        fixture.COLLECTED_AT,
        fixture.COLLECTOR_VERSION,
    )


def test_validate_collection_accepts_loose_json_with_bom(tmp_path):
    # Arrange
    for data_type, objects in fixture.collection().items():
        content = json.dumps(fixture.document(data_type, objects)).encode()
        (tmp_path / f"20261012143015_{data_type}.json").write_bytes(
            b"\xef\xbb\xbf" + content,
        )

    # Act
    collection = _validate(tmp_path)

    # Assert
    assert len(collection.files) == 7


def test_validate_collection_rejects_truncated_file(tmp_path):
    # Arrange
    data = fixture.collection()
    users = json.dumps(fixture.document("users", data.pop("users")))
    archive = fixture.write_zip(
        tmp_path / "a.zip",
        data,
        raw_members={"20261012143015_users.json": users[: len(users) // 2].encode()},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="users.json"):
        _validate(archive)


def test_validate_collection_rejects_count_mismatch(tmp_path):
    # Arrange
    data = fixture.collection()
    users = fixture.document("users", data.pop("users"), count=5)
    archive = fixture.write_zip(
        tmp_path / "a.zip",
        data,
        raw_members={"20261012143015_users.json": json.dumps(users).encode()},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="contains 2 objects"):
        _validate(archive)


def test_validate_collection_rejects_legacy_version(tmp_path):
    # Arrange
    data = fixture.collection()
    users = fixture.document("users", data.pop("users"), version=5)
    archive = fixture.write_zip(
        tmp_path / "a.zip",
        data,
        raw_members={"20261012143015_users.json": json.dumps(users).encode()},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="version 5"):
        _validate(archive)


def test_validate_collection_rejects_missing_required_type(tmp_path):
    # Arrange
    data = fixture.collection()
    del data["computers"]
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="missing computers"):
        _validate(archive)


def test_validate_collection_rejects_object_from_unknown_domain(tmp_path):
    # Arrange
    data = fixture.collection()
    data["users"][0]["Properties"]["domainsid"] = fixture.PARTNER_SID
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match=fixture.PARTNER_SID):
        _validate(archive)


def test_validate_collection_rejects_malformed_edge(tmp_path):
    # Arrange
    data = fixture.collection()
    data["groups"][2]["Members"] = [{"ObjectType": "User"}]
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="Malformed groups object #3"):
        _validate(archive)


def test_validate_collection_rejects_duplicate_domain(tmp_path):
    # Arrange
    fixture.write_zip(tmp_path / "20261012143015_BloodHound.zip")
    fixture.write_zip(
        tmp_path / "20261013090000_BloodHound.zip",
        timestamp="20261013090000",
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="Import one collection per domain"):
        _validate(tmp_path)


def test_validate_collection_rejects_bad_zip(tmp_path):
    # Arrange
    (tmp_path / "20261012143015_BloodHound.zip").write_bytes(b"not a zip")

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="not a readable zip"):
        _validate(tmp_path)


def test_validate_collection_requires_timestamp(tmp_path):
    # Arrange
    for data_type, objects in fixture.collection().items():
        (tmp_path / f"{data_type}.json").write_text(
            json.dumps(fixture.document(data_type, objects)),
        )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="--bloodhound-collected-at"):
        _validate(tmp_path)
    collection = _validate(tmp_path, collected_at="2026-10-01T08:00:00")
    assert collection.files[0].provenance.collected_at == "2026-10-01T08:00:00"


def test_was_collected_honors_collection_methods(tmp_path):
    # Arrange
    archive = fixture.write_zip(
        tmp_path / "a.zip",
        methods=int(CollectionMethod.GROUP | CollectionMethod.OBJECT_PROPS),
    )

    # Act
    collection = _validate(archive)

    # Assert
    assert collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.GROUP, ("groups",)
    )
    assert not collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.TRUSTS, ("domains",)
    )


def test_was_collected_treats_unreported_methods_as_full(tmp_path):
    # Arrange
    archive = fixture.write_zip(tmp_path / "a.zip", methods=0)

    # Act
    collection = _validate(archive)

    # Assert
    assert collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.TRUSTS, ("domains",)
    )


def test_timestamp_from_filename():
    assert timestamp_from_filename("20261012143015_users.json") == fixture.COLLECTED_AT
    assert timestamp_from_filename("dir/20261012143015_BloodHound.zip") == (
        fixture.COLLECTED_AT
    )
    assert timestamp_from_filename("users.json") is None
    assert timestamp_from_filename("20261399999999_users.json") is None


def test_transform_node_keeps_allowlisted_properties_only():
    # Arrange
    alice = fixture.collection()["users"][0]

    # Act
    node = transform_node("users", alice, PROVENANCE)

    # Assert
    assert node["id"] == fixture.ALICE_SID
    assert node["email"] == "alice@example.test"
    assert node["primarygroupsid"] == fixture.DOMAIN_USERS_SID
    assert node["collected_at"] == fixture.COLLECTED_AT
    assert "userpassword" not in node


def test_transform_node_derives_computer_hostname():
    # Act
    node = transform_node("computers", fixture.collection()["computers"][0], PROVENANCE)

    # Assert
    assert node["hostname"] == "WS01"
    assert node["isdc"] is False


def test_iter_edges_membership_and_structure():
    # Arrange
    data = fixture.collection()

    # Act
    edges = [
        (kind, row["source_id"], row["target_id"])
        for data_type, objects in data.items()
        for obj in objects
        for kind, row in iter_edges(data_type, obj, PROVENANCE)
    ]

    # Assert
    assert ("MEMBER_OF", fixture.ALICE_SID, fixture.HELPDESK_SID) in edges
    assert ("MEMBER_OF", fixture.ALICE_SID, fixture.DOMAIN_USERS_SID) in edges
    assert ("MEMBER_OF", fixture.WS01_SID, fixture.DOMAIN_COMPUTERS_SID) in edges
    assert ("CONTAINS", fixture.WORKSTATIONS_OU, fixture.WS01_SID) in edges
    assert ("CONTAINS", fixture.DOMAIN_SID, fixture.USERS_CONTAINER) in edges
    assert ("GP_LINK", fixture.DEFAULT_GPO, fixture.WORKSTATIONS_OU) in edges
    assert ("GP_LINK", fixture.DEFAULT_GPO, fixture.DOMAIN_SID) in edges


@pytest.mark.parametrize(
    ("direction", "expected"),
    [
        ("Outbound", [("DOMAIN", "PARTNER")]),
        ("Inbound", [("PARTNER", "DOMAIN")]),
        (3, [("DOMAIN", "PARTNER"), ("PARTNER", "DOMAIN")]),
        ("Disabled", []),
    ],
)
def test_iter_edges_trust_direction(direction, expected):
    # Arrange
    domain = fixture.collection()["domains"][0]
    domain["Trusts"][0]["TrustDirection"] = direction
    names = {fixture.DOMAIN_SID: "DOMAIN", fixture.PARTNER_SID: "PARTNER"}

    # Act
    trusts = [
        row
        for kind, row in iter_edges("domains", domain, PROVENANCE)
        if kind == "CROSS_FOREST_TRUST"
    ]

    # Assert
    assert sorted((names[r["source_id"]], names[r["target_id"]]) for r in trusts) == (
        expected
    )
    for row in trusts:
        assert row["trust_type"] == "External"


@pytest.mark.parametrize(
    ("trust_type", "kind"),
    [
        ("ParentChild", "SAME_FOREST_TRUST"),
        ("TreeRoot", "SAME_FOREST_TRUST"),
        ("CrossLink", "SAME_FOREST_TRUST"),
        # BloodHound CE treats every other type as cross-forest.
        ("Shortcut", "CROSS_FOREST_TRUST"),
        ("Realm", "CROSS_FOREST_TRUST"),
        ("Forest", "CROSS_FOREST_TRUST"),
        (3, "CROSS_FOREST_TRUST"),
    ],
)
def test_iter_edges_trust_kind_follows_bloodhound(trust_type, kind):
    # Arrange
    domain = fixture.collection()["domains"][0]
    domain["Trusts"][0]["TrustType"] = trust_type

    # Act
    kinds = [
        k for k, _ in iter_edges("domains", domain, PROVENANCE) if k.endswith("_TRUST")
    ]

    # Assert
    assert kinds == [kind]


def _replace_member(tmp_path, data_type: str, document: dict) -> Path:
    data = fixture.collection()
    data.pop(data_type)
    return fixture.write_zip(
        tmp_path / "a.zip",
        data,
        raw_members={
            f"20261012143015_{data_type}.json": json.dumps(document).encode(),
        },
    )


def test_validate_collection_rejects_missing_data_array(tmp_path):
    # Arrange
    archive = _replace_member(
        tmp_path,
        "ous",
        {"meta": fixture.document("ous", [])["meta"]},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="no data array"):
        _validate(archive)


def test_validate_collection_rejects_missing_type(tmp_path):
    # Arrange
    document = fixture.document("ous", fixture.collection()["ous"])
    del document["meta"]["type"]
    archive = _replace_member(tmp_path, "ous", document)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="no data type"):
        _validate(archive)


@pytest.mark.parametrize("methods", ["all", -1, 1.5, True])
def test_validate_collection_rejects_invalid_methods(tmp_path, methods):
    # Arrange
    document = fixture.document("ous", fixture.collection()["ous"])
    document["meta"]["methods"] = methods
    archive = _replace_member(tmp_path, "ous", document)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="collection-method mask"):
        _validate(archive)


def test_deleted_objects_count_toward_collected_scope(tmp_path):
    # Arrange
    data = fixture.collection()
    data["gpos"][0]["IsDeleted"] = True
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act
    collection = _validate(archive)

    # Assert
    assert ("gpos", fixture.DOMAIN_SID) in collection.collected_methods


def test_zip_without_timestamp_prefix_requires_override(tmp_path):
    # Arrange
    archive = fixture.write_zip(tmp_path / "BloodHound.zip", timestamp="custom")

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="--bloodhound-collected-at"):
        _validate(archive)


def test_transform_node_converts_epoch_seconds():
    # Arrange
    alice = fixture.collection()["users"][0]
    alice["Properties"]["lastlogon"] = -1

    # Act
    node = transform_node("users", alice, PROVENANCE)

    # Assert
    assert node["whencreated"] == datetime.datetime(
        2023, 11, 14, 22, 13, 20, tzinfo=datetime.timezone.utc
    )
    assert node["lastlogon"] is None


def test_transform_node_falls_back_to_typed_sid_history():
    # Arrange
    alice = fixture.collection()["users"][0]
    old_sid = f"{fixture.PARTNER_SID}-2001"
    alice["HasSIDHistory"] = [{"ObjectIdentifier": old_sid, "ObjectType": "User"}]

    # Act
    node = transform_node("users", alice, PROVENANCE)

    # Assert
    assert node["sidhistory"] == [old_sid]


@pytest.mark.parametrize("value", ["yesterday", True, 10**15, 1e300])
def test_validate_collection_rejects_malformed_epoch(tmp_path, value):
    # Arrange
    data = fixture.collection()
    data["users"][0]["Properties"]["pwdlastset"] = value
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="Malformed users object #1"):
        _validate(archive)


def test_iter_edges_derives_contains_from_contained_by():
    # Arrange: current SharpHound leaves ChildObjects empty.
    data = fixture.collection()
    for data_type in ("domains", "ous", "containers"):
        for obj in data[data_type]:
            obj["ChildObjects"] = []

    # Act
    contains = {
        (row["source_id"], row["target_id"])
        for data_type, objects in data.items()
        for obj in objects
        for kind, row in iter_edges(data_type, obj, PROVENANCE)
        if kind == "CONTAINS"
    }

    # Assert
    assert (fixture.WORKSTATIONS_OU, fixture.WS01_SID) in contains
    assert (fixture.USERS_CONTAINER, fixture.ALICE_SID) in contains
    assert (fixture.DOMAIN_SID, fixture.WORKSTATIONS_OU) in contains


def test_validate_collection_merges_duplicate_domain_records(tmp_path):
    # Arrange
    data = fixture.collection()
    partial = {**data["domains"][0], "Properties": {"domainsid": fixture.DOMAIN_SID}}
    data["domains"].append(partial)
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act
    collection = _validate(archive)

    # Assert
    assert collection.domains == {fixture.DOMAIN_SID: fixture.DOMAIN_NAME}


def test_validate_collection_rejects_conflicting_domain_records(tmp_path):
    # Arrange
    data = fixture.collection()
    conflicting = {
        **data["domains"][0],
        "Properties": {**data["domains"][0]["Properties"], "functionallevel": "2012"},
    }
    data["domains"].append(conflicting)
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="conflicting functionallevel"):
        _validate(archive)


@pytest.mark.parametrize("direction", ["Outbound", "Inbound", "Bidirectional"])
def test_trust_records_only_emit_the_declaring_sides_properties(direction):
    # Arrange
    domain = fixture.collection()["domains"][0]
    domain["Trusts"][0]["TrustDirection"] = direction

    # Act
    trusts = [
        row
        for kind, row in iter_edges("domains", domain, PROVENANCE)
        if kind.endswith("_TRUST")
    ]

    # Assert
    assert len(trusts) == (2 if direction == "Bidirectional" else 1)
    for row in trusts:
        assert row["trust_type"] == "External"
        assert row["transitive"] is False
        if row["source_id"] == fixture.DOMAIN_SID:
            assert row["spoof_sid_history_blocked"] is True
            assert row["trust_attributes_outbound"] == 4
            assert "tgt_delegation" not in row
            assert "trust_attributes_inbound" not in row
        else:
            assert row["tgt_delegation"] is False
            assert row["trust_attributes_inbound"] == 4
            assert "spoof_sid_history_blocked" not in row
            assert "trust_attributes_outbound" not in row


@pytest.mark.parametrize(
    ("data_type", "index", "target", "primary"),
    [
        ("users", 0, fixture.DOMAIN_USERS_SID, True),
        ("computers", 0, fixture.DOMAIN_COMPUTERS_SID, True),
        ("groups", 2, fixture.HELPDESK_SID, False),
    ],
)
def test_membership_identifies_primary_groups(data_type, index, target, primary):
    # Arrange
    obj = fixture.collection()[data_type][index]

    # Act
    memberships = [
        row
        for kind, row in iter_edges(data_type, obj, PROVENANCE)
        if kind == "MEMBER_OF"
    ]

    # Assert
    assert len(memberships) == 1
    assert memberships[0]["target_id"] == target
    assert memberships[0]["is_primary_group"] is primary


def test_collection_methods_are_checked_for_every_declaring_type(tmp_path):
    # Arrange
    data = fixture.collection()
    groups = fixture.document(
        "groups", data.pop("groups"), methods=int(CollectionMethod.OBJECT_PROPS)
    )
    archive = fixture.write_zip(
        tmp_path / "collection.zip",
        data,
        raw_members={"20261012143015_groups.json": json.dumps(groups).encode()},
    )

    # Act
    collection = _validate(archive)

    # Assert
    assert collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.GROUP, ("users", "computers")
    )
    assert not collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.GROUP, ("users", "groups", "computers")
    )
    assert not collection.was_collected(
        fixture.DOMAIN_SID, CollectionMethod.GROUP, ("missing",)
    )


@pytest.mark.parametrize(
    "invalid",
    [
        {"nested": "value"},
        [["nested"]],
        ["value", None],
        ["text", 1],
        2**63,
        float("inf"),
        float("nan"),
    ],
)
def test_transform_rejects_values_neo4j_cannot_store(invalid):
    # Arrange
    user = fixture.collection()["users"][0]
    user["Properties"]["email"] = invalid

    # Act and assert
    with pytest.raises(ValueError, match="property email"):
        transform_node("users", user, PROVENANCE)
