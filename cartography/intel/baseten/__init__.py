import logging

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

import cartography.intel.baseten.apikeys
import cartography.intel.baseten.environment_groups
import cartography.intel.baseten.models
import cartography.intel.baseten.organization
import cartography.intel.baseten.secrets
import cartography.intel.baseten.teams
import cartography.intel.baseten.users
from cartography.config import Config
from cartography.intel.baseten.util import BASE_URL
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_baseten_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of Baseten data. Otherwise warn and exit
    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.baseten_api_key:
        logger.info(
            "Baseten import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    # Complete every API read before any graph writes or cleanup.
    with requests.session() as api_session:
        api_session.mount("https://", HTTPAdapter(max_retries=retry_policy))
        api_session.headers.update(
            {"Authorization": f"Bearer {config.baseten_api_key}"}
        )
        cartography.intel.baseten.users.require_organization_admin(
            api_session, BASE_URL
        )
        organization = cartography.intel.baseten.organization.get(api_session, BASE_URL)
        teams = cartography.intel.baseten.teams.get(api_session, BASE_URL)
        users = cartography.intel.baseten.users.get(api_session, BASE_URL)
        models = cartography.intel.baseten.models.get(api_session, BASE_URL)
        secrets = cartography.intel.baseten.secrets.get(api_session, BASE_URL, teams)
        apikeys = cartography.intel.baseten.apikeys.get(api_session, BASE_URL)
        environment_groups = cartography.intel.baseten.environment_groups.get(
            api_session,
            BASE_URL,
            [team["id"] for team in teams],
        )

    organization = cartography.intel.baseten.organization.transform(organization)
    team_ids_by_name = {team["name"]: team["id"] for team in teams}
    models = cartography.intel.baseten.models.transform(models, team_ids_by_name)
    org_id = organization["org_id"]
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "ORG_ID": org_id,
    }
    logger.info(
        "Syncing Baseten organization %s (%s)",
        organization.get("name"),
        org_id,
    )
    cartography.intel.baseten.organization.load_organization(
        neo4j_session,
        organization,
        config.update_tag,
    )
    cartography.intel.baseten.teams.load_teams(
        neo4j_session,
        teams,
        org_id,
        config.update_tag,
    )
    # Users and models precede the API keys and environment groups that link to them.
    cartography.intel.baseten.users.sync(
        neo4j_session,
        users,
        common_job_parameters,
    )
    cartography.intel.baseten.models.load_models(
        neo4j_session,
        models,
        org_id,
        config.update_tag,
    )
    cartography.intel.baseten.models.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.baseten.secrets.sync(
        neo4j_session,
        secrets,
        common_job_parameters,
    )
    cartography.intel.baseten.apikeys.sync(
        neo4j_session,
        apikeys,
        common_job_parameters,
        team_ids_by_name,
        models,
    )
    cartography.intel.baseten.environment_groups.sync(
        neo4j_session,
        environment_groups,
        common_job_parameters,
    )
    cartography.intel.baseten.teams.cleanup(neo4j_session, common_job_parameters)
