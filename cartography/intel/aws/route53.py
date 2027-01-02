import logging
import re
from collections import namedtuple
from typing import Any

import boto3
import botocore
import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.graph.job import GraphJob
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.dns_utils import normalize_hostname
from cartography.models.aws.route53.dnsrecord import AWSDNSRecordIpSchema
from cartography.models.aws.route53.dnsrecord import AWSDNSRecordSchema
from cartography.models.aws.route53.nameserver import NameServerSchema
from cartography.models.aws.route53.subzone import AWSDNSZoneSubzoneMatchLink
from cartography.models.aws.route53.zone import AWSDNSZoneSchema
from cartography.util import aws_handle_regions
from cartography.util import timeit

logger = logging.getLogger(__name__)

# ELB DNS names live under AWS-owned domains, so a match here cannot collide with a
# customer zone. Classic and Application Load Balancers put the region before `elb`
# (`name.REGION.elb.amazonaws.com`), and Network Load Balancers put it after
# (`name.elb.REGION.amazonaws.com`). GovCloud ELBs use the commercial domain; only China
# has its own.
_AWS_REGION = r"[a-z]{2}(?:-[a-z]+)+-[0-9]+"
_ELB_DNS_NAME = re.compile(
    rf"[a-z0-9-]+\.(?:{_AWS_REGION}\.elb|elb\.{_AWS_REGION})\.amazonaws\.com(?:\.cn)?",
)

# Route53 returns every character outside a-z, 0-9, `-`, `_` and `.` as a `\ddd` octal escape,
# so a wildcard record comes back as `\052.example.com`.
# https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/DomainNameFormat.html
_ROUTE53_OCTAL_ESCAPE = re.compile(r"\\([0-7]{3})")

DnsData = namedtuple(
    "DnsData",
    [
        "zones",
        "a_records",
        "aaaa_records",
        "alias_records",
        "cname_records",
        "ns_records",
        "name_servers",
    ],
)


def _create_dns_record_id(zoneid: str, name: str, record_type: str) -> str:
    return "/".join([zoneid, name, record_type])


def account_scoped_name_server_id(account_id: str, hostname: str) -> str:
    # AWS reuses delegation-set name servers across accounts, but scoped cleanup deletes a
    # node when one of its accounts stops returning it, so each account holds its own node.
    return f"{account_id}/{hostname}"


def _normalize_dns_address(address: str) -> str:
    return address.rstrip(".")


def _normalize_dns_target(value: str) -> str:
    """
    Normalize a hostname-valued record target so it can be matched for equality against
    node properties such as AWSLoadBalancerV2.dnsname or AWSEC2Instance.publicdnsname.

    Strips the trailing root dot and lowercases: DNS names are case-insensitive, Route53
    lowercases the names it stores, and the load balancer nodes lowercase their dnsname at
    ingestion for the same reason.
    """
    if value.endswith("."):
        value = value[:-1]
    return value.lower()


def _normalize_record_target(value: str) -> str:
    """
    Normalize a CNAME or ALIAS target, additionally removing the `dualstack.` prefix from
    an ELB name: the ELB APIs return the same load balancer's DNSName without it, so
    leaving it in place means the record never matches. Route53 puts the prefix on alias
    targets, and an operator can write a CNAME to the same dualstack name.

    The prefix is only an ELB artifact, hence the full match against the AWS-owned ELB
    name layouts. An alias may also point at another record in the same hosted zone, and
    a CNAME can point at any hostname; there a leading `dualstack.` belongs to a different
    hostname and stripping it would rewrite the target.
    """
    normalized = _normalize_dns_target(value)
    if not normalized.startswith("dualstack."):
        return normalized

    without_dualstack = normalized.removeprefix("dualstack.")
    if _ELB_DNS_NAME.fullmatch(without_dualstack):
        return without_dualstack
    return normalized


def _decode_route53_escapes(value: str) -> str:
    r"""
    Decode the `\ddd` octal escapes Route53 uses for special characters, such as `\052` for `*`.

    Only escapes that stand for a printable ASCII character are decoded. An escaped `.` or `\`
    stays escaped because decoding it would change how the name splits into labels, and
    whitespace, control characters and non-ASCII bytes stay escaped because they cannot be part
    of a hostname that another provider reports.
    """

    def _decode(match: re.Match[str]) -> str:
        char = chr(int(match.group(1), 8))
        if (
            char.isascii()
            and char.isprintable()
            and not char.isspace()
            and char not in ".\\"
        ):
            return char
        return match.group(0)

    return _ROUTE53_OCTAL_ESCAPE.sub(_decode, value)


def _route53_hostname(value: str) -> str | None:
    return normalize_hostname(_decode_route53_escapes(value))


def _with_hostnames(record: dict[str, Any]) -> dict[str, Any]:
    record["name_normalized"] = _route53_hostname(record["name"])
    if record["type"] in {"CNAME", "ALIAS"}:
        record["target_hostname"] = _route53_hostname(record["value"])
    return record


@timeit
def get_zone_record_sets(
    client: botocore.client.BaseClient,
    zone_id: str,
) -> list[dict[str, Any]]:
    resource_record_sets: list[dict[str, Any]] = []
    paginator = client.get_paginator("list_resource_record_sets")
    pages = paginator.paginate(HostedZoneId=zone_id)
    for page in pages:
        resource_record_sets.extend(page["ResourceRecordSets"])
    return resource_record_sets


@aws_handle_regions
@timeit
def get_zones(
    client: botocore.client.BaseClient,
) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    paginator = client.get_paginator("list_hosted_zones")
    hosted_zones: list[dict[str, Any]] = []
    for page in paginator.paginate():
        hosted_zones.extend(page["HostedZones"])

    results: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for hosted_zone in hosted_zones:
        record_sets = get_zone_record_sets(client, hosted_zone["Id"])
        results.append((hosted_zone, record_sets))
    return results


def transform_record_set(
    record_set: dict[str, Any], zone_id: str, name: str
) -> dict[str, Any] | None:
    record = _transform_record_set(record_set, zone_id, name)
    return _with_hostnames(record) if record else None


def _transform_record_set(
    record_set: dict[str, Any], zone_id: str, name: str
) -> dict[str, Any] | None:
    # process CNAME, ALIAS, A, and AAAA records
    if record_set["Type"] == "CNAME":
        if "AliasTarget" in record_set:
            # this is a weighted CNAME record
            value = _normalize_record_target(record_set["AliasTarget"]["DNSName"])
            return {
                "name": name,
                "type": "CNAME",
                "zoneid": zone_id,
                "value": value,
                "id": _create_dns_record_id(zone_id, name, "WEIGHTED_CNAME"),
            }
        else:
            # This is a normal CNAME record
            value = _normalize_record_target(record_set["ResourceRecords"][0]["Value"])
            return {
                "name": name,
                "type": "CNAME",
                "zoneid": zone_id,
                "value": value,
                "id": _create_dns_record_id(zone_id, name, "CNAME"),
            }

    elif record_set["Type"] == "A":
        if "AliasTarget" in record_set:
            # this is an ALIAS record
            # ALIAS records are a special AWS-only type of A record
            return {
                "name": name,
                "type": "ALIAS",
                "zoneid": zone_id,
                "value": _normalize_record_target(record_set["AliasTarget"]["DNSName"]),
                "id": _create_dns_record_id(zone_id, name, "ALIAS"),
            }
        else:
            # this is a real A record
            # loop and add each value (IP address) to a comma separated string
            ip_addresses = [record["Value"] for record in record_set["ResourceRecords"]]
            value = ",".join(ip_addresses)

            return {
                "name": name,
                "type": "A",
                "zoneid": zone_id,
                # Include the IPs for relationships
                "ip_addresses": ip_addresses,
                "value": value,
                "id": _create_dns_record_id(zone_id, name, "A"),
            }
    elif record_set["Type"] == "AAAA":
        if "AliasTarget" in record_set:
            # AAAA alias records follow the same pattern as A aliases but map to IPv6 targets
            value = _normalize_record_target(record_set["AliasTarget"]["DNSName"])
            return {
                "name": name,
                "type": "ALIAS",
                "zoneid": zone_id,
                "value": value,
                "id": _create_dns_record_id(zone_id, name, "ALIAS_AAAA"),
            }
        else:
            ip_addresses = [record["Value"] for record in record_set["ResourceRecords"]]
            value = ",".join(ip_addresses)

            return {
                "name": name,
                "type": "AAAA",
                "zoneid": zone_id,
                "ip_addresses": ip_addresses,
                "value": value,
                "id": _create_dns_record_id(zone_id, name, "AAAA"),
            }
    # This should never happen since we only call this for A and CNAME records,
    # but we'll log it and return None.
    logger.warning(f"Unsupported record type: {record_set['Type']}")
    return None


def transform_ns_record_set(
    record_set: dict[str, Any], zone_id: str
) -> dict[str, Any] | None:
    if "ResourceRecords" in record_set:
        # Sometimes the value records have a trailing period, sometimes they dont.
        servers = [
            _normalize_dns_address(record["Value"])
            for record in record_set["ResourceRecords"]
        ]
        return _with_hostnames(
            {
                "zoneid": zone_id,
                "type": "NS",
                # looks like "name.some.fqdn.net.", so this removes the trailing comma.
                "name": _normalize_dns_address(record_set["Name"]),
                "servers": servers,
                "id": _create_dns_record_id(zone_id, record_set["Name"][:-1], "NS"),
            }
        )
    else:
        # This should never happen since we only call this for NS records
        # but we'll log it and return None.
        logger.warning(f"NS record set missing ResourceRecords: {record_set}")
        return None


def transform_zone(zone: dict[str, Any]) -> dict[str, Any]:
    comment = zone["Config"].get("Comment")

    # Remove trailing dot from name for schema compatibility
    zone_name = zone["Name"]
    if zone_name.endswith("."):
        zone_name = zone_name[:-1]

    return {
        "zoneid": zone["Id"],
        "name": zone_name,
        "privatezone": zone["Config"]["PrivateZone"],
        "comment": comment,
        "count": zone["ResourceRecordSetCount"],
    }


def transform_all_dns_data(
    zones: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    current_aws_id: str,
) -> DnsData:
    """
    Transform all DNS data into flat lists for loading.
    Returns: (zones, a_records, aaaa_records, alias_records, cname_records, ns_records)
    """
    transformed_zones = []
    all_a_records = []
    all_aaaa_records = []
    all_alias_records = []
    all_cname_records = []
    all_ns_records = []
    all_name_servers = []

    for zone, zone_record_sets in zones:
        parsed_zone = transform_zone(zone)
        transformed_zones.append(parsed_zone)

        zone_id = zone["Id"]
        zone_name = parsed_zone["name"]

        for rs in zone_record_sets:
            if rs["Type"] in {"A", "AAAA", "CNAME"}:
                transformed_rs = transform_record_set(
                    rs,
                    zone_id,
                    rs["Name"][:-1],
                )
                if transformed_rs is None:
                    continue

                if transformed_rs["type"] == "A":
                    all_a_records.append(transformed_rs)
                    # TODO consider creating IPs as a first-class node from here.
                    # Right now we just match on them from the A record.
                elif transformed_rs["type"] == "AAAA":
                    all_aaaa_records.append(transformed_rs)
                elif transformed_rs["type"] == "ALIAS":
                    all_alias_records.append(transformed_rs)
                elif transformed_rs["type"] == "CNAME":
                    all_cname_records.append(transformed_rs)

            elif rs["Type"] == "NS":
                transformed_rs = transform_ns_record_set(rs, zone_id)
                if transformed_rs is None:
                    continue

                # Add zone name to NS records for loading
                transformed_rs["zone_name"] = zone_name
                transformed_rs["server_ids"] = [
                    account_scoped_name_server_id(current_aws_id, server)
                    for server in transformed_rs["servers"]
                ]
                all_ns_records.append(transformed_rs)
                all_name_servers.extend(
                    [
                        {"id": server_id, "name": server, "zoneid": zone_id}
                        for server_id, server in zip(
                            transformed_rs["server_ids"], transformed_rs["servers"]
                        )
                    ]
                )

    return DnsData(
        zones=transformed_zones,
        a_records=all_a_records,
        aaaa_records=all_aaaa_records,
        alias_records=all_alias_records,
        cname_records=all_cname_records,
        ns_records=all_ns_records,
        name_servers=all_name_servers,
    )


@timeit
def load_dns_record_ips(
    neo4j_session: neo4j.Session,
    a_records: list[dict[str, Any]],
    aaaa_records: list[dict[str, Any]],
    update_tag: int,
) -> None:
    """Create the Ip nodes an A or AAAA record points at.

    The DNS_POINTS_TO relationship matches these nodes, so they have to exist before
    the records are loaded.
    """
    ip_addresses = sorted(
        {
            ip
            for record in [*a_records, *aaaa_records]
            for ip in record.get("ip_addresses", [])
        },
    )
    if not ip_addresses:
        return
    load(
        neo4j_session,
        AWSDNSRecordIpSchema(),
        [{"id": ip, "ip": ip} for ip in ip_addresses],
        lastupdated=update_tag,
    )


@timeit
def _load_dns_details_flat(
    neo4j_session: neo4j.Session,
    zones: list[dict[str, Any]],
    a_records: list[dict[str, Any]],
    aaaa_records: list[dict[str, Any]],
    alias_records: list[dict[str, Any]],
    cname_records: list[dict[str, Any]],
    ns_records: list[dict[str, Any]],
    name_servers: list[dict[str, Any]],
    current_aws_id: str,
    update_tag: int,
) -> None:
    load_zones(neo4j_session, zones, current_aws_id, update_tag)
    load_dns_record_ips(neo4j_session, a_records, aaaa_records, update_tag)
    load_a_records(neo4j_session, a_records, update_tag, current_aws_id)
    load_aaaa_records(neo4j_session, aaaa_records, update_tag, current_aws_id)
    load_alias_records(neo4j_session, alias_records, update_tag, current_aws_id)
    load_cname_records(neo4j_session, cname_records, update_tag, current_aws_id)
    load_name_servers(neo4j_session, name_servers, update_tag, current_aws_id)
    load_ns_records(neo4j_session, ns_records, update_tag, current_aws_id)


@timeit
def load_dns_details(
    neo4j_session: neo4j.Session,
    dns_details: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    current_aws_id: str,
    update_tag: int,
) -> None:
    """
    Backward-compatible wrapper
    """
    transformed_data = transform_all_dns_data(dns_details, current_aws_id)
    _load_dns_details_flat(
        neo4j_session,
        transformed_data.zones,
        transformed_data.a_records,
        transformed_data.aaaa_records,
        transformed_data.alias_records,
        transformed_data.cname_records,
        transformed_data.ns_records,
        transformed_data.name_servers,
        current_aws_id,
        update_tag,
    )


@timeit
def load_a_records(
    neo4j_session: neo4j.Session,
    records: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        AWSDNSRecordSchema(),
        records,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_aaaa_records(
    neo4j_session: neo4j.Session,
    records: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        AWSDNSRecordSchema(),
        records,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_alias_records(
    neo4j_session: neo4j.Session,
    records: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        AWSDNSRecordSchema(),
        records,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_cname_records(
    neo4j_session: neo4j.Session,
    records: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        AWSDNSRecordSchema(),
        records,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_zones(
    neo4j_session: neo4j.Session,
    zones: list[dict[str, Any]],
    current_aws_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AWSDNSZoneSchema(),
        zones,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_ns_records(
    neo4j_session: neo4j.Session,
    records: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        AWSDNSRecordSchema(),
        records,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def load_name_servers(
    neo4j_session: neo4j.Session,
    name_servers: list[dict[str, Any]],
    update_tag: int,
    current_aws_id: str,
) -> None:
    load(
        neo4j_session,
        NameServerSchema(),
        name_servers,
        lastupdated=update_tag,
        AWS_ID=current_aws_id,
    )


@timeit
def link_sub_zones(
    neo4j_session: neo4j.Session, update_tag: int, current_aws_id: str
) -> None:
    """
    Create SUBZONE relationships between DNS zones using matchlinks.

    A DNS zone B is a sub zone of A if:
    1. DNS zone A has an NS record that points to a nameserver
    2. DNS zone B uses a nameserver with the same hostname
    3. The NS record's name matches the name of DNS zone B

    Zone B can belong to another AWS account, which holds its own AWSNameServer node for
    the hostname, so the query matches name servers by hostname rather than by node.

    We use matchlinks instead of a regular relationship because the hierarchy
    isn't known ahead of time.
    """
    query = """
    MATCH (:AWSAccount{id: $AWS_ID})-[:RESOURCE]->(z:AWSDNSZone)
        <-[:MEMBER_OF_DNS_ZONE]-(record:DNSRecord{type:"NS"})
        -[:DNS_POINTS_TO]->(ns:AWSNameServer)
    MATCH (ns2:AWSNameServer{name: ns.name})<-[:NAMESERVER]-(z2:AWSDNSZone)
        WHERE record.name = z2.name AND
        z2.name ENDS WITH '.' + z.name AND
        NOT z = z2
    RETURN DISTINCT z.id as zone_id, z2.id as subzone_id
    """
    zone_to_subzone = neo4j_session.execute_read(
        read_list_of_dicts_tx, query, AWS_ID=current_aws_id
    )
    load_matchlinks(
        neo4j_session,
        AWSDNSZoneSubzoneMatchLink(),
        zone_to_subzone,
        lastupdated=update_tag,
        _sub_resource_label="AWSAccount",
        _sub_resource_id=current_aws_id,
    )


@timeit
def cleanup_route53(
    neo4j_session: neo4j.Session,
    current_aws_id: str,
    update_tag: int,
) -> None:
    common_job_parameters = {
        "UPDATE_TAG": update_tag,
        "AWS_ID": current_aws_id,
    }
    GraphJob.from_node_schema(
        AWSDNSRecordSchema(),
        common_job_parameters,
    ).run(neo4j_session)

    GraphJob.from_node_schema(
        NameServerSchema(),
        common_job_parameters,
    ).run(neo4j_session)

    GraphJob.from_node_schema(
        AWSDNSZoneSchema(),
        common_job_parameters,
    ).run(neo4j_session)

    GraphJob.from_matchlink(
        AWSDNSZoneSubzoneMatchLink(),
        "AWSAccount",
        current_aws_id,
        update_tag,
    ).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    logger.info("Syncing Route53 for account '%s'.", current_aws_account_id)
    client = create_boto3_client(boto3_session, "route53")
    zones = get_zones(client)

    transformed_data = transform_all_dns_data(zones, current_aws_account_id)

    _load_dns_details_flat(
        neo4j_session,
        transformed_data.zones,
        transformed_data.a_records,
        transformed_data.aaaa_records,
        transformed_data.alias_records,
        transformed_data.cname_records,
        transformed_data.ns_records,
        transformed_data.name_servers,
        current_aws_account_id,
        update_tag,
    )
    link_sub_zones(neo4j_session, update_tag, current_aws_account_id)
    cleanup_route53(neo4j_session, current_aws_account_id, update_tag)
