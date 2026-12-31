import json
import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.tailscale.key import TailscaleAuthKeySchema
from cartography.models.tailscale.key import TailscaleFederatedIdentitySchema
from cartography.models.tailscale.key import TailscaleOAuthClientSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)
# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)

_SCHEMAS_BY_KEY_TYPE: dict[str, CartographyNodeSchema] = {
    "client": TailscaleOAuthClientSchema(),
    "federated": TailscaleFederatedIdentitySchema(),
    "auth": TailscaleAuthKeySchema(),
}


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: dict[str, Any],
    org: str,
) -> None:
    keys = get(api_session, common_job_parameters["BASE_URL"], org)
    if keys is None:
        return
    for key_type, keys_of_type in transform(keys).items():
        load(
            neo4j_session,
            _SCHEMAS_BY_KEY_TYPE[key_type],
            keys_of_type,
            lastupdated=common_job_parameters["UPDATE_TAG"],
            org=org,
        )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    org: str,
) -> list[dict[str, Any]] | None:
    """
    Return None when the keys cannot be read, so the caller keeps the existing
    nodes instead of cleaning them up as if none existed.
    """
    req = api_session.get(
        f"{base_url}/tailnet/{org}/keys",
        params={"all": "true"},
        timeout=_TIMEOUT,
    )
    if req.status_code in (403, 404):
        logger.warning(
            "Tailscale keys endpoint returned %s for tailnet %s; skipping. Grant "
            "the auth_keys:read, oauth_keys:read, and federated_keys:read scopes "
            "to sync them.",
            req.status_code,
            org,
        )
        return None
    req.raise_for_status()
    return req.json()["keys"]


def transform(keys: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """
    Group the keys by type. API access tokens are left out: they do not
    register devices.
    """
    keys_by_type: dict[str, list[dict[str, Any]]] = {
        key_type: [] for key_type in _SCHEMAS_BY_KEY_TYPE
    }
    for key in keys:
        key_type = key.get("keyType")
        if key_type not in keys_by_type:
            continue
        if key_type == "auth":
            device_create = (
                (key.get("capabilities") or {}).get("devices", {}).get("create", {})
            )
            key["reusable"] = device_create.get("reusable")
            key["ephemeral"] = device_create.get("ephemeral")
            key["preauthorized"] = device_create.get("preauthorized")
            key["tags"] = device_create.get("tags", [])
        if key.get("customClaimRules"):
            key["custom_claim_rules"] = json.dumps(
                key["customClaimRules"], sort_keys=True
            )
        key["tag_ids"] = key.get("tags") or []
        keys_by_type[key_type].append(key)
    return keys_by_type


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    for schema in _SCHEMAS_BY_KEY_TYPE.values():
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
