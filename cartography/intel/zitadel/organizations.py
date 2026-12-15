import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.zitadel.organization import ZitadelOrganizationSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    load_organizations(
        neo4j_session,
        (
            org
            for page in get(api_session, base_url)
            for org in transform(page, instance_id)
        ),
        instance_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(api_session: requests.Session, base_url: str) -> Iterator[list[dict[str, Any]]]:
    return search(
        api_session,
        base_url,
        "/v2/organizations/_search",
        "result",
        pagination_field="query",
    )


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": scoped_id(instance_id, org["id"]),
            "organization_id": org["id"],
            "name": org.get("name"),
            "state": org.get("state"),
            "primary_domain": org.get("primaryDomain"),
            "creation_date": org.get("details", {}).get("creationDate"),
            "change_date": org.get("details", {}).get("changeDate"),
        }
        for org in page
    ]


@timeit
def load_organizations(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelOrganizationSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelOrganizationSchema(), common_job_parameters).run(
        neo4j_session
    )
