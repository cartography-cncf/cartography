import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import paginated_get
from cartography.intel.datadog.util import relationship_id
from cartography.intel.datadog.util import scoped_id
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.datadog.credential import DatadogAccessTokenSchema
from cartography.models.datadog.credential import DatadogAPIKeySchema
from cartography.models.datadog.credential import DatadogApplicationKeySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get_api_keys(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    """List API keys without `include`, whose related users carry email addresses."""
    return paginated_get(api_session, base_url, "/api/v2/api_keys")


@timeit
def get_application_keys(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    return paginated_get(api_session, base_url, "/api/v2/application_keys")


@timeit
def get_access_tokens(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    return paginated_get(api_session, base_url, "/api/v2/personal_access_tokens")


def _sorted_scopes(scopes: list[str] | None) -> list[str]:
    return sorted(set(scopes or []))


def transform_api_keys(raw_keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Copy API key metadata only, never the key or its last four characters."""
    keys = []
    for key in raw_keys:
        attributes = key.get("attributes") or {}
        keys.append(
            {
                "id": key["id"],
                "name": attributes.get("name"),
                "category": attributes.get("category"),
                "remote_config_read_enabled": attributes.get(
                    "remote_config_read_enabled",
                ),
                "created_at": attributes.get("created_at"),
                "modified_at": attributes.get("modified_at"),
                "last_used_at": attributes.get("date_last_used"),
                "created_by_id": relationship_id(key, "created_by"),
            },
        )
    return keys


def transform_application_keys(
    raw_keys: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Copy application key metadata only, never the key or its last four characters.

    Datadog returns null scopes for a key that carries all of its owner's
    permissions, which Cartography records as `unscoped`.
    """
    keys = []
    for key in raw_keys:
        attributes = key.get("attributes") or {}
        scopes = attributes.get("scopes")
        keys.append(
            {
                "id": key["id"],
                "name": attributes.get("name"),
                "scopes": _sorted_scopes(scopes),
                "unscoped": not scopes,
                "created_at": attributes.get("created_at"),
                "last_used_at": attributes.get("last_used_at"),
                "owner_id": relationship_id(key, "owned_by"),
            },
        )
    return keys


TOKEN_TYPES = {
    "personal_access_tokens": "personal",
    "service_access_tokens": "service",
}


def transform_access_tokens(
    raw_tokens: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Copy access token metadata only, never the token or its public portion."""
    tokens = []
    for token in raw_tokens:
        attributes = token.get("attributes") or {}
        raw_type = token.get("type") or ""
        tokens.append(
            {
                "id": token["id"],
                "token_type": TOKEN_TYPES.get(raw_type, raw_type),
                "name": attributes.get("name"),
                "scopes": _sorted_scopes(attributes.get("scopes")),
                "leaked": relationship_id(token, "leak_information") is not None,
                "created_at": attributes.get("created_at"),
                "modified_at": attributes.get("modified_at"),
                "expires_at": attributes.get("expires_at"),
                "last_used_at": attributes.get("last_used_at"),
                "owner_id": relationship_id(token, "owned_by"),
            },
        )
    return tokens


def _optional_node_id(org_id: str, provider_id: str | None) -> str | None:
    return scoped_id(org_id, provider_id) if provider_id else None


def _load(
    neo4j_session: neo4j.Session,
    schema: CartographyNodeSchema,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d %s nodes for Datadog organization %s",
        len(data),
        schema.label,
        org_id,
    )
    load(
        neo4j_session,
        schema,
        (
            dict(
                item,
                id=scoped_id(org_id, item["id"]),
                provider_id=item["id"],
                owner_node_id=_optional_node_id(org_id, item.get("owner_id")),
                created_by_node_id=_optional_node_id(
                    org_id,
                    item.get("created_by_id"),
                ),
            )
            for item in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def load_api_keys(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    _load(neo4j_session, DatadogAPIKeySchema(), data, org_id, update_tag)


@timeit
def load_application_keys(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    _load(neo4j_session, DatadogApplicationKeySchema(), data, org_id, update_tag)


@timeit
def load_access_tokens(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    _load(neo4j_session, DatadogAccessTokenSchema(), data, org_id, update_tag)


@timeit
def cleanup_api_keys(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(DatadogAPIKeySchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def cleanup_application_keys(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        DatadogApplicationKeySchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def cleanup_access_tokens(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        DatadogAccessTokenSchema(),
        common_job_parameters,
    ).run(neo4j_session)
