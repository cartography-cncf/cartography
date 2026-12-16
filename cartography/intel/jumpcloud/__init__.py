import logging

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import cartography.intel.jumpcloud.applications
import cartography.intel.jumpcloud.systems
import cartography.intel.jumpcloud.tenant
import cartography.intel.jumpcloud.users
from cartography.config import Config
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_jumpcloud_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of JumpCloud data. Otherwise warn and exit.
    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.jumpcloud_api_key:
        logger.info(
            "JumpCloud import is not configured - skipping this module. "
            "Set jumpcloud_api_key (x-api-key auth).",
        )
        return

    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist={429, 500, 502, 503, 504},
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update(
        {
            "x-api-key": config.jumpcloud_api_key,
            "Content-Type": "application/json",
        }
    )
    org_id = config.jumpcloud_org_id or cartography.intel.jumpcloud.tenant.get_org_id(
        session
    )
    # A multi-tenant admin key reaches several organizations, and JumpCloud
    # reads the one a request is for from x-org-id.
    session.headers["x-org-id"] = org_id

    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "ORG_ID": org_id,
    }

    cartography.intel.jumpcloud.tenant.sync(
        neo4j_session,
        org_id,
        config.update_tag,
    )
    cartography.intel.jumpcloud.users.sync(
        neo4j_session,
        session,
        org_id,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.jumpcloud.systems.sync(
        neo4j_session,
        session,
        org_id,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.jumpcloud.applications.sync(
        neo4j_session,
        session,
        org_id,
        config.update_tag,
        common_job_parameters,
    )
