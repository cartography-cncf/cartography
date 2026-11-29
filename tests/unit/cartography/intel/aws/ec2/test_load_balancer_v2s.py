from copy import deepcopy
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError
from botocore.exceptions import ConnectTimeoutError

from cartography.intel.aws.ec2 import load_balancer_v2s
from tests.data.aws.ec2.load_balancer_v2s import REGION_ATTACHED_TG_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_LB_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_LB_DNS_NAME
from tests.data.aws.ec2.load_balancer_v2s import REGION_LOAD_BALANCERS
from tests.data.aws.ec2.load_balancer_v2s import REGION_SECOND_LB_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_SECOND_LB_DNS_NAME
from tests.data.aws.ec2.load_balancer_v2s import REGION_SHARED_TG_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_TARGET_GROUPS
from tests.data.aws.ec2.load_balancer_v2s import REGION_TARGET_HEALTH
from tests.data.aws.ec2.load_balancer_v2s import REGION_UNATTACHED_TG_ARN


def _make_client_error(code: str, status_code: int, operation: str) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": "temporary service issue"},
            "ResponseMetadata": {"HTTPStatusCode": status_code},
        },
        operation,
    )


def test_get_loadbalancer_v2_data_raises_transient_region_failure_on_connect_timeout():
    boto3_session = MagicMock()
    client = boto3_session.client.return_value
    paginator = client.get_paginator.return_value
    paginator.paginate.side_effect = ConnectTimeoutError(
        endpoint_url="https://elasticloadbalancing.me-central-1.amazonaws.com/",
        error="timed out",
    )

    with pytest.raises(load_balancer_v2s.ELBV2TransientRegionFailure):
        load_balancer_v2s.get_loadbalancer_v2_data(boto3_session, "me-central-1")


def test_sync_load_balancer_v2s_skips_cleanup_after_transient_region_failure(mocker):
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s._migrate_legacy_loadbalancerv2_labels"
    )
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.get_loadbalancer_v2_data",
        side_effect=load_balancer_v2s.ELBV2TransientRegionFailure("temporary failure"),
    )
    cleanup = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.cleanup_load_balancer_v2s"
    )

    load_balancer_v2s.sync_load_balancer_v2s(
        MagicMock(),
        MagicMock(),
        ["me-central-1"],
        "123456789012",
        1,
        {"AWS_ID": "123456789012", "UPDATE_TAG": 1},
    )

    cleanup.assert_not_called()


def test_sync_load_balancer_v2s_skips_cleanup_after_retryable_client_error(mocker):
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s._migrate_legacy_loadbalancerv2_labels"
    )
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.get_loadbalancer_v2_data",
        side_effect=_make_client_error(
            "ServiceUnavailable",
            503,
            "DescribeLoadBalancers",
        ),
    )
    cleanup = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.cleanup_load_balancer_v2s"
    )

    load_balancer_v2s.sync_load_balancer_v2s(
        MagicMock(),
        MagicMock(),
        ["me-central-1"],
        "123456789012",
        1,
        {"AWS_ID": "123456789012", "UPDATE_TAG": 1},
    )

    cleanup.assert_not_called()


def test_get_region_target_groups_raises_transient_region_failure_on_connect_timeout():
    # aws_handle_regions turns a bare timeout into [], so the getter must raise
    # ELBV2TransientRegionFailure itself for the sync to see the failed region.
    boto3_session = MagicMock()
    client = boto3_session.client.return_value
    paginator = client.get_paginator.return_value
    paginator.paginate.side_effect = ConnectTimeoutError(
        endpoint_url="https://elasticloadbalancing.me-central-1.amazonaws.com/",
        error="timed out",
    )

    with pytest.raises(load_balancer_v2s.ELBV2TransientRegionFailure):
        load_balancer_v2s.get_load_balancer_v2_region_target_groups(
            boto3_session,
            "me-central-1",
        )


@pytest.mark.parametrize(
    "error",
    [
        load_balancer_v2s.ELBV2TransientRegionFailure("temporary failure"),
        _make_client_error("ServiceUnavailable", 503, "DescribeTargetGroups"),
    ],
)
def test_sync_load_balancer_v2s_skips_cleanup_after_region_target_group_failure(
    mocker,
    error,
):
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s._migrate_legacy_loadbalancerv2_labels"
    )
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.get_load_balancer_v2_region_target_groups",
        side_effect=error,
    )
    get_data = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.get_loadbalancer_v2_data"
    )
    load = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.load_load_balancer_v2s"
    )
    cleanup = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.cleanup_load_balancer_v2s"
    )

    load_balancer_v2s.sync_load_balancer_v2s(
        MagicMock(),
        MagicMock(),
        ["me-central-1"],
        "123456789012",
        1,
        {"AWS_ID": "123456789012", "UPDATE_TAG": 1},
    )

    get_data.assert_not_called()
    load.assert_not_called()
    cleanup.assert_not_called()


def test_sync_load_balancer_v2_expose_skips_cleanup_after_transient_region_failure(
    mocker,
):
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.get_loadbalancer_v2_data",
        side_effect=load_balancer_v2s.ELBV2TransientRegionFailure("temporary failure"),
    )
    cleanup = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.cleanup_load_balancer_v2_expose"
    )

    load_balancer_v2s.sync_load_balancer_v2_expose(
        MagicMock(),
        MagicMock(),
        ["me-central-1"],
        "123456789012",
        1,
        {"AWS_ID": "123456789012", "UPDATE_TAG": 1},
    )

    cleanup.assert_not_called()


def test_transform_load_balancer_v2_lowercases_dnsname_but_not_id():
    raw_dns_name = "My-ALB-1234567890.us-east-1.elb.amazonaws.com"
    data = [
        {
            "DNSName": raw_dns_name,
            "LoadBalancerName": "My-ALB",
            "CreatedTime": "2024-01-01 00:00:00",
            "Listeners": [
                {
                    "ListenerArn": "arn:aws:elasticloadbalancing:::listener/my-alb/1",
                    "Port": 443,
                    "Protocol": "HTTPS",
                },
            ],
            "TargetGroups": [
                {
                    "TargetGroupArn": "arn:aws:elasticloadbalancing:::targetgroup/tg/1",
                    "TargetGroupName": "tg",
                    "TargetType": "instance",
                    "Targets": ["i-01"],
                },
            ],
        },
    ]

    lb_data, listener_data, tg_data, target_data = (
        load_balancer_v2s._transform_load_balancer_v2_data(data)
    )

    # `DNSName` is the node id and the join key for listeners and target groups, so it
    # must stay byte-for-byte what AWS returned.
    assert lb_data[0]["DNSName"] == raw_dns_name
    assert lb_data[0]["DNSNameLower"] == raw_dns_name.lower()
    assert listener_data[0]["LoadBalancerId"] == raw_dns_name
    assert tg_data[0]["LoadBalancerId"] == [raw_dns_name]
    assert target_data[0]["LoadBalancerId"] == raw_dns_name


def _region_elbv2_client() -> MagicMock:
    """Fake ELBv2 client that filters DescribeTargetGroups the way AWS does."""

    target_group_filters: list[str | None] = []

    def _describe_target_groups(**kwargs):
        lb_arn = kwargs.get("LoadBalancerArn")
        target_group_filters.append(lb_arn)
        groups = [
            tg
            for tg in REGION_TARGET_GROUPS
            if lb_arn is None or lb_arn in tg["LoadBalancerArns"]
        ]
        return [{"TargetGroups": deepcopy(groups)}]

    pages = {
        "describe_load_balancers": lambda **kwargs: [
            {"LoadBalancers": deepcopy(REGION_LOAD_BALANCERS)}
        ],
        "describe_listeners": lambda **kwargs: [{"Listeners": []}],
        "describe_target_groups": _describe_target_groups,
    }

    def _paginator(operation):
        paginator = MagicMock()
        paginator.paginate.side_effect = pages[operation]
        return paginator

    client = MagicMock()
    client.target_group_filters = target_group_filters
    client.get_paginator.side_effect = _paginator
    client.describe_target_health.side_effect = lambda TargetGroupArn: {
        "TargetHealthDescriptions": deepcopy(REGION_TARGET_HEALTH[TargetGroupArn])
    }
    return client


def test_get_loadbalancer_v2_data_lists_target_groups_once_per_region():
    boto3_session = MagicMock()
    client = _region_elbv2_client()
    boto3_session.client.return_value = client

    data = load_balancer_v2s.get_loadbalancer_v2_data(boto3_session, "us-east-1")

    # One unfiltered DescribeTargetGroups call for the region, none per load balancer.
    assert client.target_group_filters == [None]
    tgs_by_lb = {
        lb["LoadBalancerArn"]: sorted(tg["TargetGroupArn"] for tg in lb["TargetGroups"])
        for lb in data
    }
    assert tgs_by_lb == {
        REGION_LB_ARN: sorted([REGION_ATTACHED_TG_ARN, REGION_SHARED_TG_ARN]),
        REGION_SECOND_LB_ARN: [REGION_SHARED_TG_ARN],
    }


def test_get_unattached_load_balancer_v2_target_groups():
    unattached = load_balancer_v2s.get_unattached_load_balancer_v2_target_groups(
        deepcopy(REGION_TARGET_GROUPS),
    )

    assert [tg["TargetGroupArn"] for tg in unattached] == [REGION_UNATTACHED_TG_ARN]


def test_transform_unattached_target_groups_have_no_load_balancer():
    boto3_session = MagicMock()
    boto3_session.client.return_value = _region_elbv2_client()
    data = load_balancer_v2s.get_loadbalancer_v2_data(boto3_session, "us-east-1")
    unattached = load_balancer_v2s.get_unattached_load_balancer_v2_target_groups(
        deepcopy(REGION_TARGET_GROUPS),
    )

    _, _, tg_data, target_data = load_balancer_v2s._transform_load_balancer_v2_data(
        data,
        unattached,
    )

    lbs_by_tg = {tg["TargetGroupArn"]: sorted(tg["LoadBalancerId"]) for tg in tg_data}
    assert lbs_by_tg == {
        REGION_ATTACHED_TG_ARN: [REGION_LB_DNS_NAME],
        REGION_SHARED_TG_ARN: sorted([REGION_LB_DNS_NAME, REGION_SECOND_LB_DNS_NAME]),
        REGION_UNATTACHED_TG_ARN: [],
    }
    # A target group with no load balancer exposes nothing.
    assert {t["TargetGroupArn"] for t in target_data} == {
        REGION_ATTACHED_TG_ARN,
        REGION_SHARED_TG_ARN,
    }


def test_sync_load_balancer_v2s_lists_target_groups_once_per_region(mocker):
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s._migrate_legacy_loadbalancerv2_labels"
    )
    mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.cleanup_load_balancer_v2s"
    )
    load = mocker.patch(
        "cartography.intel.aws.ec2.load_balancer_v2s.load_load_balancer_v2s"
    )
    boto3_session = MagicMock()
    client = _region_elbv2_client()
    boto3_session.client.return_value = client

    load_balancer_v2s.sync_load_balancer_v2s(
        MagicMock(),
        boto3_session,
        ["us-east-1"],
        "000000000000",
        1,
        {"AWS_ID": "000000000000", "UPDATE_TAG": 1},
    )

    # Phase 1 lists the region's target groups once, with no filter, and both
    # the attached and the unattached target groups come from that one list.
    assert client.target_group_filters == [None]
    load.assert_called_once()
    data = load.call_args.args[1]
    unattached = load.call_args.args[5]
    assert {tg["TargetGroupArn"] for lb in data for tg in lb["TargetGroups"]} == {
        REGION_ATTACHED_TG_ARN,
        REGION_SHARED_TG_ARN,
    }
    assert [tg["TargetGroupArn"] for tg in unattached] == [REGION_UNATTACHED_TG_ARN]


def test_get_load_balancer_v2_target_groups_keeps_per_load_balancer_signature():
    # The sync no longer calls this function, but external callers still can.
    client = _region_elbv2_client()

    target_groups = load_balancer_v2s.get_load_balancer_v2_target_groups(
        client,
        REGION_SECOND_LB_ARN,
    )

    assert client.target_group_filters == [REGION_SECOND_LB_ARN]
    assert [tg["TargetGroupArn"] for tg in target_groups] == [REGION_SHARED_TG_ARN]
    assert target_groups[0]["Targets"] == ["i-0000000000000000b"]
