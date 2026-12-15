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
from cartography.models.vultr.instance import VultrInstanceSchema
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
    """
    Sync compute instances.

    Firewall groups and VPCs must be loaded first so the PROTECTS and
    MEMBER_OF_VULTR_VPC relationships find their targets.
    """
    load_instances(
        neo4j_session,
        (
            instance
            for page in get_instances(session)
            for instance in transform_instances(page)
        ),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_instances(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/instances", "instances")


def transform_instances(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # `default_password` (the initial root password) and `kvm` (a console URL
    # that embeds an access token) are credentials and are dropped here.
    result: list[dict[str, Any]] = []
    for instance in page:
        result.append(
            {
                "id": instance["id"],
                "label": empty_to_none(instance.get("label")),
                "hostname": empty_to_none(instance.get("hostname")),
                "region": instance.get("region"),
                "plan": instance.get("plan"),
                "vcpu_count": instance.get("vcpu_count"),
                "ram": instance.get("ram"),
                "disk": instance.get("disk"),
                "allowed_bandwidth": instance.get("allowed_bandwidth"),
                "os": empty_to_none(instance.get("os")),
                "os_id": instance.get("os_id"),
                "app_id": instance.get("app_id") or None,
                "image_id": empty_to_none(instance.get("image_id")),
                "snapshot_id": empty_to_none(instance.get("snapshot_id")),
                "is_os_eol": instance.get("is_os_eol"),
                "status": instance.get("status"),
                "power_status": instance.get("power_status"),
                "server_status": instance.get("server_status"),
                "main_ip": _ip_or_none(instance.get("main_ip")),
                "netmask_v4": empty_to_none(instance.get("netmask_v4")),
                "gateway_v4": _ip_or_none(instance.get("gateway_v4")),
                "internal_ip": empty_to_none(instance.get("internal_ip")),
                "v6_main_ip": empty_to_none(instance.get("v6_main_ip")),
                "v6_network": empty_to_none(instance.get("v6_network")),
                "v6_network_size": instance.get("v6_network_size") or None,
                "firewall_group_id": empty_to_none(instance.get("firewall_group_id")),
                "features": instance.get("features"),
                "tags": instance.get("tags"),
                "user_scheme": empty_to_none(instance.get("user_scheme")),
                "vke_cluster_id": empty_to_none(instance.get("vke_cluster_id")),
                "date_created": instance.get("date_created"),
                "vpc_ids": [
                    vpc["id"] for vpc in instance.get("vpcs") or [] if vpc.get("id")
                ],
            },
        )
    return result


def _ip_or_none(value: str | None) -> str | None:
    # Vultr reports `0.0.0.0` for an address that is not assigned yet, for
    # example while an instance is still provisioning.
    if value in (None, "", "0.0.0.0"):
        return None
    return value


@timeit
def load_instances(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrInstanceSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrInstanceSchema(), common_job_parameters).run(
        neo4j_session,
    )
