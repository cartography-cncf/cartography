import logging
from typing import Any

import neo4j
import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

import cartography.intel.tailscale.acls
import cartography.intel.tailscale.devices
import cartography.intel.tailscale.grants
import cartography.intel.tailscale.keys
import cartography.intel.tailscale.postureintegrations
import cartography.intel.tailscale.postureresolution
import cartography.intel.tailscale.services
import cartography.intel.tailscale.tailnets
import cartography.intel.tailscale.users
from cartography.config import Config
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)

_OAUTH_TIMEOUT = (10, 30)
_TIMEOUT = (60, 60)


def _get_oauth_client_credentials(config: Config) -> tuple[str, str] | None:
    if not config.tailscale_oauth_client_id or not config.tailscale_oauth_client_secret:
        return None
    return config.tailscale_oauth_client_id, config.tailscale_oauth_client_secret


def _mint_oauth_bearer(
    api_session: requests.Session,
    base_url: str,
    client_id: str,
    client_secret: str,
) -> str:
    response = api_session.post(
        f"{base_url.rstrip('/')}/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
        headers={"Authorization": None},
        timeout=_OAUTH_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["access_token"]


def _attach_oauth_refresh(
    api_session: requests.Session,
    base_url: str,
    client_id: str,
    client_secret: str,
) -> None:
    """
    Tailscale OAuth access tokens expire after one hour, which a large tailnet
    sync can outrun. Install a response hook that re-mints the bearer once on
    401 and retries the original request.
    """
    token_url = f"{base_url.rstrip('/')}/oauth/token"
    retried_request_ids: set[int] = set()

    def _refresh_on_unauthorized(
        response: requests.Response,
        *args: Any,
        **kwargs: Any,
    ) -> requests.Response:
        if response.status_code != 401:
            return response
        if response.request.url == token_url:
            return response
        request_id = id(response.request)
        if request_id in retried_request_ids:
            retried_request_ids.discard(request_id)
            return response
        logger.info("Tailscale returned 401; re-minting OAuth bearer and retrying.")
        new_token = _mint_oauth_bearer(
            api_session,
            base_url,
            client_id,
            client_secret,
        )
        api_session.headers["Authorization"] = f"Bearer {new_token}"
        retried = response.request.copy()
        retried.headers["Authorization"] = f"Bearer {new_token}"
        retried_request_ids.add(id(retried))
        response.close()
        try:
            return api_session.send(retried, **kwargs)
        finally:
            retried_request_ids.discard(id(retried))

    api_session.hooks["response"].append(_refresh_on_unauthorized)


def resolve_tailnet(api_session: requests.Session, base_url: str, org: str) -> str:
    """
    Return the tailnet ID behind ``-``, Tailscale's shorthand for the credential's own
    tailnet. Two credentials configured with ``-`` would otherwise share one tailnet node
    and delete each other's inventory.
    """
    if org != "-":
        return org
    # Shared-in users belong to another tailnet, so only members name this one.
    response = api_session.get(
        f"{base_url}/tailnet/-/users",
        params={"type": "member"},
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    for member in response.json()["users"]:
        if member.get("tailnetId"):
            return member["tailnetId"]
    raise ValueError(
        "Tailscale named no tailnet for the '-' shorthand; set --tailscale-org to the Tailnet ID.",
    )


def migrate_shorthand_tailnet(neo4j_session: neo4j.Session, tailnet_id: str) -> None:
    # DEPRECATED: renames the tailnet node that earlier versions keyed on the literal "-".
    # Remove in v1.0.0.
    run_analysis_job(
        "tailscale_tailnet_id_migration.json",
        neo4j_session,
        {"TAILNET_ID": tailnet_id},
    )


@timeit
def start_tailscale_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of Tailscale data. Otherwise warn and exit
    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """

    oauth_client_credentials = _get_oauth_client_credentials(config)
    has_oauth_client = oauth_client_credentials is not None
    if not config.tailscale_org or not (config.tailscale_token or has_oauth_client):
        logger.info(
            "Tailscale import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    if config.tailscale_token and has_oauth_client:
        logger.warning(
            "Both --tailscale-token-env-var and --tailscale-oauth-client-* are "
            "set; using the OAuth client.",
        )

    api_session = requests.session()
    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    api_session.mount("https://", HTTPAdapter(max_retries=retry_policy))

    if oauth_client_credentials:
        oauth_client_id, oauth_client_secret = oauth_client_credentials
        bearer_token = _mint_oauth_bearer(
            api_session,
            config.tailscale_base_url,
            oauth_client_id,
            oauth_client_secret,
        )
        api_session.headers.update({"Authorization": f"Bearer {bearer_token}"})
        _attach_oauth_refresh(
            api_session,
            config.tailscale_base_url,
            oauth_client_id,
            oauth_client_secret,
        )
    else:
        api_session.headers.update(
            {"Authorization": f"Bearer {config.tailscale_token}"},
        )

    org = resolve_tailnet(api_session, config.tailscale_base_url, config.tailscale_org)
    if org != config.tailscale_org:
        migrate_shorthand_tailnet(neo4j_session, org)
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "BASE_URL": config.tailscale_base_url,
        "org": org,
    }

    cartography.intel.tailscale.tailnets.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=org,
    )

    users = cartography.intel.tailscale.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=org,
    )

    devices, device_posture_attributes = cartography.intel.tailscale.devices.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=org,
    )

    cartography.intel.tailscale.postureintegrations.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=org,
    )

    services = cartography.intel.tailscale.services.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=org,
    )

    postures, posture_conditions, grants, groups = (
        cartography.intel.tailscale.acls.sync(
            neo4j_session,
            api_session,
            common_job_parameters,
            org=org,
            users=users,
        )
    )

    # Keys link to the tags that the ACL sync loads, so they sync after it.
    cartography.intel.tailscale.keys.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        org=config.tailscale_org,
    )

    posture_matches = cartography.intel.tailscale.postureresolution.sync(
        neo4j_session,
        org=org,
        update_tag=config.update_tag,
        postures=postures,
        posture_conditions=posture_conditions,
        device_posture_attributes=device_posture_attributes,
    )

    cartography.intel.tailscale.grants.sync(
        neo4j_session,
        org=org,
        update_tag=config.update_tag,
        grants=grants,
        devices=devices,
        groups=groups,
        tags=[],  # Tags are resolved from device data directly
        users=users,
        services=services,
        posture_matches=posture_matches,
    )
