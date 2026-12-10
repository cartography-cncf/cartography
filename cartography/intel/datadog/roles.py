import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import DatadogIncompleteListError
from cartography.intel.datadog.util import get_object
from cartography.intel.datadog.util import paginated_get
from cartography.intel.datadog.util import relationship_ids
from cartography.intel.datadog.util import scoped_id
from cartography.intel.datadog.util import scoped_ids
from cartography.models.datadog.permission import DatadogPermissionSchema
from cartography.models.datadog.role import DatadogRoleSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    roles = paginated_get(api_session, base_url, "/api/v2/roles")
    if not roles:
        raise DatadogIncompleteListError("Datadog returned no roles.")
    return roles


@timeit
def get_permissions(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    body = get_object(api_session, base_url, "/api/v2/permissions")
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, list):
        raise DatadogIncompleteListError(
            "Datadog returned a permissions response without a data list."
        )
    # Every organization has a non-empty permission catalog, so an empty one
    # means the read failed. Loading it would let cleanup delete every permission.
    if not data:
        raise DatadogIncompleteListError("Datadog returned no permissions.")
    return data


def transform(
    raw_roles: list[dict[str, Any]],
    raw_permissions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    permission_names = {
        permission["id"]: permission["attributes"]["name"]
        for permission in raw_permissions
    }
    roles = []
    for role in raw_roles:
        attributes = role.get("attributes") or {}
        permission_ids = relationship_ids(role, "permissions")
        unknown = [pid for pid in permission_ids if pid not in permission_names]
        if unknown:
            logger.warning(
                "Datadog role %s grants %d permissions missing from /api/v2/permissions; "
                "keeping their IDs.",
                role["id"],
                len(unknown),
            )
        roles.append(
            {
                "id": role["id"],
                "name": attributes.get("name"),
                "created_at": attributes.get("created_at"),
                "modified_at": attributes.get("modified_at"),
                "user_count": attributes.get("user_count"),
                "receives_permissions_from": attributes.get(
                    "receives_permissions_from",
                ),
                "permissions": sorted(
                    {permission_names.get(pid, pid) for pid in permission_ids},
                ),
                "permission_ids": [
                    pid for pid in permission_ids if pid in permission_names
                ],
            },
        )
    return roles


def transform_permissions(
    raw_permissions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    permissions = []
    for permission in raw_permissions:
        attributes = permission.get("attributes") or {}
        permissions.append(
            {
                "id": permission["id"],
                "name": attributes.get("name"),
                "display_name": attributes.get("display_name"),
                "description": attributes.get("description"),
                "group_name": attributes.get("group_name"),
                "display_type": attributes.get("display_type"),
                "restricted": attributes.get("restricted"),
                "created_at": attributes.get("created"),
            },
        )
    return permissions


@timeit
def load_permissions(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d Datadog permissions for organization %s",
        len(data),
        org_id,
    )
    load(
        neo4j_session,
        DatadogPermissionSchema(),
        (
            dict(
                permission,
                id=scoped_id(org_id, permission["id"]),
                provider_id=permission["id"],
            )
            for permission in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def load_roles(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info("Loading %d Datadog roles for organization %s", len(data), org_id)
    load(
        neo4j_session,
        DatadogRoleSchema(),
        (
            dict(
                role,
                id=scoped_id(org_id, role["id"]),
                provider_id=role["id"],
                permission_node_ids=scoped_ids(org_id, role["permission_ids"]),
            )
            for role in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(DatadogRoleSchema(), common_job_parameters).run(
        neo4j_session,
    )
    GraphJob.from_node_schema(DatadogPermissionSchema(), common_job_parameters).run(
        neo4j_session,
    )
