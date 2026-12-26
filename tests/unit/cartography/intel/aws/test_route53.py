import pytest

from cartography.intel.aws.route53 import _decode_route53_escapes
from cartography.intel.aws.route53 import _normalize_dns_target
from cartography.intel.aws.route53 import _normalize_record_target
from cartography.intel.aws.route53 import transform_record_set

LB_DNS_NAME = "myawesomeloadbalancer.us-east-1.elb.amazonaws.com"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (f"{LB_DNS_NAME}.", LB_DNS_NAME),
        # Route53 usually sends a trailing dot, but not always.
        (LB_DNS_NAME, LB_DNS_NAME),
        ("MyHost.Example.COM.", "myhost.example.com"),
        # This function never strips `dualstack.`; _normalize_record_target does, for ELBs only.
        ("dualstack.internal.example.com.", "dualstack.internal.example.com"),
    ],
)
def test_normalize_dns_target(value, expected):
    assert _normalize_dns_target(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        # Route53 puts a `dualstack.` prefix on ELB alias targets; the ELB APIs do not.
        (f"dualstack.{LB_DNS_NAME}.", LB_DNS_NAME),
        (f"dualstack.{LB_DNS_NAME}", LB_DNS_NAME),
        (f"{LB_DNS_NAME}.", LB_DNS_NAME),
        # aws-cn and GovCloud ELBs carry the same prefix.
        (
            "dualstack.my-lb-1.cn-north-1.elb.amazonaws.com.cn.",
            "my-lb-1.cn-north-1.elb.amazonaws.com.cn",
        ),
        (
            "dualstack.my-lb-1.us-gov-west-1.elb.amazonaws.com.",
            "my-lb-1.us-gov-west-1.elb.amazonaws.com",
        ),
        # An alias may target another record in the same hosted zone rather than an ELB. There
        # a leading `dualstack.` is part of a genuinely different hostname, so it must survive.
        ("dualstack.internal.example.com.", "dualstack.internal.example.com"),
        # Network Load Balancers put the region after `elb`.
        (
            "dualstack.my-nlb-0123456789abcdef.elb.us-east-1.amazonaws.com.",
            "my-nlb-0123456789abcdef.elb.us-east-1.amazonaws.com",
        ),
        (
            "dualstack.my-nlb-0123456789abcdef.elb.cn-north-1.amazonaws.com.cn.",
            "my-nlb-0123456789abcdef.elb.cn-north-1.amazonaws.com.cn",
        ),
        # `.elb.` can appear anywhere in a customer zone, so only the AWS-owned suffix is
        # conclusive. This name is not an ELB and must be left alone.
        (
            "dualstack.app.elb.internal.example.com.",
            "dualstack.app.elb.internal.example.com",
        ),
        # A name in another AWS service domain needs a region-shaped label to count as an ELB.
        (
            "dualstack.example.elb.s3-website-us-east-1.amazonaws.com.",
            "dualstack.example.elb.s3-website-us-east-1.amazonaws.com",
        ),
        # Non-ELB alias targets never carry the prefix and must not be rewritten either.
        ("d111111abcdef8.cloudfront.net.", "d111111abcdef8.cloudfront.net"),
        # `dualstack` is only a prefix, never stripped from the middle of a name.
        (f"host.dualstack.{LB_DNS_NAME}.", f"host.dualstack.{LB_DNS_NAME}"),
    ],
)
def test_normalize_record_target(value, expected):
    assert _normalize_record_target(value) == expected


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        # On an ordinary CNAME a leading `dualstack.` is part of the operator's hostname.
        ("dualstack.internal.example.com.", "dualstack.internal.example.com"),
        # A CNAME to an ELB's dualstack name points at the same load balancer.
        (f"dualstack.{LB_DNS_NAME}.", LB_DNS_NAME),
    ],
)
def test_transform_record_set_ordinary_cname_target(target, expected):
    record_set = {
        "Name": "app.example.com.",
        "Type": "CNAME",
        "TTL": 300,
        "ResourceRecords": [{"Value": target}],
    }

    transformed = transform_record_set(
        record_set, "/hostedzone/ZONE", "app.example.com"
    )

    assert transformed is not None
    assert transformed["value"] == expected


@pytest.mark.parametrize(
    "record_type",
    ["A", "AAAA", "CNAME"],
)
def test_transform_record_set_strips_dualstack_from_alias_targets(record_type):
    record_set = {
        "Name": "app.example.com.",
        "Type": record_type,
        "AliasTarget": {
            "HostedZoneId": "HOSTED_ZONE_2",
            "DNSName": f"dualstack.{LB_DNS_NAME}.",
            "EvaluateTargetHealth": False,
        },
    }

    transformed = transform_record_set(
        record_set, "/hostedzone/ZONE", "app.example.com"
    )

    assert transformed is not None
    assert transformed["value"] == LB_DNS_NAME


def test_transform_record_set_leaves_ip_values_alone():
    record_set = {
        "Name": "app.example.com.",
        "Type": "A",
        "ResourceRecords": [{"Value": "1.2.3.4"}, {"Value": "5.6.7.8"}],
        "TTL": 300,
    }

    transformed = transform_record_set(
        record_set, "/hostedzone/ZONE", "app.example.com"
    )

    assert transformed is not None
    assert transformed["value"] == "1.2.3.4,5.6.7.8"
    assert transformed["ip_addresses"] == ["1.2.3.4", "5.6.7.8"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("\\052.example.com", "*.example.com"),
        ("\\100.example.com", "@.example.com"),
        ("https\\072\\057\\057api.example.com", "https://api.example.com"),
        ("www.example.com", "www.example.com"),
        # These would change how the name splits into labels, so they stay escaped.
        ("a\\056b.example.com", "a\\056b.example.com"),
        ("a\\134052.example.com", "a\\134052.example.com"),
        # Whitespace, control characters and non-ASCII bytes cannot be part of a hostname.
        (
            "ns-1.example.net.\\040ns-2.example.net",
            "ns-1.example.net.\\040ns-2.example.net",
        ),
        ("mail\\000.example.com", "mail\\000.example.com"),
        ("caf\\303\\251.example.com", "caf\\303\\251.example.com"),
    ],
)
def test_decode_route53_escapes(value, expected):
    assert _decode_route53_escapes(value) == expected


def test_transform_record_set_decodes_wildcard_only_in_hostname_fields():
    record = transform_record_set(
        {
            "Name": "\\052.example.com.",
            "Type": "A",
            "AliasTarget": {"DNSName": "\\052.Endpoint.example.net."},
        },
        "/hostedzone/ZONE",
        "\\052.example.com",
    )

    assert record["id"] == "/hostedzone/ZONE/\\052.example.com/ALIAS"
    assert record["name"] == "\\052.example.com"
    assert record["value"] == "\\052.endpoint.example.net"
    assert record["name_normalized"] == "*.example.com"
    assert record["target_hostname"] == "*.endpoint.example.net"
