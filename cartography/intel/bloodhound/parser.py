"""Validate and transform BloodHound CE (v6) collector JSON.

Every SharpHound CE output file has the shape
``{"data": [<object>, ...], "meta": {"type", "count", "version", "methods", "collectorversion"}}``
with ``meta`` written after ``data``. Files are streamed with ijson because a
large forest produces millions of ACEs.
"""

import datetime
import logging
import zipfile
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from dataclasses import field
from typing import Any
from typing import IO

import ijson

from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.bloodhound.collection import CollectionFile

logger = logging.getLogger(__name__)

SUPPORTED_VERSION = 6

DOMAINS = "domains"
USERS = "users"
NODE_TYPES = (DOMAINS, USERS)
OBJECT_PROPS = 1 << 9  # SharpHoundCommon CollectionMethod.ObjectProps

_BOM = b"\xef\xbb\xbf"
_READ_ERRORS = (
    ijson.JSONError,
    zipfile.BadZipFile,
    zlib.error,
    EOFError,
    OSError,
    UnicodeDecodeError,
)
# Allowlist of BloodHound properties copied onto nodes. Attributes that can hold
# cleartext secrets (userpassword, unixpassword, unicodepassword, sfupassword)
# are deliberately absent.
_COMMON_PROPERTIES = (
    "name",
    "domain",
    "distinguishedname",
    "description",
    "whencreated",
)
_TYPE_PROPERTIES: dict[str, tuple[str, ...]] = {
    DOMAINS: ("functionallevel",),
    USERS: (
        "samaccountname",
        "displayname",
        "email",
        "title",
        "enabled",
        "lastlogon",
        "lastlogontimestamp",
        "pwdlastset",
        "pwdneverexpires",
        "passwordnotreqd",
        "dontreqpreauth",
        "hasspn",
        "serviceprincipalnames",
        "admincount",
        "sensitive",
        "unconstraineddelegation",
        "trustedtoauth",
        "sidhistory",
    ),
}


@dataclass(frozen=True)
class Provenance:
    source_uri: str
    collected_at: str
    collector_version: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_uri": self.source_uri,
            "collected_at": self.collected_at,
            "collector_version": self.collector_version,
        }


@dataclass(frozen=True)
class ValidatedFile:
    file: CollectionFile
    data_type: str
    provenance: Provenance


@dataclass
class ValidatedCollection:
    files: list[ValidatedFile] = field(default_factory=list)
    domain_rows: dict[str, dict[str, Any]] = field(default_factory=dict)
    # (data type, domain SID) pairs with at least one object, live or deleted, in
    # the import.
    collected_types: set[tuple[str, str]] = field(default_factory=set)

    def files_of(self, *data_types: str) -> list[ValidatedFile]:
        return [f for f in self.files if f.data_type in data_types]


@contextmanager
def _json_stream(file: CollectionFile) -> Iterator[IO[bytes]]:
    with file.open() as fp:
        peek = getattr(fp, "peek", None)
        if peek is not None and peek(len(_BOM))[: len(_BOM)] == _BOM:
            fp.read(len(_BOM))
        yield fp


def read_meta(file: CollectionFile) -> Any:
    with _json_stream(file) as fp:
        return next(ijson.items(fp, "meta", use_float=True), None)


def has_data_array(file: CollectionFile) -> bool:
    """Whether the document has a top-level ``data`` array.

    SharpHound writes ``data`` first, so this stops after a few events.
    """
    with _json_stream(file) as fp:
        events = ijson.parse(fp, use_float=True)
        for prefix, event, value in events:
            if prefix == "" and event == "map_key" and value == "data":
                _, next_event, _ = next(events)
                return next_event == "start_array"
    return False


def iter_objects(file: CollectionFile) -> Iterator[dict[str, Any]]:
    with _json_stream(file) as fp:
        yield from ijson.items(fp, "data.item", use_float=True)


def _upper(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"expected an identifier string, got {value!r}")
    return value.upper()


def object_id(obj: dict[str, Any]) -> str:
    oid = obj.get("ObjectIdentifier")
    if not isinstance(oid, str) or not oid:
        raise ValueError("object has no ObjectIdentifier")
    return oid.upper()


def object_domain_sid(data_type: str, obj: dict[str, Any]) -> str:
    if data_type == DOMAINS:
        return object_id(obj)
    sid = _upper(obj["Properties"].get("domainsid") or obj.get("DomainSID"))
    if sid is None:
        raise ValueError(f"object {object_id(obj)} has no domainsid")
    return sid


def is_deleted(obj: dict[str, Any]) -> bool:
    deleted = obj.get("IsDeleted", False)
    if not isinstance(deleted, bool):
        raise ValueError("IsDeleted must be a boolean")
    return deleted


def _typed_principal_ids(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list")
    return [object_id(item) for item in value]


_EPOCH_PROPERTIES = frozenset(
    {"whencreated", "lastlogon", "lastlogontimestamp", "pwdlastset"},
)


def _epoch_to_datetime(value: Any) -> datetime.datetime | None:
    """Convert SharpHound's epoch seconds to a UTC datetime.

    SharpHound writes 0 or -1 for "never". Any other value that is not a
    representable number of seconds raises ValueError, which validation reports
    as a malformed object.
    """
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"expected epoch seconds, got {value!r}")
    try:
        seconds = int(value)
        if seconds <= 0:
            return None
        return datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc)
    except (OverflowError, OSError, ValueError) as exc:
        raise ValueError(f"epoch seconds out of range: {value!r}") from exc


_PROVENANCE_FIELDS = frozenset({"source_uri", "collected_at", "collector_version"})


def merge_domain_row(
    rows: dict[str, dict[str, Any]],
    row: dict[str, Any],
) -> dict[str, Any]:
    """Merge a repeated record of the same domain into ``rows``.

    A collection can describe one domain more than once, for example a partial
    record without a name next to the full one. Missing values are filled in;
    two different non-empty values for the same property are rejected, so the
    result never depends on record order.
    """
    existing = rows.setdefault(row["id"], dict(row))
    if existing is row or existing == row:
        return existing
    for key, value in row.items():
        if value is None or key in _PROVENANCE_FIELDS:
            continue
        current = existing.get(key)
        if current is None:
            existing[key] = value
        elif current != value:
            raise ValueError(
                f"domain {row['id']} has conflicting {key} values "
                f"{current!r} and {value!r}",
            )
    return existing


def transform_node(
    data_type: str,
    obj: dict[str, Any],
    provenance: Provenance,
) -> dict[str, Any]:
    props = obj["Properties"]
    if not isinstance(props, dict):
        raise ValueError("Properties must be an object")
    node: dict[str, Any] = {
        "id": object_id(obj),
        "domainsid": object_domain_sid(data_type, obj),
        "isaclprotected": obj.get("IsACLProtected", props.get("isaclprotected")),
        **provenance.as_dict(),
    }
    for name in _COMMON_PROPERTIES + _TYPE_PROPERTIES[data_type]:
        value = props.get(name)
        node[name] = _epoch_to_datetime(value) if name in _EPOCH_PROPERTIES else value

    if data_type == DOMAINS:
        node["forest_root_id"] = _upper(obj.get("ForestRootIdentifier"))
        node["collected"] = True
    else:
        node["primarygroupsid"] = _upper(obj.get("PrimaryGroupSID"))
        if not node["sidhistory"]:
            node["sidhistory"] = (
                _typed_principal_ids(obj.get("HasSIDHistory"), "HasSIDHistory") or None
            )
        node["unconstraineddelegation"] = obj.get(
            "UnconstrainedDelegation",
            props.get("unconstraineddelegation"),
        )
    return node


def parse_collected_at(value: str) -> str:
    try:
        return datetime.datetime.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise BloodHoundImportError(
            f"Invalid BloodHound collection timestamp {value!r}: expected ISO 8601, "
            "for example 2026-10-12T14:30:15.",
        ) from exc


def validate_collection(
    files: list[CollectionFile],
    collected_at_override: str | None = None,
) -> ValidatedCollection:
    """Validate metadata and run node transforms before writing to Neo4j."""
    if not files:
        raise BloodHoundImportError(
            "No BloodHound JSON files were found in the source."
        )

    collected_at = (
        parse_collected_at(collected_at_override) if collected_at_override else None
    )
    collection = ValidatedCollection()
    type_sources: dict[tuple[str, str], str] = {}
    referenced_domains: dict[str, str] = {}
    empty_files: list[_FileResult] = []

    for file in files:
        try:
            result = _validate_file(file, collected_at)
        except BloodHoundImportError:
            raise
        except _READ_ERRORS as exc:
            raise BloodHoundImportError(
                f"Failed to read {file.source_uri}: {exc}",
            ) from exc
        if result is None:
            continue
        validated = result.file
        if not result.domain_sids:
            empty_files.append(result)
        collection.files.append(validated)
        collection.domain_rows.update(result.domain_rows)
        for domain_sid in result.domain_sids:
            key = (validated.data_type, domain_sid)
            previous = type_sources.get(key)
            if previous is not None:
                raise BloodHoundImportError(
                    f"Domain {domain_sid} has {validated.data_type} in both {previous} "
                    f"and {file.source_uri}. Import one collection per domain.",
                )
            type_sources[key] = file.source_uri
            referenced_domains.setdefault(domain_sid, file.source_uri)
            collection.collected_types.add(key)
    if not collection.domain_rows:
        raise BloodHoundImportError("No live domains in the collection.")
    for sid, domain in collection.domain_rows.items():
        if not domain["name"]:
            raise BloodHoundImportError(f"Missing domain details for {sid}")
    # An empty file names no domain. With a single domain in the import it can
    # only describe that domain, so it marks the type as collected and lets
    # cleanup remove the domain's previous objects of that type. With several
    # domains it is ambiguous and the existing data is kept.
    if len(collection.domain_rows) == 1:
        (only_domain,) = collection.domain_rows
        for result in empty_files:
            collection.collected_types.add((result.file.data_type, only_domain))
    elif empty_files:
        logger.warning(
            "Keeping existing data for empty BloodHound files in a multi-domain "
            "import: %s",
            ", ".join(r.file.provenance.source_uri for r in empty_files),
        )

    present_types = {f.data_type for f in collection.files}
    missing = sorted(set(NODE_TYPES) - present_types)
    if missing:
        raise BloodHoundImportError(
            f"BloodHound collection is missing {', '.join(missing)} data. "
            "Collect with SharpHound -c All or -c Default.",
        )
    for domain_sid, source in sorted(referenced_domains.items()):
        if domain_sid not in collection.domain_rows:
            raise BloodHoundImportError(
                f"{source} has objects from domain {domain_sid}, which is not in the "
                "collection's domains data.",
            )
    return collection


@dataclass
class _FileResult:
    file: ValidatedFile
    domain_sids: set[str] = field(default_factory=set)
    domain_rows: dict[str, dict[str, Any]] = field(default_factory=dict)


def _validate_properties(node: dict[str, Any]) -> None:
    for key, value in node.items():
        if key in ("sidhistory", "serviceprincipalnames") and value is not None:
            if not isinstance(value, list) or not all(
                isinstance(item, str) for item in value
            ):
                raise ValueError(f"{key} must be a list of strings")
        elif isinstance(value, (dict, list)):
            raise ValueError(f"Invalid nested property {key}")


def _validate_file(
    file: CollectionFile,
    collected_at_override: str | None,
) -> _FileResult | None:
    meta = read_meta(file)
    if not isinstance(meta, dict):
        raise BloodHoundImportError(
            f"{file.source_uri} has no meta block. The file is truncated or is not "
            "BloodHound collector output.",
        )
    data_type = meta.get("type")
    if not isinstance(data_type, str) or not data_type:
        raise BloodHoundImportError(
            f"{file.source_uri} has no data type in its meta block.",
        )
    if data_type not in NODE_TYPES:
        logger.info(
            "Skipping BloodHound %s data in %s: not supported by this module.",
            data_type,
            file.source_uri,
        )
        return None
    version = meta.get("version")
    if version != SUPPORTED_VERSION:
        raise BloodHoundImportError(
            f"{file.source_uri} is BloodHound data version {version}; only version "
            f"{SUPPORTED_VERSION} (BloodHound CE / SharpHound CE) is supported.",
        )
    expected_count = meta.get("count")
    collected_at = collected_at_override or file.collected_at
    if collected_at is None:
        raise BloodHoundImportError(
            f"Cannot tell when {file.source_uri} was collected: its name has no "
            "SharpHound timestamp prefix. Set --bloodhound-collected-at.",
        )
    provenance = Provenance(
        source_uri=file.source_uri,
        collected_at=collected_at,
        collector_version=meta.get("collectorversion"),
    )
    methods = meta.get("methods", 0)
    if isinstance(methods, bool) or not isinstance(methods, int) or methods < 0:
        raise BloodHoundImportError(
            f"{file.source_uri} has an invalid collection-method mask {methods!r}.",
        )
    if methods and not methods & OBJECT_PROPS:
        raise BloodHoundImportError(
            f"{file.source_uri} lacks ObjectProps. Collect with Default or All."
        )
    if not methods:
        logger.warning(
            "No collection methods reported for %s. Assuming full data.",
            file.source_uri,
        )
    if not has_data_array(file):
        raise BloodHoundImportError(
            f"{file.source_uri} has no data array. The file is truncated or is not "
            "BloodHound collector output.",
        )
    result = _FileResult(
        file=ValidatedFile(file, data_type, provenance),
    )

    count = 0
    for obj in iter_objects(file):
        count += 1
        try:
            if not isinstance(obj, dict):
                raise ValueError("data entries must be objects")
            if data_type == DOMAINS and obj["Properties"].get("collected") is False:
                continue
            result.domain_sids.add(object_domain_sid(data_type, obj))
            if is_deleted(obj):
                continue
            node = transform_node(data_type, obj, provenance)
            _validate_properties(node)
            if data_type == DOMAINS:
                merge_domain_row(result.domain_rows, node)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise BloodHoundImportError(
                f"Malformed {data_type} object #{count} in {file.source_uri}: {exc!r}",
            ) from exc

    if count != expected_count:
        raise BloodHoundImportError(
            f"{file.source_uri} contains {count} objects but its meta block declares "
            f"{expected_count}. The file is incomplete.",
        )
    return result
