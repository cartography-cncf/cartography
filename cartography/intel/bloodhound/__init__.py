import logging
from zipfile import ZipFile

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.intel.bloodhound.parser import memberships
from cartography.intel.bloodhound.parser import node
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
        sid, files = validate(archive)
        logger.info("Importing SharpHound membership for domain %s", sid)
        for kind, schema in {"domains": ADDomainSchema(), **SCHEMAS}.items():
            rows = (
                node(obj, sid)
                for obj in records(archive, files[kind])
                if not obj.get("IsDeleted")
            )
            load(
                neo4j_session,
                schema,
                rows,
                lastupdated=update_tag,
                DOMAIN_SID=sid,
                source_uri=f"{source}!{files[kind]}",
            )

        # All endpoints now exist. Primary group rows run last so they win ties.
        for kind in SCHEMAS:
            edges = (
                edge
                for obj in records(archive, files[kind])
                if not obj.get("IsDeleted")
                for edge in memberships(kind, obj, sid)
            )
            load_matchlinks(
                neo4j_session,
                ADMemberOfMatchLink(),
                edges,
                lastupdated=update_tag,
                _sub_resource_label="ADDomain",
                _sub_resource_id=sid,
            )

    GraphJob.from_matchlink(ADMemberOfMatchLink(), "ADDomain", sid, update_tag).run(
        neo4j_session
    )
    parameters = {"UPDATE_TAG": update_tag, "DOMAIN_SID": sid}
    for schema in SCHEMAS.values():
        GraphJob.from_node_schema(schema, parameters).run(neo4j_session)


@timeit
def start_bloodhound_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.bloodhound_source:
        logger.info("BloodHound source not configured - skipping module.")
        return
    sync(neo4j_session, config.bloodhound_source, config.update_tag)
