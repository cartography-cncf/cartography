import logging

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

import cartography.intel.openai.adminapikeys
import cartography.intel.openai.apikeys
import cartography.intel.openai.projects
import cartography.intel.openai.serviceaccounts
import cartography.intel.openai.users
from cartography.client.core.tx import load
from cartography.config import Config
from cartography.intel.openai.util import get_data_retention
from cartography.intel.openai.util import REQUEST_TIMEOUT
from cartography.models.openai.organization import OpenAIOrganizationSchema
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync_organization(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    org_id: str,
    update_tag: int,
) -> None:
    retention = get_data_retention(
        api_session,
        f"{base_url}/organization/data_retention",
        timeout=REQUEST_TIMEOUT,
    )
    load(
        neo4j_session,
        OpenAIOrganizationSchema(),
        [{"id": org_id, "data_retention": retention.get("type")}],
        lastupdated=update_tag,
    )


@timeit
def start_openai_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of OpenAI data. Otherwise warn and exit
    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """

    if not config.openai_apikey or not config.openai_org_id:
        logger.info(
            "OpenAI import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    # Create requests sessions
    api_session = requests.session()
    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    api_session.mount("https://", HTTPAdapter(max_retries=retry_policy))
    api_session.headers.update(
        {
            "Authorization": f"Bearer {config.openai_apikey}",
            "OpenAI-Organization": config.openai_org_id,
        }
    )

    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "BASE_URL": "https://api.openai.com/v1",
        "ORG_ID": config.openai_org_id,
    }

    sync_organization(
        neo4j_session,
        api_session,
        common_job_parameters["BASE_URL"],
        config.openai_org_id,
        config.update_tag,
    )
    cartography.intel.openai.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        ORG_ID=config.openai_org_id,
    )

    known_project_key_ids: set[str] = set()
    for project in cartography.intel.openai.projects.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        ORG_ID=config.openai_org_id,
    ):
        project_job_parameters = {
            "UPDATE_TAG": config.update_tag,
            "BASE_URL": "https://api.openai.com/v1",
            "ORG_ID": config.openai_org_id,
            "project_id": project["id"],
        }
        cartography.intel.openai.serviceaccounts.sync(
            neo4j_session,
            api_session,
            project_job_parameters,
            project_id=project["id"],
        )
        known_project_key_ids |= cartography.intel.openai.apikeys.sync(
            neo4j_session,
            api_session,
            project_job_parameters,
            project_id=project["id"],
        )

    cartography.intel.openai.adminapikeys.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        ORG_ID=config.openai_org_id,
        known_project_key_ids=known_project_key_ids,
    )

    # DEPRECATED: one-off migration that sweeps API keys and service accounts
    # orphaned before project cleanup cascaded to them. It will be removed in v1.0.0.
    run_analysis_job(
        "openai_orphaned_project_resources_migration.json",
        neo4j_session,
        common_job_parameters,
    )
