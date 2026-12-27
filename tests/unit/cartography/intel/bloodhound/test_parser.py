from codecs import BOM_UTF8
from zipfile import ZipFile

import pytest

from cartography.intel.bloodhound.parser import validate
from tests.data.bloodhound.collection import OTHER
from tests.data.bloodhound.collection import SID
from tests.data.bloodhound.collection import snapshot
from tests.data.bloodhound.collection import write_zip


@pytest.mark.parametrize("kind", ["users", "computers", "groups", "domains"])
@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"count": 42}, "count"),
        ({"methods": 512}, "Group and ObjectProps"),
        ({"methods": 1}, "Group and ObjectProps"),
        ({"methods": 0}, "Group and ObjectProps"),
        ({"version": 5}, "version 6"),
    ],
)
def test_each_file_must_be_complete(tmp_path, kind, override, message):
    # Arrange
    source = write_zip(tmp_path / "ad.zip", snapshot(), **{kind: override})

    # Act and Assert
    with ZipFile(source) as archive, pytest.raises(ValueError, match=message):
        validate(archive)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("domainsid", OTHER, "Uncollected domain"),
        ("domainsid", None, "Missing domain SID"),
        ("email", {"bad": "value"}, "email"),
        ("enabled", "no", "enabled"),
    ],
)
def test_bad_user_property(tmp_path, field, value, message):
    # Arrange
    data = snapshot()
    data["users"][0]["Properties"][field] = value
    source = write_zip(tmp_path / "ad.zip", data)

    # Act and Assert
    with (
        ZipFile(source) as archive,
        pytest.raises(ValueError, match=f"users.json record 1.*{message}"),
    ):
        validate(archive)


def test_missing_groups(tmp_path):
    # Arrange
    data = snapshot()
    del data["groups"]
    source = write_zip(tmp_path / "ad.zip", data)

    # Act and Assert
    with ZipFile(source) as archive, pytest.raises(ValueError, match="Missing.*groups"):
        validate(archive)


def test_multiple_domains(tmp_path):
    # Arrange
    data = snapshot()
    data["domains"].extend(snapshot(OTHER)["domains"])
    source = write_zip(tmp_path / "ad.zip", data)

    # Act
    with ZipFile(source) as archive:
        domains, _ = validate(archive)

    # Assert
    assert set(domains) == {SID, OTHER}


def test_bom_and_unrelated_types(tmp_path):
    # Arrange
    data = snapshot()
    data["ous"] = []
    path = tmp_path / "ad.zip"
    write_zip(path, data)
    with ZipFile(path) as original, ZipFile(tmp_path / "bom.zip", "w") as output:
        for name in original.namelist():
            output.writestr(name, BOM_UTF8 + original.read(name))

    # Act
    with ZipFile(tmp_path / "bom.zip") as archive:
        domains, files = validate(archive)

    # Assert
    assert set(domains) == {SID}
    assert set(files) == {"users", "computers", "groups", "domains"}


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("IsDeleted", "false", "IsDeleted"),
        ("ObjectIdentifier", " ", "ObjectIdentifier"),
        ("PrimaryGroupSID", "", "PrimaryGroupSID"),
    ],
)
def test_invalid_account_fields(tmp_path, field, value, error):
    # Arrange
    data = snapshot()
    data["computers"][0][field] = value
    source = write_zip(tmp_path / "ad.zip", data)

    # Act and Assert
    with ZipFile(source) as archive, pytest.raises(ValueError, match=error):
        validate(archive)
