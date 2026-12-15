import ipaddress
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
from cartography.models.vultr.firewall_group import VultrFirewallGroupSchema
from cartography.models.vultr.firewall_rule import VultrFirewallRuleSchema
from cartography.models.vultr.ip_range import VultrIpRangeSchema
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
    """Sync firewall groups, their rules, and the IP ranges the rules accept."""
    group_ids: list[str] = []

    def _groups() -> Iterator[dict[str, Any]]:
        for page in get_firewall_groups(session):
            groups = transform_firewall_groups(page)
            group_ids.extend(group["id"] for group in groups)
            yield from groups

    load_firewall_groups(neo4j_session, _groups(), account_id, update_tag)

    # A firewall group holds at most `max_rule_count` rules (50 by default), so
    # one group's rules fit in memory.
    for group_id in group_ids:
        rules = [
            rule for page in get_firewall_rules(session, group_id) for rule in page
        ]
        rule_rows, ip_ranges = transform_firewall_rules(group_id, rules, account_id)
        load_ip_ranges(neo4j_session, ip_ranges, account_id, update_tag)
        load_firewall_rules(neo4j_session, rule_rows, account_id, update_tag)

    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_firewall_groups(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/firewalls", "firewall_groups")


@timeit
def get_firewall_rules(
    session: requests.Session,
    group_id: str,
) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, f"/firewalls/{group_id}/rules", "firewall_rules")


def transform_firewall_groups(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": group["id"],
            "description": empty_to_none(group.get("description")),
            "date_created": group.get("date_created"),
            "date_modified": group.get("date_modified"),
            "instance_count": group.get("instance_count"),
            "rule_count": group.get("rule_count"),
            "max_rule_count": group.get("max_rule_count"),
        }
        for group in page
    ]


def transform_firewall_rules(
    group_id: str,
    rules: list[dict[str, Any]],
    account_id: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Shape one firewall group's rules and collect the CIDRs they accept.

    A rule names its source either as a subnet or, through `source`, as a named
    set such as `cloudflare` or a load balancer ID. Only subnet sources become
    VultrIpRange nodes.
    """
    rule_rows: list[dict[str, Any]] = []
    ip_ranges: dict[str, dict[str, Any]] = {}
    for rule in rules:
        protocol = rule["protocol"]
        port = empty_to_none(rule.get("port"))
        fromport, toport = _parse_port_range(protocol, port)
        source = empty_to_none(rule.get("source"))
        subnet = empty_to_none(rule.get("subnet"))
        subnet_size = rule.get("subnet_size")

        # The API echoes a subnet rule's CIDR in `source` (for example
        # `0.0.0.0/0`); only a non-CIDR `source` names a set such as
        # `cloudflare` or a load balancer.
        cidr = None
        if source is not None and _is_cidr(source):
            cidr = source
            source = None
        elif source is None and subnet is not None and subnet_size is not None:
            cidr = f"{subnet}/{subnet_size}"

        ip_range_id = None
        if cidr is not None:
            ip_range_id = f"{account_id}/{cidr}"
            ip_ranges[ip_range_id] = {"id": ip_range_id, "range": cidr}

        rule_rows.append(
            {
                "id": f"{group_id}/{rule['id']}",
                "rule_id": rule["id"],
                "firewall_group_id": group_id,
                "direction": "inbound",
                "action": rule.get("action"),
                "ip_type": rule.get("ip_type"),
                "protocol": protocol,
                "port": port,
                "fromport": fromport,
                "toport": toport,
                "subnet": subnet,
                "subnet_size": subnet_size,
                "source": source,
                "notes": empty_to_none(rule.get("notes")),
                "source_ip_range_id": ip_range_id,
            },
        )
    return rule_rows, list(ip_ranges.values())


def _is_cidr(value: str) -> bool:
    try:
        ipaddress.ip_network(value, strict=False)
    except ValueError:
        return False
    return "/" in value


def _parse_port_range(
    protocol: str,
    port: str | None,
) -> tuple[int | None, int | None]:
    """Turn a Vultr port string (`22` or `8000:9000`) into inclusive bounds."""
    if protocol not in {"tcp", "udp"} or port is None:
        return None, None
    if ":" in port:
        fromport, toport = port.split(":", maxsplit=1)
        return int(fromport), int(toport)
    return int(port), int(port)


@timeit
def load_firewall_groups(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrFirewallGroupSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def load_ip_ranges(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrIpRangeSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def load_firewall_rules(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrFirewallRuleSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    for schema in (
        VultrFirewallRuleSchema(),
        VultrIpRangeSchema(),
        VultrFirewallGroupSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
