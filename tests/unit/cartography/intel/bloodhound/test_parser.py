import datetime
import json
from pathlib import Path

import pytest

from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.bloodhound.collection import open_collection
from cartography.intel.bloodhound.collection import timestamp_from_filename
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
    }
    assert collection.domain_rows[fixture.DOMAIN_SID]["name"] == fixture.DOMAIN_NAME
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
    assert len(collection.files) == 2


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
    del data["users"]
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="missing users"):
        _validate(archive)


def test_validate_collection_rejects_object_from_unknown_domain(tmp_path):
    # Arrange
    data = fixture.collection()
    data["users"][0]["Properties"]["domainsid"] = fixture.PARTNER_SID
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match=fixture.PARTNER_SID):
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
        "users",
        {"meta": fixture.document("users", [])["meta"]},
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="no data array"):
        _validate(archive)


def test_validate_collection_rejects_missing_type(tmp_path):
    # Arrange
    document = fixture.document("users", fixture.collection()["users"])
    del document["meta"]["type"]
    archive = _replace_member(tmp_path, "users", document)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="no data type"):
        _validate(archive)


@pytest.mark.parametrize("methods", ["all", -1, 1.5, True])
def test_validate_collection_rejects_invalid_methods(tmp_path, methods):
    # Arrange
    document = fixture.document("users", fixture.collection()["users"])
    document["meta"]["methods"] = methods
    archive = _replace_member(tmp_path, "users", document)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="collection-method mask"):
        _validate(archive)


def test_deleted_objects_count_toward_collected_scope(tmp_path):
    # Arrange
    data = fixture.collection()
    data["users"][0]["IsDeleted"] = True
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act
    collection = _validate(archive)

    # Assert
    assert ("users", fixture.DOMAIN_SID) in collection.collected_types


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


def test_validate_collection_merges_duplicate_domain_records(tmp_path):
    # Arrange
    data = fixture.collection()
    partial = {**data["domains"][0], "Properties": {"domainsid": fixture.DOMAIN_SID}}
    data["domains"].append(partial)
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act
    collection = _validate(archive)

    # Assert
    assert collection.domain_rows[fixture.DOMAIN_SID]["name"] == fixture.DOMAIN_NAME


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


def test_rejects_partial_user_properties(tmp_path):
    # Arrange
    archive = _replace_member(
        tmp_path, "users", fixture.document("users", fixture.USERS, methods=1)
    )

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="ObjectProps"):
        _validate(archive)


def test_rejects_nested_email(tmp_path):
    # Arrange
    data = fixture.collection()
    data["users"][0]["Properties"]["email"] = {"invalid": "value"}
    archive = fixture.write_zip(tmp_path / "a.zip", data)

    # Act and assert
    with pytest.raises(BloodHoundImportError, match="email"):
        _validate(archive)
