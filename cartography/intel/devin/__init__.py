import logging
from urllib.parse import urlsplit

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

import cartography.intel.devin.git
import cartography.intel.devin.members
import cartography.intel.devin.organizations
import cartography.intel.devin.roles
from cartography.client.core.tx import load
from cartography.config import Config
from cartography.intel.devin.util import identifier
from cartography.intel.devin.util import scoped_id
from cartography.models.devin.enterprise import DevinEnterpriseSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

DEFAULT_API_URL = "https://api.devin.ai"


def validate_api_url(value: str) -> str:
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "Devin API URL must be an HTTPS origin without credentials, path, query, or fragment"
        )
    return value.rstrip("/")


def _api_session(api_key: str) -> requests.Session:
    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=3,
                backoff_factor=1,
                status_forcelist=(429, 500, 502, 503, 504),
                allowed_methods={"GET"},
            )
        ),
    )
    session.headers.update(
        {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    )
    return session


@timeit
def start_devin_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if (
        not config.devin_api_key
        and not config.devin_enterprise_id
        and not config.devin_api_url
    ):
        logger.info("Devin Enterprise import is not configured - skipping this module.")
        return
    if not config.devin_api_key or not config.devin_enterprise_id:
        raise ValueError(
            "Devin ingestion requires an API key and a stable enterprise ID"
        )

    base_url = (
        f"{validate_api_url(config.devin_api_url or DEFAULT_API_URL)}/v3/enterprise"
    )
    enterprise_id = identifier(config.devin_enterprise_id)
    update_tag = config.update_tag
    common_job_parameters = {"UPDATE_TAG": update_tag, "ENTERPRISE_ID": enterprise_id}

    load(
        neo4j_session,
        DevinEnterpriseSchema(),
        [{"id": enterprise_id}],
        lastupdated=update_tag,
    )
    with _api_session(config.devin_api_key) as api:
        cartography.intel.devin.roles.sync(
            neo4j_session, api, base_url, enterprise_id, update_tag
        )
        cartography.intel.devin.members.sync(
            neo4j_session, api, base_url, enterprise_id, None, update_tag
        )
        cartography.intel.devin.git.sync_connections(
            neo4j_session, api, base_url, enterprise_id, update_tag
        )
        for org_id in cartography.intel.devin.organizations.sync(
            neo4j_session, api, base_url, enterprise_id, update_tag
        ):
            org_url = f"{base_url}/organizations/{scoped_id(org_id)}"
            cartography.intel.devin.members.sync(
                neo4j_session, api, org_url, enterprise_id, org_id, update_tag
            )
            cartography.intel.devin.git.sync_grants(
                neo4j_session, api, org_url, enterprise_id, org_id, update_tag
            )

    # Memberships and grants are spread across every organization, so a failed
    # read anywhere above must leave all existing records in place.
    cartography.intel.devin.git.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.devin.members.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.devin.organizations.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.devin.roles.cleanup(neo4j_session, common_job_parameters)
