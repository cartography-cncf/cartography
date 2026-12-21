import json
import logging
import re
from typing import Dict
from typing import Iterator
from typing import List
from typing import Tuple

import boto3
import botocore
import neo4j
from botocore.exceptions import ClientError
from botocore.exceptions import ConnectTimeoutError
from botocore.exceptions import EndpointConnectionError
from botocore.exceptions import ReadTimeoutError
from botocore.exceptions import SSLError
from botocore.parsers import ResponseParserError

from cartography.analysis.aws.analysis import AWS_LB_IP_TARGET_EXPOSURE
from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import run_write_query
from cartography.graph.job import GraphJob
from cartography.helpers import batch
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.aws.util.botocore_config import get_botocore_config
from cartography.models.aws.ec2.loadbalancerv2 import ELBV2ListenerSchema
from cartography.models.aws.ec2.loadbalancerv2 import ELBV2TargetGroupSchema
from cartography.models.aws.ec2.loadbalancerv2 import LoadBalancerV2Schema
from cartography.models.aws.ec2.loadbalancerv2 import LoadBalancerV2ToAWSLambdaMatchLink
from cartography.models.aws.ec2.loadbalancerv2 import (
    LoadBalancerV2ToEC2InstanceMatchLink,
)
from cartography.models.aws.ec2.loadbalancerv2 import (
    LoadBalancerV2ToLoadBalancerV2MatchLink,
)
from cartography.util import aws_handle_regions
from cartography.util import is_aws_region_skippable_client_error
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)


class ELBV2TransientRegionFailure(Exception):
    pass


class ELBV2CredentialFailure(Exception):
    """The credentials could not sign the request, in every region."""


# aws_handle_regions treats these codes as a regional denial, but they mean the
# credentials are invalid or expired. That affects the whole account, so the sync
# must fail rather than skip the region.
CREDENTIAL_FAILURE_ERROR_CODES = frozenset(
    {
        "AuthFailure",
        "ExpiredToken",
        "ExpiredTokenException",
        "InvalidClientTokenId",
        "RequestExpired",
        "SignatureDoesNotMatch",
        "UnrecognizedClientException",
    },
)


TRANSIENT_REGION_EXCEPTIONS = (
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
    # aws_handle_regions retries a parser error and then re-raises it, which
    # would abort the account sync instead of skipping the region.
    ResponseParserError,
    # aws_handle_regions turns a TLS failure into [], which reads as an empty region.
    SSLError,
)


class _FetchFailed:
    """Sentinel for a regional listing that AWS denied, as distinct from []."""

    def __repr__(self) -> str:
        return "FETCH_FAILED"

    def __iter__(self) -> Iterator[Dict]:
        # aws_handle_regions types its functions as returning an Iterable. Fail
        # loudly if a caller iterates the sentinel as if it were an empty result.
        raise TypeError("FETCH_FAILED is not a result. Check for it first.")


# Returned by get_load_balancer_v2_region_target_groups when the region denies
# DescribeTargetGroups. aws_handle_regions turns the same error into [], which
# the sync cannot tell apart from a region with no target groups.
FETCH_FAILED = _FetchFailed()

RETRYABLE_ELBV2_ERROR_CODES = {
    "InternalError",
    "InternalFailure",
    "RequestTimeout",
    "RequestTimeoutException",
    "ServiceUnavailable",
    "Throttling",
    "ThrottlingException",
    "TooManyRequestsException",
}

RETRYABLE_ELBV2_HTTP_STATUS_CODES = {500, 502, 503, 504}


def _is_retryable_elbv2_client_error(error: ClientError) -> bool:
    error_code = error.response.get("Error", {}).get("Code")
    status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return (
        error_code in RETRYABLE_ELBV2_ERROR_CODES
        or status_code in RETRYABLE_ELBV2_HTTP_STATUS_CODES
    )


# DEPRECATED: This compatibility migration will be removed in v1.0.0.
def _migrate_legacy_loadbalancerv2_labels(
    neo4j_session: neo4j.Session,
    current_aws_account_id: str,
) -> None:
    """Add AWS and semantic labels to legacy ELBv2 nodes in this account."""
    run_write_query(
        neo4j_session,
        """
        MATCH (:AWSAccount{id: $AWS_ID})-[:RESOURCE]->(n:LoadBalancerV2)
        WHERE NOT n:AWSLoadBalancerV2 OR NOT n:LoadBalancer
        SET n:AWSLoadBalancerV2:LoadBalancer
        """,
        AWS_ID=current_aws_account_id,
    )


@timeit
@aws_handle_regions
def get_load_balancer_v2_listeners(
    client: botocore.client.BaseClient,
    load_balancer_arn: str,
) -> List[Dict]:
    paginator = client.get_paginator("describe_listeners")
    listeners: List[Dict] = []
    try:
        for page in paginator.paginate(LoadBalancerArn=load_balancer_arn):
            listeners.extend(page["Listeners"])
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            f"Encountered a transient regional ELBV2 endpoint failure while calling DescribeListeners on load balancer {load_balancer_arn}"
        ) from error

    return listeners


@timeit
@aws_handle_regions
def get_load_balancer_v2_listener_rules(
    client: botocore.client.BaseClient,
    listener_arn: str,
) -> List[Dict]:
    """Fetch an ELBv2 listener's routing rules (describe_rules).

    Rules carry the path-pattern / host-header conditions and the forward target
    group that decide which backend serves a given host+path. Without them the
    graph can only link a load balancer to every target group it owns.
    """
    paginator = client.get_paginator("describe_rules")
    rules: List[Dict] = []
    try:
        for page in paginator.paginate(ListenerArn=listener_arn):
            rules.extend(page["Rules"])
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            f"Encountered a transient regional ELBV2 endpoint failure while calling DescribeRules on listener {listener_arn}"
        ) from error

    return rules


def _wildcard_to_regex_body(pattern: str) -> str:
    """Translate an ALB wildcard pattern to a regex body (no anchors).

    '*' matches any sequence of characters (including '/'), '?' exactly one.
    Mirrors the CloudFront behavior path-pattern translation.
    """
    return re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")


def _condition_values_to_regex(values: List[str], lowercase: bool = False) -> str:
    """Combine condition values into one anchored alternation regex.

    Returns '' when there are no values, meaning the condition matches anything.
    """
    if not values:
        return ""
    bodies = [_wildcard_to_regex_body(v.lower() if lowercase else v) for v in values]
    return "^(?:" + "|".join(bodies) + ")$"


def _regex_values_to_regex(
    glob_values: List[str],
    regex_values: List[str],
    case_insensitive: bool = False,
) -> str:
    """Combine glob `Values` and verbatim `RegexValues` into one anchored regex.

    Returns '' only when the rule carries no condition of this type at all, which
    the consumer reads as "matches anything". Glob values are glob-translated;
    regex values are already Java regexes and are wrapped as-is.

    Case folding uses an inline `(?i:...)` group rather than calling `.lower()`
    on the pattern: lowercasing regex source also rewrites character classes such
    as `\\S` into `\\s`, silently inverting their meaning.
    """
    bodies = [_wildcard_to_regex_body(v) for v in glob_values]
    bodies.extend(regex_values)
    if not bodies:
        return ""
    combined = "^(?:" + "|".join(bodies) + ")$"
    return f"(?i:{combined})" if case_insensitive else combined


def _rule_condition_values(rule: Dict, field: str, config_key: str) -> List[str]:
    """Collect the Values of every condition of the given field on a rule."""
    values: List[str] = []
    for cond in rule.get("Conditions") or []:
        if cond.get("Field") != field:
            continue
        config = cond.get(config_key) or {}
        values.extend(config.get("Values") or [])
        # Legacy rule shape stores Values directly on the condition.
        values.extend(cond.get("Values") or [])
    return values


def _rule_condition_regex_values(rule: Dict, field: str, config_key: str) -> List[str]:
    """Collect RegexValues of every condition of the given field on a rule.

    ALB listeners evaluate `RegexValues` with Java regex syntax rather than the
    glob `Values` syntax, so they are kept separate and used verbatim.
    """
    values: List[str] = []
    for cond in rule.get("Conditions") or []:
        if cond.get("Field") != field:
            continue
        config = cond.get(config_key) or {}
        values.extend(config.get("RegexValues") or [])
    return values


def _rule_forward_targets(rule: Dict) -> list[dict]:
    for action in rule.get("Actions", []):
        if action.get("Type") == "forward":
            targets = action.get("ForwardConfig", {}).get("TargetGroups", [])
            if targets:
                return targets
            if action.get("TargetGroupArn"):
                return [{"TargetGroupArn": action["TargetGroupArn"], "Weight": 1}]
    return []


def _rule_forward_target_group_arn(rule: Dict) -> str:
    """A host/path-only lookup is definitive only for a single eligible target."""
    if any(
        c.get("Field") not in {"host-header", "path-pattern"}
        for c in rule.get("Conditions", [])
    ):
        return ""
    eligible = [
        t["TargetGroupArn"]
        for t in _rule_forward_targets(rule)
        if t.get("Weight", 1) > 0
    ]
    return eligible[0] if len(eligible) == 1 else ""


def _listener_rule_sort_key(rule: Dict) -> Tuple[int, int]:
    """Priority order: numeric priorities ascending, default rule last."""
    if rule.get("IsDefault"):
        return (1, 0)
    try:
        return (0, int(rule.get("Priority", "0")))
    except (TypeError, ValueError):
        return (0, 0)


def _transform_listener_rules(listener: Dict) -> Dict:
    """Build index-aligned rule-routing lists for a listener (priority order)."""
    rules = sorted(listener.get("Rules") or [], key=_listener_rule_sort_key)
    path_patterns: List[str] = []
    path_regexes: List[str] = []
    host_regexes: List[str] = []
    target_group_arns: List[str] = []
    priorities: List[str] = []
    is_default: List[bool] = []
    for rule in rules:
        path_values = _rule_condition_values(rule, "path-pattern", "PathPatternConfig")
        host_values = _rule_condition_values(rule, "host-header", "HostHeaderConfig")
        path_regex_values = _rule_condition_regex_values(
            rule, "path-pattern", "PathPatternConfig"
        )
        host_regex_values = _rule_condition_regex_values(
            rule, "host-header", "HostHeaderConfig"
        )
        path_patterns.append("|".join(path_values + path_regex_values))
        # `RegexValues` are already Java regexes, so they are combined verbatim
        # rather than glob-translated. A condition that supplies only regexes
        # must not collapse to '' ("match any"), which would route a request to
        # the wrong target group.
        path_regexes.append(_regex_values_to_regex(path_values, path_regex_values))
        host_regexes.append(
            _regex_values_to_regex(
                host_values, host_regex_values, case_insensitive=True
            )
        )
        target_group_arns.append(_rule_forward_target_group_arn(rule))
        priorities.append(
            "default" if rule.get("IsDefault") else str(rule.get("Priority", ""))
        )
        is_default.append(bool(rule.get("IsDefault")))
    return {
        "rule_path_patterns": path_patterns or None,
        "rule_path_regexes": path_regexes or None,
        "rule_host_regexes": host_regexes or None,
        "rule_target_group_arns": target_group_arns or None,
        "rule_conditions": [json.dumps(rule.get("Conditions", [])) for rule in rules]
        or None,
        "rule_forward_targets": [
            json.dumps(_rule_forward_targets(rule)) for rule in rules
        ]
        or None,
        "rule_priorities": priorities or None,
        "rule_is_default": is_default or None,
    }


@timeit
def get_load_balancer_v2_target_groups(
    client: botocore.client.BaseClient,
    load_balancer_arn: str,
) -> List[Dict]:
    """Return the target groups of one load balancer, each with its Targets.

    The sync lists target groups once per region instead, with
    get_load_balancer_v2_region_target_groups. This function stays for callers
    that use the per-load-balancer listing.
    """
    paginator = client.get_paginator("describe_target_groups")
    target_groups: List[Dict] = []
    try:
        for page in paginator.paginate(LoadBalancerArn=load_balancer_arn):
            target_groups.extend(page["TargetGroups"])
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            f"Encountered a transient regional ELBV2 endpoint failure while calling DescribeTargetGroups on load balancer {load_balancer_arn}"
        ) from error

    return [
        _add_target_group_targets(client, target_group)
        for target_group in target_groups
    ]


def _describe_region_target_groups(
    client: botocore.client.BaseClient,
) -> List[Dict]:
    """List every target group in the client's region.

    DescribeTargetGroups with a LoadBalancerArn filter returns only the target
    groups that the load balancer uses, so a per-load-balancer listing never sees
    a target group that no load balancer references. One unfiltered call per
    region returns all of them, each with its LoadBalancerArns.
    """
    paginator = client.get_paginator("describe_target_groups")
    target_groups: List[Dict] = []
    try:
        for page in paginator.paginate():
            target_groups.extend(page["TargetGroups"])
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            "Encountered a transient regional ELBV2 endpoint failure while calling DescribeTargetGroups"
        ) from error
    return target_groups


def _add_target_group_targets(
    client: botocore.client.BaseClient,
    target_group: Dict,
) -> Dict:
    target_group = {**target_group, "Targets": []}
    try:
        target_health = client.describe_target_health(
            TargetGroupArn=target_group["TargetGroupArn"],
        )
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            f"Encountered a transient regional ELBV2 endpoint failure while calling DescribeTargetHealth on target group {target_group['TargetGroupArn']}"
        ) from error
    for target_health_description in target_health["TargetHealthDescriptions"]:
        target_group["Targets"].append(target_health_description["Target"]["Id"])
    return target_group


@timeit
@aws_handle_regions
def get_load_balancer_v2_region_target_groups(
    boto3_session: boto3.Session,
    region: str,
) -> List[Dict] | _FetchFailed:
    """Return every target group in the region, with no targets attached.

    A transient endpoint failure raises ELBV2TransientRegionFailure, which
    aws_handle_regions does not catch. A region that is disabled or that denies
    DescribeTargetGroups returns FETCH_FAILED, not [], so the sync keeps the
    last-known-good target groups instead of cleaning them up. Invalid or expired
    credentials raise ELBV2CredentialFailure, which fails the sync.
    """
    client = create_boto3_client(
        boto3_session,
        "elbv2",
        region_name=region,
        config=get_botocore_config(),
    )
    try:
        return _describe_region_target_groups(client)
    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code")
        if error_code in CREDENTIAL_FAILURE_ERROR_CODES:
            # Raised as a non-ClientError so that aws_handle_regions does not
            # turn it into [].
            raise ELBV2CredentialFailure(
                f"Cannot sign ELBV2 requests in region {region}: {error_code}",
            ) from error
        if not is_aws_region_skippable_client_error(error):
            raise
        logger.warning(
            "Cannot list ELBV2 target groups in region %s. Keeping the last-known-good target groups: %s",
            region,
            error,
        )
        return FETCH_FAILED


@timeit
@aws_handle_regions
def get_loadbalancer_v2_data(
    boto3_session: boto3.Session,
    region: str,
    region_target_groups: List[Dict] | None = None,
) -> List[Dict]:
    """Return the region's load balancers with their listeners and target groups.

    region_target_groups is the region's DescribeTargetGroups result. When the
    caller already holds it, pass it in so the region is not listed again.
    """
    client = create_boto3_client(
        boto3_session,
        "elbv2",
        region_name=region,
        config=get_botocore_config(),
    )
    paginator = client.get_paginator("describe_load_balancers")
    elbv2s: List[Dict] = []
    try:
        for page in paginator.paginate():
            elbv2s.extend(page["LoadBalancers"])
    except TRANSIENT_REGION_EXCEPTIONS as error:
        raise ELBV2TransientRegionFailure(
            "Encountered a transient regional ELBV2 endpoint failure while calling DescribeLoadBalancers"
        ) from error
    if not elbv2s:
        return elbv2s

    # Make extra calls to get listeners
    for elbv2 in elbv2s:
        elbv2["Listeners"] = get_load_balancer_v2_listeners(
            client,
            elbv2["LoadBalancerArn"],
        )
        # Routing rules decide which target group serves a host+path.
        for listener in elbv2["Listeners"]:
            if elbv2.get("Type") != "application":
                continue
            listener["Rules"] = get_load_balancer_v2_listener_rules(
                client,
                listener["ListenerArn"],
            )
        elbv2["TargetGroups"] = []

    if region_target_groups is None:
        region_target_groups = _describe_region_target_groups(client)

    # Attach each target group to every load balancer that it lists.
    elbv2s_by_arn = {elbv2["LoadBalancerArn"]: elbv2 for elbv2 in elbv2s}
    for target_group in region_target_groups:
        attached = [
            elbv2s_by_arn[lb_arn]
            for lb_arn in target_group.get("LoadBalancerArns") or []
            if lb_arn in elbv2s_by_arn
        ]
        if not attached:
            continue
        target_group = _add_target_group_targets(client, target_group)
        for elbv2 in attached:
            elbv2["TargetGroups"].append(target_group)
    return elbv2s


def get_unattached_load_balancer_v2_target_groups(
    region_target_groups: List[Dict],
) -> List[Dict]:
    """Return the target groups that no load balancer uses.

    These target groups expose nothing, so they carry no targets, but they are
    real resources: one listener change puts their registered targets behind a
    load balancer.
    """
    return [
        target_group
        for target_group in region_target_groups
        if not target_group.get("LoadBalancerArns")
    ]


def _transform_listener(listener: Dict, load_balancer_id: str) -> Dict:
    """Build the listener dict consumed by ELBV2ListenerSchema."""
    mutual_auth = listener.get("MutualAuthentication") or {}
    transformed = {
        "ListenerArn": listener["ListenerArn"],
        "Port": listener.get("Port"),
        "Protocol": listener.get("Protocol"),
        "SslPolicy": listener.get("SslPolicy"),
        "TargetGroupArn": listener.get("TargetGroupArn"),
        "LoadBalancerId": load_balancer_id,
        "MutualAuthenticationMode": mutual_auth.get("Mode"),
        "TrustStoreArn": mutual_auth.get("TrustStoreArn"),
        "IgnoreClientCertificateExpiry": mutual_auth.get(
            "IgnoreClientCertificateExpiry"
        ),
        "TrustStoreAssociationStatus": mutual_auth.get("TrustStoreAssociationStatus"),
        "AdvertiseTrustStoreCaNames": mutual_auth.get("AdvertiseTrustStoreCaNames"),
    }
    transformed.update(_transform_listener_rules(listener))
    return transformed


def _transform_target_group_node(target_group: Dict) -> Dict:
    return {
        "TargetGroupArn": target_group["TargetGroupArn"],
        "TargetGroupName": target_group.get("TargetGroupName"),
        "TargetType": target_group.get("TargetType"),
        "Protocol": target_group.get("Protocol"),
        "Port": target_group.get("Port"),
        "VpcId": target_group.get("VpcId"),
        "LoadBalancerId": [],
    }


def _transform_load_balancer_v2_data(
    data: List[Dict],
    unattached_target_groups: List[Dict] | None = None,
) -> Tuple[List[Dict], List[Dict], List[Dict], List[Dict]]:
    """
    Transform load balancer v2 data, extracting relationships into separate lists.

    unattached_target_groups are target groups that no load balancer uses. They
    become target group nodes with no load balancer and no targets.

    Returns a tuple of:
    - Load balancer data list (includes SecurityGroupIds and SubnetIds for one_to_many)
    - Listener data list
    - Target group node data list (one per distinct TargetGroupArn)
    - Target relationship data list (with target type info)
    """
    lb_data = []
    listener_data = []
    target_data = []
    tg_by_arn: dict[str, dict] = {}

    for lb in data:
        dns_name = lb.get("DNSName")
        if not dns_name:
            logger.warning("Skipping load balancer entry with missing DNSName: %r", lb)
            continue

        # Extract subnet IDs for one_to_many relationship
        subnet_ids = [
            az["SubnetId"]
            for az in lb.get("AvailabilityZones", [])
            if az.get("SubnetId")
        ]

        # Transform load balancer data with SecurityGroupIds and SubnetIds for one_to_many
        lb_data.append(
            {
                "DNSName": dns_name,
                # `DNSName` stays raw: it is this node's id and the LoadBalancerId that
                # listeners and target groups join against. The `dnsname` property reads
                # the lowercased copy so equality matchers survive AWS preserving the
                # load balancer name's case.
                "DNSNameLower": dns_name.lower(),
                "LoadBalancerName": lb["LoadBalancerName"],
                "CanonicalHostedZoneId": lb.get("CanonicalHostedZoneNameID")
                or lb.get("CanonicalHostedZoneId"),
                "Type": lb.get("Type"),
                "Scheme": lb.get("Scheme"),
                "IpAddressType": lb.get("IpAddressType"),
                "LoadBalancerArn": lb.get("LoadBalancerArn"),
                "CreatedTime": str(lb["CreatedTime"]),
                # Security groups as list for one_to_many relationship
                "SecurityGroupIds": lb.get("SecurityGroups", []),
                # Subnets as list for one_to_many relationship
                "SubnetIds": subnet_ids,
            }
        )

        # Extract listener data
        for listener in lb.get("Listeners", []):
            listener_data.append(_transform_listener(listener, dns_name))

        # Extract target group nodes and target relationships
        for target_group in lb.get("TargetGroups", []):
            tg_arn = target_group["TargetGroupArn"]
            if tg_arn not in tg_by_arn:
                tg_by_arn[tg_arn] = _transform_target_group_node(target_group)
            tg_by_arn[tg_arn]["LoadBalancerId"].append(dns_name)

            target_type = target_group.get("TargetType")
            for target_id in target_group.get("Targets", []):
                target_data.append(
                    {
                        "LoadBalancerId": dns_name,
                        "TargetId": target_id,
                        "TargetType": target_type,
                        "VpcId": target_group.get("VpcId"),
                        "TargetGroupArn": tg_arn,
                        "Port": target_group.get("Port"),
                        "Protocol": target_group.get("Protocol"),
                    }
                )

    for target_group in unattached_target_groups or []:
        tg_by_arn.setdefault(
            target_group["TargetGroupArn"],
            _transform_target_group_node(target_group),
        )

    return lb_data, listener_data, list(tg_by_arn.values()), target_data


@timeit
def load_load_balancer_v2s(
    neo4j_session: neo4j.Session,
    data: List[Dict],
    region: str,
    current_aws_account_id: str,
    update_tag: int,
    unattached_target_groups: List[Dict] | None = None,
) -> None:
    # Transform data
    lb_data, listener_data, tg_node_data, target_data = (
        _transform_load_balancer_v2_data(data, unattached_target_groups)
    )

    # Load main load balancer nodes (includes security group and subnet relationships via schema)
    load(
        neo4j_session,
        LoadBalancerV2Schema(),
        lb_data,
        lastupdated=update_tag,
        Region=region,
        AWS_ID=current_aws_account_id,
    )

    # Load target group nodes
    if tg_node_data:
        load(
            neo4j_session,
            ELBV2TargetGroupSchema(),
            tg_node_data,
            lastupdated=update_tag,
            Region=region,
            AWS_ID=current_aws_account_id,
        )

    # Load listener nodes
    if listener_data:
        load(
            neo4j_session,
            ELBV2ListenerSchema(),
            listener_data,
            lastupdated=update_tag,
            AWS_ID=current_aws_account_id,
        )

    # Load non-IP target relationships (instance, lambda, alb)
    # IP targets are resolved after network-interface and ECS ingestion.
    if target_data:
        _load_load_balancer_v2_non_ip_targets(
            neo4j_session,
            target_data,
            current_aws_account_id,
            update_tag,
        )


def _load_load_balancer_v2_non_ip_targets(
    neo4j_session: neo4j.Session,
    target_data: List[Dict],
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    """Load EXPOSE relationships to non-IP target types (instance, lambda, alb) using MatchLinks."""
    instance_targets = [t for t in target_data if t["TargetType"] == "instance"]
    lambda_targets = [t for t in target_data if t["TargetType"] == "lambda"]
    alb_targets = [t for t in target_data if t["TargetType"] == "alb"]

    if instance_targets:
        load_matchlinks(
            neo4j_session,
            LoadBalancerV2ToEC2InstanceMatchLink(),
            instance_targets,
            lastupdated=update_tag,
            _sub_resource_label="AWSAccount",
            _sub_resource_id=current_aws_account_id,
        )

    if lambda_targets:
        load_matchlinks(
            neo4j_session,
            LoadBalancerV2ToAWSLambdaMatchLink(),
            lambda_targets,
            lastupdated=update_tag,
            _sub_resource_label="AWSAccount",
            _sub_resource_id=current_aws_account_id,
        )

    if alb_targets:
        load_matchlinks(
            neo4j_session,
            LoadBalancerV2ToLoadBalancerV2MatchLink(),
            alb_targets,
            lastupdated=update_tag,
            _sub_resource_label="AWSAccount",
            _sub_resource_id=current_aws_account_id,
        )


def _load_load_balancer_v2_ip_targets(
    neo4j_session: neo4j.Session,
    target_data: List[Dict],
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    """Resolve IP targets with typed analysis, deferring cleanup until inventory completes."""
    ip_targets = [t for t in target_data if t["TargetType"] == "ip"]
    for targets in batch(ip_targets):
        targets_by_lb: dict[str, list[dict]] = {}
        for target in targets:
            targets_by_lb.setdefault(target["LoadBalancerId"], []).append(target)
        run_typed_analysis_job(
            AWS_LB_IP_TARGET_EXPOSURE,
            neo4j_session,
            {
                "IP_TARGETS_BY_LB": targets_by_lb,
                "AWS_ID": current_aws_account_id,
                "UPDATE_TAG": update_tag,
                "CLEANUP_SAFE": False,
            },
        )


@timeit
def load_load_balancer_v2_listeners(
    neo4j_session: neo4j.Session,
    load_balancer_id: str,
    listener_data: List[Dict],
    update_tag: int,
    aws_account_id: str,
) -> None:
    """Load AWSELBV2Listener nodes and their relationships to LoadBalancerV2."""
    transformed_data = [
        _transform_listener(listener, load_balancer_id) for listener in listener_data
    ]
    load(
        neo4j_session,
        ELBV2ListenerSchema(),
        transformed_data,
        lastupdated=update_tag,
        AWS_ID=aws_account_id,
    )


@timeit
def load_load_balancer_v2_target_groups(
    neo4j_session: neo4j.Session,
    load_balancer_id: str,
    target_groups: List[Dict],
    current_aws_account_id: str,
    update_tag: int,
    region: str | None = None,
) -> None:
    """Load AWSELBV2TargetGroup nodes and EXPOSE relationships from LoadBalancerV2 to target resources."""
    # Load target group nodes
    tg_node_data = []
    for tg in target_groups:
        tg_node_data.append(
            {
                "TargetGroupArn": tg["TargetGroupArn"],
                "TargetGroupName": tg.get("TargetGroupName"),
                "TargetType": tg.get("TargetType"),
                "Protocol": tg.get("Protocol"),
                "Port": tg.get("Port"),
                "VpcId": tg.get("VpcId"),
                "LoadBalancerId": [load_balancer_id],
            }
        )
    if tg_node_data:
        load(
            neo4j_session,
            ELBV2TargetGroupSchema(),
            tg_node_data,
            lastupdated=update_tag,
            Region=region,
            AWS_ID=current_aws_account_id,
        )

    # Transform target groups to target data for EXPOSE relationships
    target_data = []
    for target_group in target_groups:
        target_type = target_group.get("TargetType")
        for target_id in target_group.get("Targets", []):
            target_data.append(
                {
                    "LoadBalancerId": load_balancer_id,
                    "TargetId": target_id,
                    "TargetType": target_type,
                    "VpcId": target_group.get("VpcId"),
                    "TargetGroupArn": target_group.get("TargetGroupArn"),
                    "Port": target_group.get("Port"),
                    "Protocol": target_group.get("Protocol"),
                }
            )
    if target_data:
        _load_load_balancer_v2_non_ip_targets(
            neo4j_session,
            target_data,
            current_aws_account_id,
            update_tag,
        )
        _load_load_balancer_v2_ip_targets(
            neo4j_session,
            target_data,
            current_aws_account_id,
            update_tag,
        )


@timeit
def cleanup_load_balancer_v2s(
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict,
    target_groups_cleanup_safe: bool = True,
) -> None:
    """Delete elbv2's and dependent resources in the DB without the most recent
    lastupdated tag. Cleans up non-IP MatchLinks, nodes, and listeners.

    The sync passes target_groups_cleanup_safe=False when a region denied
    DescribeTargetGroups. The target group nodes and the non-IP MatchLinks,
    which come from target group targets, then keep their last-known-good state.
    """
    if target_groups_cleanup_safe:
        # Cleanup non-IP target MatchLinks first (relationships must be cleaned before nodes)
        for matchlink in [
            LoadBalancerV2ToEC2InstanceMatchLink(),
            LoadBalancerV2ToAWSLambdaMatchLink(),
            LoadBalancerV2ToLoadBalancerV2MatchLink(),
        ]:
            GraphJob.from_matchlink(
                matchlink,
                "AWSAccount",
                common_job_parameters["AWS_ID"],
                common_job_parameters["UPDATE_TAG"],
            ).run(neo4j_session)

        # Cleanup AWSELBV2TargetGroup nodes before LoadBalancerV2 so ELBV2_TARGET_GROUP rels detach first
        GraphJob.from_node_schema(
            ELBV2TargetGroupSchema(),
            common_job_parameters,
        ).run(neo4j_session)
    else:
        logger.warning(
            "Skipping ELBV2 target group cleanup for account %s because DescribeTargetGroups was denied in one or more regions. Preserving last-known-good target group state.",
            common_job_parameters["AWS_ID"],
        )

    # Cleanup LoadBalancerV2 nodes
    GraphJob.from_node_schema(
        LoadBalancerV2Schema(),
        common_job_parameters,
    ).run(neo4j_session)

    # Cleanup AWSELBV2Listener nodes
    GraphJob.from_node_schema(
        ELBV2ListenerSchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def cleanup_load_balancer_v2_expose(
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict,
) -> None:
    """Remove stale IP-target edges only after a complete account inventory."""
    run_typed_analysis_job(
        AWS_LB_IP_TARGET_EXPOSURE,
        neo4j_session,
        {**common_job_parameters, "IP_TARGETS_BY_LB": {}, "CLEANUP_SAFE": True},
    )


@timeit
def sync_load_balancer_v2s(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict,
) -> None:
    """Phase 1: Sync LBv2 nodes, listeners, and non-IP MatchLinks (instance, lambda, alb).

    IP target resolution is deferred to sync_load_balancer_v2_expose (Phase 2)
    so that AWSEC2PrivateIp nodes created by ec2:network_interface exist first.
    """
    _migrate_legacy_loadbalancerv2_labels(
        neo4j_session,
        current_aws_account_id,
    )
    cleanup_safe = True
    target_groups_cleanup_safe = True

    for region in regions:
        logger.info(
            "Syncing EC2 load balancers v2 for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        try:
            fetched_target_groups = get_load_balancer_v2_region_target_groups(
                boto3_session,
                region,
            )
            if isinstance(fetched_target_groups, _FetchFailed):
                # Load the load balancers and listeners, but no target groups,
                # and keep the target groups that the last sync loaded.
                target_groups_cleanup_safe = False
                region_target_groups: List[Dict] = []
            else:
                region_target_groups = fetched_target_groups
            data = get_loadbalancer_v2_data(
                boto3_session,
                region,
                region_target_groups=region_target_groups,
            )
        except ELBV2TransientRegionFailure as error:
            cleanup_safe = False
            logger.warning(
                "Skipping ELBV2 sync for account %s in region %s after transient ELBV2 failure: %s",
                current_aws_account_id,
                region,
                error,
            )
            continue
        except ClientError as error:
            if _is_retryable_elbv2_client_error(error):
                cleanup_safe = False
                logger.warning(
                    "Skipping ELBV2 sync for account %s in region %s after AWS client retries were exhausted: %s",
                    current_aws_account_id,
                    region,
                    error,
                )
                continue
            raise
        load_load_balancer_v2s(
            neo4j_session,
            data,
            region,
            current_aws_account_id,
            update_tag,
            get_unattached_load_balancer_v2_target_groups(region_target_groups),
        )
    if cleanup_safe:
        cleanup_load_balancer_v2s(
            neo4j_session,
            common_job_parameters,
            target_groups_cleanup_safe=target_groups_cleanup_safe,
        )
    else:
        logger.warning(
            "Skipping ELBV2 cleanup for account %s because one or more regions had transient ELBV2 failures. Preserving last-known-good ELBV2 state.",
            current_aws_account_id,
        )


@timeit
def sync_load_balancer_v2_expose(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict,
) -> None:
    """Phase 2: Resolve IP targets and derive LBv2 -> AWSEC2PrivateIp EXPOSE edges.

    Runs after ec2:network_interface and ECS so target identity evidence exists.
    Re-fetches LBv2 data from AWS API to get target information.
    """
    cleanup_safe = True
    for region in regions:
        logger.info(
            "Syncing EC2 load balancer v2 IP targets for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        try:
            region_target_groups = get_load_balancer_v2_region_target_groups(
                boto3_session,
                region,
            )
            if isinstance(region_target_groups, _FetchFailed):
                # IP targets come from target groups only, so the region has
                # nothing to load, and its last-known-good edges must stay.
                cleanup_safe = False
                continue
            data = get_loadbalancer_v2_data(
                boto3_session,
                region,
                region_target_groups=region_target_groups,
            )
        except ELBV2TransientRegionFailure as error:
            cleanup_safe = False
            logger.warning(
                "Skipping ELBV2 IP target sync for account %s in region %s after transient ELBV2 failure: %s",
                current_aws_account_id,
                region,
                error,
            )
            continue
        except ClientError as error:
            if _is_retryable_elbv2_client_error(error):
                cleanup_safe = False
                logger.warning(
                    "Skipping ELBV2 IP target sync for account %s in region %s after AWS client retries were exhausted: %s",
                    current_aws_account_id,
                    region,
                    error,
                )
                continue
            raise
        _, _, _, target_data = _transform_load_balancer_v2_data(data)
        _load_load_balancer_v2_ip_targets(
            neo4j_session,
            target_data,
            current_aws_account_id,
            update_tag,
        )
    if cleanup_safe:
        cleanup_load_balancer_v2_expose(neo4j_session, common_job_parameters)
    else:
        logger.warning(
            "Skipping ELBV2 IP target cleanup for account %s because one or more regions had transient ELBV2 failures. Preserving last-known-good ELBV2 IP target state.",
            current_aws_account_id,
        )
