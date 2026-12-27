"""Import Active Directory data from BloodHound CE collector output.

Cartography does not collect AD data itself. It reads the JSON that SharpHound
CE (or another BloodHound CE v6 collector) already produced, from a local path
or an object-store prefix holding zip archives or loose JSON files.

The import runs in three phases:

1. Validate: stream every file and reject the whole collection if any file is
   truncated, malformed or in an unsupported format. Nothing is written.
2. Load: write nodes, then edges, in batches.
3. Clean up: remove nodes and edges of each imported domain that this import did
   not refresh. Only domains in the import are touched, and an edge kind is only
   cleaned up when its collection method ran, so a partial SharpHound run never
   deletes data it did not collect.

Validation runs before writes. A database failure can leave committed batches
in the graph. Rerun the collection after resolving the failure.
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import fields
from dataclasses import make_dataclass
from dataclasses import replace
from functools import lru_cache
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import run_write_query
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.bloodhound.collection import open_collection
from cartography.intel.bloodhound.parser import CollectionMethod
from cartography.intel.bloodhound.parser import COMPUTERS
from cartography.intel.bloodhound.parser import CONTAINERS
from cartography.intel.bloodhound.parser import CONTAINS
from cartography.intel.bloodhound.parser import CROSS_FOREST_TRUST
from cartography.intel.bloodhound.parser import DOMAINS
from cartography.intel.bloodhound.parser import GP_LINK
from cartography.intel.bloodhound.parser import GPOS
from cartography.intel.bloodhound.parser import GROUPS
from cartography.intel.bloodhound.parser import is_deleted
from cartography.intel.bloodhound.parser import iter_edges
from cartography.intel.bloodhound.parser import iter_objects
from cartography.intel.bloodhound.parser import MEMBER_OF
from cartography.intel.bloodhound.parser import object_domain_sid
from cartography.intel.bloodhound.parser import OUS
from cartography.intel.bloodhound.parser import SAME_FOREST_TRUST
from cartography.intel.bloodhound.parser import transform_node
from cartography.intel.bloodhound.parser import USERS
from cartography.intel.bloodhound.parser import validate_collection
from cartography.intel.bloodhound.parser import ValidatedCollection
from cartography.intel.common.object_store import ReportReader
from cartography.intel.common.report_reader_builder import (
    build_report_reader_for_source,
)
from cartography.intel.common.report_source import parse_report_source
from cartography.models.bloodhound.computer import ADComputerSchema
from cartography.models.bloodhound.container import ADContainerSchema
from cartography.models.bloodhound.domain import ADDomainSchema
from cartography.models.bloodhound.gpo import ADGPOSchema
from cartography.models.bloodhound.group import ADGroupSchema
from cartography.models.bloodhound.ou import ADOUSchema
from cartography.models.bloodhound.relationships import ADContainsMatchLink
from cartography.models.bloodhound.relationships import ADCrossForestTrustMatchLink
from cartography.models.bloodhound.relationships import ADGPLinkMatchLink
from cartography.models.bloodhound.relationships import ADMemberOfMatchLink
from cartography.models.bloodhound.relationships import ADSameForestTrustMatchLink
from cartography.models.bloodhound.relationships import (
    ADTrustOutboundMatchLinkProperties,
)
from cartography.models.bloodhound.user import ADUserSchema
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

__all__ = [
    "BloodHoundImportError",
    "start_bloodhound_ingestion",
    "sync",
]

_BATCH_SIZE = 10_000
_SUB_RESOURCE_LABEL = "ADDomain"

_NODE_SCHEMAS: dict[
    str,
    ADUserSchema
    | ADGroupSchema
    | ADComputerSchema
    | ADOUSchema
    | ADGPOSchema
    | ADContainerSchema,
] = {
    USERS: ADUserSchema(),
    GROUPS: ADGroupSchema(),
    COMPUTERS: ADComputerSchema(),
    OUS: ADOUSchema(),
    GPOS: ADGPOSchema(),
    CONTAINERS: ADContainerSchema(),
}


@dataclass(frozen=True)
class EdgeKind:
    # The BloodHound CE edge this relationship imports. The relationship type is
    # this name in UPPER_SNAKE, for example GPLink -> GP_LINK.
    bloodhound_name: str
    schema: CartographyRelSchema
    # The edge kind is only cleaned up for a domain when one of these
    # collection methods ran for it...
    methods: CollectionMethod
    # ...and the import holds that domain's data for every type that declares
    # this edge kind, so no edge is removed because its input was left out.
    source_types: tuple[str, ...]


EDGE_KINDS: dict[str, EdgeKind] = {
    MEMBER_OF: EdgeKind(
        "MemberOf",
        ADMemberOfMatchLink(),
        CollectionMethod.GROUP,
        (USERS, GROUPS, COMPUTERS),
    ),
    CONTAINS: EdgeKind(
        "Contains",
        ADContainsMatchLink(),
        CollectionMethod.CONTAINER,
        (DOMAINS, USERS, GROUPS, COMPUTERS, OUS, CONTAINERS),
    ),
    GP_LINK: EdgeKind(
        "GPLink",
        ADGPLinkMatchLink(),
        CollectionMethod.CONTAINER,
        (DOMAINS, OUS),
    ),
    SAME_FOREST_TRUST: EdgeKind(
        "SameForestTrust",
        ADSameForestTrustMatchLink(),
        CollectionMethod.TRUSTS,
        (DOMAINS,),
    ),
    CROSS_FOREST_TRUST: EdgeKind(
        "CrossForestTrust",
        ADCrossForestTrustMatchLink(),
        CollectionMethod.TRUSTS,
        (DOMAINS,),
    ),
}


class _Batcher:
    """Buffers rows per (kind, domain) and flushes them in bounded batches."""

    def __init__(self, flush: Callable[[str, str, list[dict[str, Any]]], None]):
        self._flush = flush
        self._rows: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self._size = 0

    def add(self, kind: str, domain_sid: str, row: dict[str, Any]) -> None:
        self._rows[(kind, domain_sid)].append(row)
        self._size += 1
        if self._size >= _BATCH_SIZE:
            self.flush()

    def flush(self) -> None:
        for (kind, domain_sid), rows in self._rows.items():
            self._flush(kind, domain_sid, rows)
        self._rows.clear()
        self._size = 0


# A missing collection method means "unknown", not "clear the property".
# Keep the full model as the single definition of the available fields.
_IDENTITY_FIELDS = {
    "id",
    "objectid",
    "name",
    "domain",
    "domainsid",
    "distinguishedname",
    "samaccountname",
    "hostname",
    "isdc",
    "haslaps",
    "collected",
    "forest_root_id",
    "lastupdated",
    "source_uri",
    "collected_at",
    "collector_version",
}


@lru_cache(maxsize=64)
def _node_schema(data_type: str, methods: int) -> CartographyNodeSchema:
    """Limit partial imports to collected properties using the normal loader."""
    schema = ADDomainSchema() if data_type == DOMAINS else _NODE_SCHEMAS[data_type]
    if not methods:
        return schema
    refs = []
    for prop in fields(schema.properties):
        if prop.name in _IDENTITY_FIELDS:
            required = 0
        elif prop.name == "isaclprotected":
            required = CollectionMethod.ACL
        elif prop.name == "primarygroupsid":
            required = CollectionMethod.GROUP
        else:
            required = CollectionMethod.OBJECT_PROPS
        if not required or methods & required:
            refs.append((prop.name, PropertyRef, getattr(schema.properties, prop.name)))
    if len(refs) == len(fields(schema.properties)):
        return schema
    properties = make_dataclass(
        f"{schema.label}CollectedProperties",
        refs,
        bases=(CartographyNodeProperties,),
        frozen=True,
    )
    return replace(schema, properties=properties())


@timeit
def load_domains(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    update_tag: int,
) -> None:
    for sid, row in collection.domain_rows.items():
        schema = _node_schema(DOMAINS, collection.collected_methods[DOMAINS, sid])
        load(neo4j_session, schema, [row], lastupdated=update_tag)
    load_trust_target_placeholders(neo4j_session, collection, update_tag)


def load_trust_target_placeholders(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    update_tag: int,
) -> None:
    """Create placeholder domains for trust targets that are not in the graph yet.

    Existing domains are left alone so a placeholder never overwrites the
    properties of a domain imported earlier.
    """
    candidates = sorted(set(collection.trust_targets) - set(collection.domains))
    if not candidates:
        return
    existing = {
        record["id"]
        for record in neo4j_session.run(
            "MATCH (d:ADDomain) WHERE d.id IN $ids RETURN d.id AS id",
            ids=candidates,
        )
    }
    placeholders = [
        {
            "id": domain_sid,
            "name": collection.trust_targets[domain_sid],
            "domainsid": domain_sid,
            "collected": False,
        }
        for domain_sid in candidates
        if domain_sid not in existing
    ]
    if placeholders:
        logger.info(
            "Creating %d placeholder AD domain(s) for trust targets outside the import.",
            len(placeholders),
        )
        load(neo4j_session, ADDomainSchema(), placeholders, lastupdated=update_tag)


@timeit
def load_objects(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    update_tag: int,
) -> None:
    def flush(data_type: str, domain_sid: str, rows: list[dict[str, Any]]) -> None:
        load(
            neo4j_session,
            _node_schema(
                data_type, collection.collected_methods[data_type, domain_sid]
            ),
            rows,
            lastupdated=update_tag,
            DOMAIN_SID=domain_sid,
        )

    batcher = _Batcher(flush)
    for validated in collection.files_of(*_NODE_SCHEMAS):
        logger.info(
            "Loading BloodHound %s from %s",
            validated.data_type,
            validated.provenance.source_uri,
        )
        for obj in iter_objects(validated.file):
            if is_deleted(obj):
                continue
            batcher.add(
                validated.data_type,
                object_domain_sid(validated.data_type, obj),
                transform_node(validated.data_type, obj, validated.provenance),
            )
    batcher.flush()


@timeit
def load_edges(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    update_tag: int,
) -> None:
    # Domain trust records are small and can describe the same edge twice.
    # Keep them separate from the tenant-scale membership and containment streams.
    trusts: dict[tuple[str, str, str], dict[str, Any]] = {}

    def flush(kind: str, domain_sid: str, rows: list[dict[str, Any]]) -> None:
        load_matchlinks(
            neo4j_session,
            EDGE_KINDS[kind].schema,
            rows,
            lastupdated=update_tag,
            _sub_resource_label=_SUB_RESOURCE_LABEL,
            _sub_resource_id=domain_sid,
        )

    batcher = _Batcher(flush)
    # Load explicit members first. A matching PrimaryGroupSID takes precedence.
    for validated in sorted(collection.files, key=lambda f: f.data_type != GROUPS):
        logger.info(
            "Loading BloodHound relationships from %s",
            validated.provenance.source_uri,
        )
        for obj in iter_objects(validated.file):
            if is_deleted(obj):
                continue
            domain_sid = object_domain_sid(validated.data_type, obj)
            for kind, row in iter_edges(validated.data_type, obj, validated.provenance):
                if not collection.was_collected(
                    domain_sid, EDGE_KINDS[kind].methods, (validated.data_type,)
                ):
                    continue
                if kind in (SAME_FOREST_TRUST, CROSS_FOREST_TRUST):
                    key = (kind, row["source_id"], row["target_id"])
                    # Prefer the trusting domain for common fields and provenance.
                    if "trust_attributes_outbound" in row:
                        trusts.setdefault(key, {}).update(row)
                    else:
                        trusts[key] = {**row, **trusts.get(key, {})}
                else:
                    batcher.add(kind, domain_sid, row)
    batcher.flush()
    _load_trusts(neo4j_session, collection, trusts, update_tag)


def _load_trusts(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    trusts: dict[tuple[str, str, str], dict[str, Any]],
    update_tag: int,
) -> None:
    """For A -> B, A is the sub-resource once it reports Trusts.

    B may discover an edge before A is imported. A's first Trusts snapshot
    must also reconcile those edges even when its outgoing list is empty.
    """
    domains = {
        sid
        for sid in collection.domains
        if collection.was_collected(sid, CollectionMethod.TRUSTS, (DOMAINS,))
    }
    if not domains:
        return
    run_write_query(
        neo4j_session,
        """
        MATCH (a:ADDomain)-[r:SAME_FOREST_TRUST|CROSS_FOREST_TRUST]->(:ADDomain)
        WHERE a.id IN $domains AND r._sub_resource_id <> a.id
        SET r._sub_resource_id = a.id
        """,
        domains=list(domains),
    )
    # Refresh B's two inbound fields on existing A-scoped edges, including
    # removals. A B-only import must not refresh A's lastupdated or provenance.
    updates = []
    for record in neo4j_session.run(
        """
        MATCH (a:ADDomain)-[r:SAME_FOREST_TRUST|CROSS_FOREST_TRUST]->(b:ADDomain)
        WHERE b.id IN $domains AND NOT a.id IN $domains AND r._sub_resource_id = a.id
        RETURN type(r) AS kind, a.id AS source, b.id AS target
        """,
        domains=list(domains),
    ):
        key = (record["kind"], record["source"], record["target"])
        updates.append({**record.data(), **trusts.pop(key, {})})
    if updates:
        run_write_query(
            neo4j_session,
            """
            UNWIND $updates AS item
            MATCH (:ADDomain {id: item.source})-[r:SAME_FOREST_TRUST|CROSS_FOREST_TRUST]->(:ADDomain {id: item.target})
            WHERE type(r) = item.kind
            SET r.tgt_delegation = item.tgt_delegation,
                r.trust_attributes_inbound = item.trust_attributes_inbound
            """,
            updates=updates,
        )

    batches: dict[tuple[str, str, bool], list[dict[str, Any]]] = defaultdict(list)
    for (kind, source, target), row in trusts.items():
        if source in domains and "trust_attributes_outbound" not in row:
            continue
        sid = source if source in domains else target
        batches[kind, sid, target in domains].append(row)
    for (kind, sid, target_collected), rows in batches.items():
        schema = EDGE_KINDS[kind].schema
        if not target_collected:
            assert isinstance(
                schema, (ADSameForestTrustMatchLink, ADCrossForestTrustMatchLink)
            )
            schema = replace(schema, properties=ADTrustOutboundMatchLinkProperties())
        load_matchlinks(
            neo4j_session,
            schema,
            rows,
            lastupdated=update_tag,
            _sub_resource_label=_SUB_RESOURCE_LABEL,
            _sub_resource_id=sid,
        )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    collection: ValidatedCollection,
    update_tag: int,
) -> None:
    for domain_sid in sorted(collection.domains):
        parameters = {"UPDATE_TAG": update_tag, "DOMAIN_SID": domain_sid}
        for data_type, schema in _NODE_SCHEMAS.items():
            if (data_type, domain_sid) not in collection.collected_methods:
                logger.info(
                    "Keeping existing %s of %s: none in this import.",
                    data_type,
                    domain_sid,
                )
                continue
            GraphJob.from_node_schema(schema, parameters).run(neo4j_session)
        for kind, edge_kind in EDGE_KINDS.items():
            if not collection.was_collected(
                domain_sid,
                edge_kind.methods,
                edge_kind.source_types,
            ):
                logger.info(
                    "Keeping existing %s edges of %s: not fully collected in this import.",
                    kind,
                    domain_sid,
                )
                continue
            GraphJob.from_matchlink(
                edge_kind.schema,
                _SUB_RESOURCE_LABEL,
                domain_sid,
                update_tag,
            ).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    reader: ReportReader,
    update_tag: int,
    collected_at: str | None = None,
) -> None:
    """Validate all input before loading nodes and relationships in batches."""
    logger.info("Importing BloodHound collection from %s", reader.source_uri)
    with open_collection(reader) as files:
        collection = validate_collection(files, collected_at)
        logger.info(
            "Validated BloodHound collection: %d file(s), %d domain(s).",
            len(collection.files),
            len(collection.domains),
        )
        load_domains(neo4j_session, collection, update_tag)
        load_objects(neo4j_session, collection, update_tag)
        load_edges(neo4j_session, collection, update_tag)
        cleanup(neo4j_session, collection, update_tag)


@timeit
def start_bloodhound_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.bloodhound_source:
        logger.info("BloodHound source not configured - skipping module.")
        return

    source = parse_report_source(config.bloodhound_source)
    with build_report_reader_for_source(source, config=config) as reader:
        sync(
            neo4j_session,
            reader,
            config.update_tag,
            collected_at=config.bloodhound_collected_at,
        )
