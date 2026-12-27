import logging
from collections.abc import Iterator
from typing import Any
from zipfile import ZipFile

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.intel.bloodhound.parser import memberships
from cartography.intel.bloodhound.parser import node
from cartography.intel.bloodhound.parser import object_domain
from cartography.intel.bloodhound.parser import records
from cartography.intel.bloodhound.parser import validate
from cartography.models.bloodhound.computer import ADComputerSchema
from cartography.models.bloodhound.domain import ADDomainSchema
from cartography.models.bloodhound.group import ADGroupSchema
from cartography.models.bloodhound.relationships import ADMemberOfMatchLink
from cartography.models.bloodhound.user import ADUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

SCHEMAS = {
    "groups": ADGroupSchema(),
    "users": ADUserSchema(),
    "computers": ADComputerSchema(),
}


@timeit
def sync(neo4j_session: neo4j.Session, source: str, update_tag: int) -> None:
    with ZipFile(source) as archive:
        domains, files = validate(archive)
        load(
            neo4j_session,
            ADDomainSchema(),
            domains.values(),
            lastupdated=update_tag,
            source_uri=f"{source}!{files['domains']}",
        )
        for sid in domains:
            logger.info("Importing SharpHound objects for domain %s", sid)
            for kind, schema in SCHEMAS.items():
                rows = (node(obj, sid) for obj in objects(archive, files[kind], sid))
                load(
                    neo4j_session,
                    schema,
                    rows,
                    lastupdated=update_tag,
                    DOMAIN_SID=sid,
                    source_uri=f"{archive.filename}!{files[kind]}",
                )

        # A member can belong to a different domain. Load all endpoints first.
        for sid in domains:
            for kind in SCHEMAS:
                edges = (
                    edge
                    for obj in objects(archive, files[kind], sid)
                    for edge in memberships(kind, obj)
                )
                load_matchlinks(
                    neo4j_session,
                    ADMemberOfMatchLink(),
                    edges,
                    lastupdated=update_tag,
                    _sub_resource_label="ADDomain",
                    _sub_resource_id=sid,
                )

    for sid in domains:
        GraphJob.from_matchlink(ADMemberOfMatchLink(), "ADDomain", sid, update_tag).run(
            neo4j_session
        )
        parameters = {"UPDATE_TAG": update_tag, "DOMAIN_SID": sid}
        for schema in SCHEMAS.values():
            GraphJob.from_node_schema(schema, parameters).run(neo4j_session)


def objects(archive: ZipFile, filename: str, sid: str) -> Iterator[dict[str, Any]]:
    for obj in records(archive, filename):
        if not obj.get("IsDeleted") and object_domain(obj) == sid:
            yield obj


@timeit
def start_bloodhound_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.bloodhound_source:
        logger.info("BloodHound source not configured - skipping module.")
        return
    sync(neo4j_session, config.bloodhound_source, config.update_tag)
