"""Stream SharpHound CE domain snapshots from a local ZIP."""

from codecs import BOM_UTF8
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from typing import IO
from zipfile import ZipFile

import ijson

# SharpHoundCommon CollectionMethod flags.
GROUP = 1
OBJECT_PROPS = 1 << 9
REQUIRED = {"domains", "groups", "users", "computers"}


@contextmanager
def json_stream(archive: ZipFile, filename: str) -> Iterator[IO[bytes]]:
    with archive.open(filename) as stream:
        if stream.read(len(BOM_UTF8)) != BOM_UTF8:
            stream.seek(0)
        yield stream


def records(archive: ZipFile, filename: str) -> Iterator[dict[str, Any]]:
    with json_stream(archive, filename) as stream:
        events = ijson.parse(stream)
        start = next((event for prefix, event, _ in events if prefix == "data"), None)
        if start != "start_array":
            raise ValueError(f"{filename} requires a data array")
        yield from ijson.items(events, "data.item")


def identifier(obj: dict[str, Any]) -> str:
    value = obj["ObjectIdentifier"].strip().upper()
    if not value:
        raise ValueError("Empty ObjectIdentifier")
    return value


def object_domain(obj: dict[str, Any]) -> str:
    sid = obj["Properties"].get("domainsid") or obj.get("DomainSID")
    if not sid:
        raise ValueError("Missing domain SID")
    return sid.upper()


def node(obj: dict[str, Any], domain_sid: str) -> dict[str, Any]:
    props = obj["Properties"]
    oid = identifier(obj)
    # Only copy attributes used by the schemas. The raw dump may contain passwords.
    row = {
        "id": oid,
        "domainsid": domain_sid,
        "domain": props["domain"],
        "name": props["name"],
        "distinguishedname": props.get("distinguishedname"),
        "description": props.get("description"),
        "samaccountname": props.get("samaccountname"),
        "displayname": props.get("displayname"),
        "email": props.get("email"),
    }
    for key, value in row.items():
        if value is not None and not isinstance(value, str):
            raise ValueError(f"Expected text for {key}")
    enabled = props.get("enabled")
    if enabled is not None and not isinstance(enabled, bool):
        raise ValueError("Expected a boolean for enabled")
    return {**row, "enabled": enabled}


def memberships(
    kind: str, obj: dict[str, Any], domain_sid: str
) -> Iterator[dict[str, Any]]:
    oid = identifier(obj)
    if kind == "groups":
        members = obj["Members"]
        if not isinstance(members, list):
            raise ValueError("Expected a Members array")
        for member in members:
            yield {
                "source_id": identifier(member),
                "target_id": oid,
                "domainsid": domain_sid,
                "is_primary_group": False,
            }
    elif kind in ("users", "computers") and obj["PrimaryGroupSID"] is not None:
        primary = obj["PrimaryGroupSID"].strip().upper()
        if not primary:
            raise ValueError("Empty PrimaryGroupSID")
        yield {
            "source_id": oid,
            "target_id": primary,
            "domainsid": domain_sid,
            "is_primary_group": True,
        }


def manifest(archive: ZipFile) -> tuple[dict[str, str], dict[str, int]]:
    """Check the snapshot before writing. SharpHound writes metadata after data."""
    files: dict[str, str] = {}
    counts: dict[str, int] = {}
    for filename in archive.namelist():
        if not filename.lower().endswith(".json"):
            continue
        with json_stream(archive, filename) as stream:
            meta = next(ijson.items(stream, "meta"), None)
        if not meta:
            raise ValueError(f"{filename} has no SharpHound metadata")
        kind = meta["type"]
        if kind not in REQUIRED:
            continue
        if kind in files:
            raise ValueError(f"Multiple {kind} files in ZIP")
        if meta["version"] != 6:
            raise ValueError(f"{filename} requires SharpHound data version 6")
        methods = GROUP | OBJECT_PROPS
        mask = meta["methods"]
        if mask < 0 or mask & methods != methods:
            raise ValueError(f"Recollect {filename} with Group and ObjectProps")
        files[kind] = filename
        counts[kind] = meta["count"]

    missing = REQUIRED.difference(files)
    if missing:
        raise ValueError(f"Missing SharpHound files: {', '.join(sorted(missing))}")

    return files, counts


def domain_rows(
    archive: ZipFile, filename: str, expected: int
) -> dict[str, dict[str, Any]]:
    """SharpHound can emit a collected marker separately from the domain details."""
    domains: dict[str, dict[str, Any]] = {}
    markers = set()
    count = 0
    for count, obj in enumerate(records(archive, filename), 1):
        if obj.get("IsDeleted") or obj["Properties"].get("collected") is False:
            continue
        sid = identifier(obj)
        if obj["Properties"] == {"collected": True}:
            markers.add(sid)
            continue
        if (obj["Properties"].get("domainsid") or sid).upper() != sid:
            raise ValueError(f"Inconsistent domain SID for {sid}")
        row = node(obj, sid)
        if sid in domains and domains[sid] != row:
            raise ValueError(f"Conflicting domain records for {sid}")
        domains[sid] = row
    if count != expected:
        raise ValueError(f"{filename} record count does not match metadata")
    if not domains or markers.difference(domains):
        raise ValueError("Missing collected domain details")
    return domains


def validate(archive: ZipFile) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    files, counts = manifest(archive)
    domains = domain_rows(archive, files["domains"], counts["domains"])
    for kind, filename in files.items():
        if kind == "domains":
            continue
        count = 0
        for count, obj in enumerate(records(archive, filename), 1):
            try:
                if not isinstance(obj.get("IsDeleted", False), bool):
                    raise ValueError("Expected a boolean for IsDeleted")
                if obj.get("IsDeleted"):
                    continue
                sid = object_domain(obj)
                if sid not in domains:
                    raise ValueError(f"Uncollected domain {sid}")
                node(obj, sid)
                for _ in memberships(kind, obj, sid):
                    pass
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{filename} record {count}: {exc}") from exc
        if count != counts[kind]:
            raise ValueError(f"{filename} record count does not match metadata")
    return domains, files
