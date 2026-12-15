import logging

import neo4j

import cartography.intel.zitadel.administrators
import cartography.intel.zitadel.applications
import cartography.intel.zitadel.authorizations
import cartography.intel.zitadel.credentials
import cartography.intel.zitadel.instance
import cartography.intel.zitadel.organizations
import cartography.intel.zitadel.project_grants
import cartography.intel.zitadel.projects
import cartography.intel.zitadel.users
from cartography.config import Config
from cartography.intel.zitadel.util import build_session
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_zitadel_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of ZITADEL data. Otherwise warn and exit.

    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.zitadel_url or not config.zitadel_token:
        logger.info(
            "ZITADEL import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    base_url = config.zitadel_url.rstrip("/")
    with build_session(config.zitadel_token) as api_session:
        instance_id = cartography.intel.zitadel.instance.sync(
            neo4j_session, api_session, base_url, config.update_tag
        )
        common_job_parameters = {
            "UPDATE_TAG": config.update_tag,
            "INSTANCE_ID": instance_id,
        }
        # Organizations, users, and projects load first: the nodes that follow
        # link to them.
        for module in (
            cartography.intel.zitadel.organizations,
            cartography.intel.zitadel.users,
        ):
            module.sync(neo4j_session, api_session, base_url, common_job_parameters)
        project_ids = cartography.intel.zitadel.projects.sync(
            neo4j_session, api_session, base_url, common_job_parameters
        )
        cartography.intel.zitadel.applications.sync(
            neo4j_session, api_session, base_url, common_job_parameters, project_ids
        )
        for module in (
            cartography.intel.zitadel.project_grants,
            cartography.intel.zitadel.authorizations,
            cartography.intel.zitadel.administrators,
            cartography.intel.zitadel.credentials,
        ):
            module.sync(neo4j_session, api_session, base_url, common_job_parameters)
