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
from cartography.models.vultr.reserved_ip import VultrReservedIPSchema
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
    """Sync reserved IPs. Instances must be loaded first."""
    load_reserved_ips(
        neo4j_session,
        (
            ip
            for page in get_reserved_ips(session)
            for ip in transform_reserved_ips(page)
        ),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_reserved_ips(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/reserved-ips", "reserved_ips")


def transform_reserved_ips(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "ip_address": _single_address(reserved_ip),
            "id": reserved_ip["id"],
            "label": empty_to_none(reserved_ip.get("label")),
            "region": reserved_ip.get("region"),
            "ip_type": reserved_ip.get("ip_type"),
            "subnet": reserved_ip["subnet"],
            "subnet_size": reserved_ip.get("subnet_size"),
            "instance_id": empty_to_none(reserved_ip.get("instance_id")),
        }
        for reserved_ip in page
    ]


def _single_address(reserved_ip: dict[str, Any]) -> str | None:
    full_prefix = 32 if reserved_ip.get("ip_type") == "v4" else 128
    if reserved_ip.get("subnet_size") == full_prefix:
        return reserved_ip["subnet"]
    return None


@timeit
def load_reserved_ips(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrReservedIPSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrReservedIPSchema(), common_job_parameters).run(
        neo4j_session,
    )
