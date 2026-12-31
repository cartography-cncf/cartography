import boto3
from moto import mock_aws

from cartography.intel.aws.ec2.load_balancer_v2s import sync_load_balancer_v2s
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "123456789012"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789
OIDC_CONFIG = {
    "Issuer": "https://idp.example.com",
    "AuthorizationEndpoint": "https://idp.example.com/authorize",
    "TokenEndpoint": "https://idp.example.com/token",
    "UserInfoEndpoint": "https://idp.example.com/userinfo",
    "ClientId": "example-client",
    "ClientSecret": "example-secret",
}


def _create_alb_with_rules(boto3_session: boto3.Session) -> dict[str, str]:
    ec2 = boto3_session.client("ec2")
    vpc_id = ec2.create_vpc(CidrBlock="10.0.0.0/16")["Vpc"]["VpcId"]
    subnet_ids = [
        ec2.create_subnet(VpcId=vpc_id, CidrBlock=cidr, AvailabilityZone=zone)[
            "Subnet"
        ]["SubnetId"]
        for cidr, zone in (("10.0.1.0/24", "us-east-1a"), ("10.0.2.0/24", "us-east-1b"))
    ]
    elbv2 = boto3_session.client("elbv2")
    lb_arn = elbv2.create_load_balancer(
        Name="web", Subnets=subnet_ids, Type="application"
    )["LoadBalancers"][0]["LoadBalancerArn"]
    tg_arns = {
        name: elbv2.create_target_group(
            Name=name, Protocol="HTTP", Port=80, VpcId=vpc_id
        )["TargetGroups"][0]["TargetGroupArn"]
        for name in ("web", "api", "canary", "stable")
    }
    certificate_arn = boto3_session.client("acm").request_certificate(
        DomainName="example.com",
    )["CertificateArn"]
    # Authentication actions require an HTTPS listener.
    listener_arn = elbv2.create_listener(
        LoadBalancerArn=lb_arn,
        Protocol="HTTPS",
        Port=443,
        Certificates=[{"CertificateArn": certificate_arn}],
        DefaultActions=[{"Type": "forward", "TargetGroupArn": tg_arns["web"]}],
    )["Listeners"][0]["ListenerArn"]
    api_rule_arn = elbv2.create_rule(
        ListenerArn=listener_arn,
        Priority=10,
        Conditions=[
            {"Field": "host-header", "HostHeaderConfig": {"Values": ["example.com"]}},
            {"Field": "path-pattern", "PathPatternConfig": {"Values": ["/api/*"]}},
        ],
        Actions=[
            {
                "Type": "authenticate-oidc",
                "Order": 1,
                "AuthenticateOidcConfig": OIDC_CONFIG,
            },
            {"Type": "forward", "Order": 2, "TargetGroupArn": tg_arns["api"]},
        ],
    )["Rules"][0]["RuleArn"]
    canary_rule_arn = elbv2.create_rule(
        ListenerArn=listener_arn,
        Priority=20,
        Conditions=[
            {
                "Field": "http-header",
                "HttpHeaderConfig": {
                    "HttpHeaderName": "X-Release",
                    "Values": ["canary"],
                },
            },
        ],
        Actions=[
            {
                "Type": "forward",
                "ForwardConfig": {
                    "TargetGroups": [
                        {"TargetGroupArn": tg_arns["api"], "Weight": 90},
                        {"TargetGroupArn": tg_arns["canary"], "Weight": 0},
                        {"TargetGroupArn": tg_arns["stable"], "Weight": 10},
                    ],
                },
            },
        ],
    )["Rules"][0]["RuleArn"]
    default_rule_arn = next(
        rule["RuleArn"]
        for rule in elbv2.describe_rules(ListenerArn=listener_arn)["Rules"]
        if rule["IsDefault"]
    )
    return {
        "listener": listener_arn,
        "api_rule": api_rule_arn,
        "canary_rule": canary_rule_arn,
        "default_rule": default_rule_arn,
        **{f"{name}_tg": arn for name, arn in tg_arns.items()},
    }


def _sync(neo4j_session, boto3_session: boto3.Session, update_tag: int) -> None:
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        update_tag,
        {"UPDATE_TAG": update_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )


@mock_aws
def test_sync_load_balancer_v2s_links_listener_rules_to_target_groups(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    boto3_session = boto3.Session(region_name=TEST_REGION)
    arns = _create_alb_with_rules(boto3_session)
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    _sync(neo4j_session, boto3_session, TEST_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "AWSELBV2ListenerRule",
        ["id", "priority", "is_default", "requires_authentication"],
    ) == {
        (arns["api_rule"], 10, False, True),
        (arns["canary_rule"], 20, False, False),
        (arns["default_rule"], None, True, False),
    }
    assert check_rels(
        neo4j_session,
        "AWSELBV2Listener",
        "id",
        "AWSELBV2ListenerRule",
        "id",
        "HAS_RULE",
    ) == {
        (arns["listener"], arns["api_rule"]),
        (arns["listener"], arns["canary_rule"]),
        (arns["listener"], arns["default_rule"]),
    }
    # The canary target group has a weight of zero, so no traffic reaches it.
    assert check_rels(
        neo4j_session,
        "AWSELBV2ListenerRule",
        "id",
        "AWSELBV2TargetGroup",
        "id",
        "FORWARDS_TO",
    ) == {
        (arns["api_rule"], arns["api_tg"]),
        (arns["canary_rule"], arns["api_tg"]),
        (arns["canary_rule"], arns["stable_tg"]),
        (arns["default_rule"], arns["web_tg"]),
    }
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSELBV2ListenerRule",
        "id",
        "RESOURCE",
    ) == {
        (TEST_ACCOUNT_ID, arns["api_rule"]),
        (TEST_ACCOUNT_ID, arns["canary_rule"]),
        (TEST_ACCOUNT_ID, arns["default_rule"]),
    }


@mock_aws
def test_sync_load_balancer_v2s_removes_stale_listener_rules(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    boto3_session = boto3.Session(region_name=TEST_REGION)
    arns = _create_alb_with_rules(boto3_session)
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _sync(neo4j_session, boto3_session, TEST_UPDATE_TAG)
    elbv2 = boto3_session.client("elbv2")
    elbv2.delete_rule(RuleArn=arns["api_rule"])
    elbv2.modify_rule(
        RuleArn=arns["canary_rule"],
        Actions=[
            {
                "Type": "forward",
                "ForwardConfig": {
                    "TargetGroups": [
                        {"TargetGroupArn": arns["api_tg"], "Weight": 0},
                        {"TargetGroupArn": arns["canary_tg"], "Weight": 100},
                    ],
                },
            },
        ],
    )
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG + 1)

    # Act
    _sync(neo4j_session, boto3_session, TEST_UPDATE_TAG + 1)

    # Assert
    assert check_nodes(neo4j_session, "AWSELBV2ListenerRule", ["id"]) == {
        (arns["canary_rule"],),
        (arns["default_rule"],),
    }
    assert check_rels(
        neo4j_session,
        "AWSELBV2Listener",
        "id",
        "AWSELBV2ListenerRule",
        "id",
        "HAS_RULE",
    ) == {
        (arns["listener"], arns["canary_rule"]),
        (arns["listener"], arns["default_rule"]),
    }
    assert check_rels(
        neo4j_session,
        "AWSELBV2ListenerRule",
        "id",
        "AWSELBV2TargetGroup",
        "id",
        "FORWARDS_TO",
    ) == {
        (arns["canary_rule"], arns["canary_tg"]),
        (arns["default_rule"], arns["web_tg"]),
    }
