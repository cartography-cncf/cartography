from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.devin.util import get_items
from cartography.intel.devin.util import role_id
from cartography.models.devin.role import DevinRoleSchema
from cartography.util import timeit


@timeit
def get(api: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_items(api, f"{base_url}/roles")


def transform(roles: list[dict[str, Any]], enterprise_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": role_id(enterprise_id, role),
            "role_id": role["role_id"],
            "role_type": role["role_type"],
            "role_name": role["role_name"],
            "is_default": role.get("is_default"),
        }
        for role in roles
    ]


@timeit
def load_roles(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        DevinRoleSchema(),
        data,
        lastupdated=update_tag,
        ENTERPRISE_ID=enterprise_id,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api: requests.Session,
    base_url: str,
    enterprise_id: str,
    update_tag: int,
) -> None:
    roles = get(api, base_url)
    load_roles(
        neo4j_session, transform(roles, enterprise_id), enterprise_id, update_tag
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(DevinRoleSchema(), common_job_parameters).run(
        neo4j_session
    )
