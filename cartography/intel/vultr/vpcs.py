import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.vultr.util import empty_to_none
from cartography.intel.vultr.util import get_paginated
from cartography.models.vultr.vpc import VultrVPCSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    load_vpcs(
        neo4j_session,
        (vpc for page in get_vpcs(session) for vpc in transform_vpcs(page)),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_vpcs(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/vpcs", "vpcs")


def transform_vpcs(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for vpc in page:
        v4_subnet = empty_to_none(vpc.get("v4_subnet"))
        v4_subnet_mask = vpc.get("v4_subnet_mask")
        result.append(
            {
                "id": vpc["id"],
                "description": empty_to_none(vpc.get("description")),
                "region": vpc.get("region"),
                "v4_subnet": v4_subnet,
                "v4_subnet_mask": v4_subnet_mask,
                "cidr": (
                    f"{v4_subnet}/{v4_subnet_mask}"
                    if v4_subnet and v4_subnet_mask is not None
                    else None
                ),
                "date_created": vpc.get("date_created"),
            },
        )
    return result


@timeit
def load_vpcs(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrVPCSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrVPCSchema(), common_job_parameters).run(
        neo4j_session,
    )
