"""Import Active Directory domains and users from local SharpHound CE output."""

import logging
from collections import defaultdict
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.helpers import batch
from cartography.intel.bloodhound.collection import BloodHoundImportError
from cartography.intel.bloodhound.collection import open_collection
from cartography.intel.bloodhound.parser import is_deleted
from cartography.intel.bloodhound.parser import iter_objects
from cartography.intel.bloodhound.parser import transform_node
from cartography.intel.bloodhound.parser import USERS
from cartography.intel.bloodhound.parser import validate_collection
from cartography.intel.bloodhound.parser import ValidatedCollection
from cartography.intel.common.object_store import LocalReportReader
from cartography.models.bloodhound.domain import ADDomainSchema
from cartography.models.bloodhound.user import ADUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

__all__ = ["BloodHoundImportError", "start_bloodhound_ingestion", "sync"]


@timeit
def load_users(
    neo4j_session: neo4j.Session, collection: ValidatedCollection, update_tag: int
) -> None:
    for validated in collection.files_of(USERS):
        rows = (
            transform_node(USERS, obj, validated.provenance)
            for obj in iter_objects(validated.file)
            if not is_deleted(obj)
        )
        for page in batch(rows):
            by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for row in page:
                by_domain[row["domainsid"]].append(row)
            for sid, users in by_domain.items():
                logger.info(
                    "Loading %d SharpHound users for domain %s", len(users), sid
                )
                load(
                    neo4j_session,
                    ADUserSchema(),
                    users,
                    lastupdated=update_tag,
                    DOMAIN_SID=sid,
                )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    reader: LocalReportReader,
    update_tag: int,
    collected_at: str | None = None,
) -> None:
    """Validate the collection before writing, then reconcile users per domain."""
    with open_collection(reader) as files:
        collection = validate_collection(files, collected_at)
        logger.info("Loading %d SharpHound domains", len(collection.domain_rows))
        load(
            neo4j_session,
            ADDomainSchema(),
            collection.domain_rows.values(),
            lastupdated=update_tag,
        )
        load_users(neo4j_session, collection, update_tag)

    for sid in collection.domain_rows:
        if (USERS, sid) in collection.collected_types:
            parameters = {"UPDATE_TAG": update_tag, "DOMAIN_SID": sid}
            GraphJob.from_node_schema(ADUserSchema(), parameters).run(neo4j_session)


@timeit
def start_bloodhound_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.bloodhound_source:
        logger.info("BloodHound source not configured - skipping module.")
        return
    sync(
        neo4j_session,
        LocalReportReader(config.bloodhound_source),
        config.update_tag,
        config.bloodhound_collected_at,
    )
