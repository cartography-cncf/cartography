from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.devin.util import get_items
from cartography.intel.devin.util import identifier
from cartography.intel.devin.util import scope_id
from cartography.models.devin.organization import DevinOrganizationSchema
from cartography.util import timeit


@timeit
def get(api: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_items(api, f"{base_url}/organizations")


def transform(
    organizations: list[dict[str, Any]], enterprise_id: str
) -> list[dict[str, Any]]:
    return [
        {
            "id": scope_id(enterprise_id, identifier(org["org_id"])),
            "org_id": org["org_id"],
            "name": org["name"],
        }
        for org in organizations
    ]


@timeit
def load_organizations(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        DevinOrganizationSchema(),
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
) -> list[str]:
    organizations = transform(get(api, base_url), enterprise_id)
    load_organizations(neo4j_session, organizations, enterprise_id, update_tag)
    return [org["org_id"] for org in organizations]


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(DevinOrganizationSchema(), common_job_parameters).run(
        neo4j_session
    )
