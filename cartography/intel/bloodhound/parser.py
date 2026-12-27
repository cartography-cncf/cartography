"""Stream one complete SharpHound CE domain snapshot from a local ZIP."""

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


def node(obj: dict[str, Any], domain_sid: str) -> dict[str, Any]:
    props = obj["Properties"]
    sid = props.get("domainsid") or obj.get("DomainSID")
    oid = identifier(obj)
    if not sid and oid != domain_sid:
        raise ValueError("Missing domain SID")
    if sid and sid.upper() != domain_sid:
        raise ValueError(f"{oid} belongs to another domain")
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


def validate(archive: ZipFile) -> tuple[str, dict[str, str]]:
    files, counts = manifest(archive)
    domains = records(archive, files["domains"])
    domain = next(domains, None)
    if not domain or domain.get("IsDeleted") or next(domains, None) is not None:
        raise ValueError("Expected exactly one live domain")
    domain_sid = identifier(domain)
    for kind, filename in files.items():
        count = 0
        for count, obj in enumerate(records(archive, filename), 1):
            try:
                if not isinstance(obj.get("IsDeleted", False), bool):
                    raise ValueError("Expected a boolean for IsDeleted")
                if obj.get("IsDeleted"):
                    continue
                node(obj, domain_sid)
                for _ in memberships(kind, obj, domain_sid):
                    pass
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{filename} record {count}: {exc}") from exc
        if count != counts[kind]:
            raise ValueError(f"{filename} record count does not match metadata")
    return domain_sid, files
