from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws.ec2
import cartography.intel.aws.ec2.security_groups
import tests.data.aws.ec2.security_groups
from cartography.analysis.aws.analysis import AWS_EC2_ASSET_EXPOSURE_INSTANCE
from cartography.analysis.aws.analysis import AWS_EC2_ASSET_EXPOSURE_LOAD_BALANCER_V2
from cartography.intel.aws.ec2.load_balancer_v2s import load_load_balancer_v2s
from cartography.util import run_typed_analysis_job
from tests.data.aws.ec2.security_groups import DESCRIBE_SGS
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "eu-north-1"
TEST_UPDATE_TAG = 123456789


def test_load_security_groups(neo4j_session):
    data = tests.data.aws.ec2.security_groups.DESCRIBE_SGS
    transformed = (
        cartography.intel.aws.ec2.security_groups.transform_ec2_security_group_data(
            data
        )
    )
    cartography.intel.aws.ec2.security_groups.load_ec2_security_groupinfo(
        neo4j_session,
        transformed,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        "sg-0fd4fff275d63600f",
        "sg-028e2522c72719996",
        "sg-06c795c66be8937be",
        "sg-053dba35430032a0d",
        "sg-web-server-12345",
    }

    nodes = neo4j_session.run(
        """
        MATCH (s:AWSEC2SecurityGroup) RETURN s.id;
        """,
    )
    actual_nodes = {n["s.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_load_security_groups_relationships(neo4j_session):
    # Create Test AWSAccount
    neo4j_session.run(
        """
        MERGE (aws:AWSAccount{id: $aws_account_id})
        ON CREATE SET aws.firstseen = timestamp()
        SET aws.lastupdated = $aws_update_tag, aws :Tenant
        """,
        aws_account_id=TEST_ACCOUNT_ID,
        aws_update_tag=TEST_UPDATE_TAG,
    )

    data = tests.data.aws.ec2.security_groups.DESCRIBE_SGS
    transformed = (
        cartography.intel.aws.ec2.security_groups.transform_ec2_security_group_data(
            data
        )
    )
    cartography.intel.aws.ec2.security_groups.load_ec2_security_groupinfo(
        neo4j_session,
        transformed,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        (
            "sg-028e2522c72719996",
            "sg-028e2522c72719996/IpPermissionsEgress/443/443/tcp",
        ),
        (
            "sg-028e2522c72719996",
            "sg-028e2522c72719996/IpPermissionsEgress/None/None/-1",
        ),
        ("sg-028e2522c72719996", "sg-028e2522c72719996/IpPermissionsEgress/80/80/tcp"),
        ("sg-028e2522c72719996", "sg-028e2522c72719996/IpPermissions/443/443/tcp"),
        ("sg-028e2522c72719996", "sg-028e2522c72719996/IpPermissions/80/80/tcp"),
        (
            "sg-053dba35430032a0d",
            "sg-053dba35430032a0d/IpPermissionsEgress/None/None/-1",
        ),
        ("sg-053dba35430032a0d", "sg-053dba35430032a0d/IpPermissions/None/None/-1"),
        (
            "sg-06c795c66be8937be",
            "sg-06c795c66be8937be/IpPermissionsEgress/443/443/tcp",
        ),
        (
            "sg-06c795c66be8937be",
            "sg-06c795c66be8937be/IpPermissionsEgress/None/None/-1",
        ),
        ("sg-06c795c66be8937be", "sg-06c795c66be8937be/IpPermissionsEgress/80/80/tcp"),
        ("sg-06c795c66be8937be", "sg-06c795c66be8937be/IpPermissions/443/443/tcp"),
        ("sg-06c795c66be8937be", "sg-06c795c66be8937be/IpPermissions/80/80/tcp"),
        (
            "sg-0fd4fff275d63600f",
            "sg-0fd4fff275d63600f/IpPermissionsEgress/None/None/-1",
        ),
        ("sg-0fd4fff275d63600f", "sg-0fd4fff275d63600f/IpPermissions/None/None/-1"),
        ("sg-web-server-12345", "sg-web-server-12345/IpPermissionsEgress/None/None/-1"),
        ("sg-web-server-12345", "sg-web-server-12345/IpPermissions/22/22/tcp"),
        ("sg-web-server-12345", "sg-web-server-12345/IpPermissions/22/2222/tcp"),
        ("sg-web-server-12345", "sg-web-server-12345/IpPermissions/80/80/tcp"),
        ("sg-web-server-12345", "sg-web-server-12345/IpPermissions/222/222/tcp"),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH (s:AWSEC2SecurityGroup)-[]-(r:IpRule) RETURN s.id,r.ruleid;
        """,
    )
    actual = {(r["s.id"], r["r.ruleid"]) for r in result}

    assert actual == expected_nodes


@patch.object(
    cartography.intel.aws.ec2.security_groups,
    "get_ec2_security_group_data",
    return_value=DESCRIBE_SGS,
)
def test_sync_ec2_security_groupinfo(mock_get_security_groups, neo4j_session):
    """
    Test that EC2 security groups sync correctly and create proper nodes and relationships
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    cartography.intel.aws.ec2.security_groups.sync_ec2_security_groupinfo(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert EC2 security groups exist
    assert check_nodes(neo4j_session, "AWSEC2SecurityGroup", ["id", "groupid"]) == {
        ("sg-028e2522c72719996", "sg-028e2522c72719996"),
        ("sg-053dba35430032a0d", "sg-053dba35430032a0d"),
        ("sg-06c795c66be8937be", "sg-06c795c66be8937be"),
        ("sg-0fd4fff275d63600f", "sg-0fd4fff275d63600f"),
        ("sg-web-server-12345", "sg-web-server-12345"),
    }

    # Assert security groups are connected to AWS account
    assert check_rels(
        neo4j_session,
        "AWSEC2SecurityGroup",
        "id",
        "AWSAccount",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("sg-028e2522c72719996", "000000000000"),
        ("sg-053dba35430032a0d", "000000000000"),
        ("sg-06c795c66be8937be", "000000000000"),
        ("sg-0fd4fff275d63600f", "000000000000"),
        ("sg-web-server-12345", "000000000000"),
    }

    # Assert IpPermissionInbound rules exist (only inbound rules)
    expected_inbound_rules = {
        ("sg-028e2522c72719996/IpPermissions/80/80/tcp", "sg-028e2522c72719996"),
        ("sg-028e2522c72719996/IpPermissions/443/443/tcp", "sg-028e2522c72719996"),
        ("sg-053dba35430032a0d/IpPermissions/None/None/-1", "sg-053dba35430032a0d"),
        ("sg-06c795c66be8937be/IpPermissions/80/80/tcp", "sg-06c795c66be8937be"),
        ("sg-06c795c66be8937be/IpPermissions/443/443/tcp", "sg-06c795c66be8937be"),
        ("sg-0fd4fff275d63600f/IpPermissions/None/None/-1", "sg-0fd4fff275d63600f"),
        ("sg-web-server-12345/IpPermissions/22/22/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/22/2222/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/80/80/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/222/222/tcp", "sg-web-server-12345"),
    }
    assert (
        check_nodes(neo4j_session, "IpPermissionInbound", ["ruleid", "groupid"])
        == expected_inbound_rules
    )

    # Assert each inbound rule keeps its own port range. sg-web-server-12345 holds
    # two rules whose ports and protocol concatenate to the same digits.
    assert check_nodes(
        neo4j_session, "IpPermissionInbound", ["groupid", "fromport", "toport"]
    ) == {
        ("sg-028e2522c72719996", 80, 80),
        ("sg-028e2522c72719996", 443, 443),
        ("sg-053dba35430032a0d", None, None),
        ("sg-06c795c66be8937be", 80, 80),
        ("sg-06c795c66be8937be", 443, 443),
        ("sg-0fd4fff275d63600f", None, None),
        ("sg-web-server-12345", 22, 22),
        ("sg-web-server-12345", 22, 2222),
        ("sg-web-server-12345", 80, 80),
        ("sg-web-server-12345", 222, 222),
    }

    # Assert IpRule rules exist (both inbound and outbound rules mixed together)
    expected_ip_rules = {
        ("sg-028e2522c72719996/IpPermissionsEgress/80/80/tcp", "sg-028e2522c72719996"),
        (
            "sg-028e2522c72719996/IpPermissionsEgress/443/443/tcp",
            "sg-028e2522c72719996",
        ),
        (
            "sg-028e2522c72719996/IpPermissionsEgress/None/None/-1",
            "sg-028e2522c72719996",
        ),
        ("sg-028e2522c72719996/IpPermissions/80/80/tcp", "sg-028e2522c72719996"),
        ("sg-028e2522c72719996/IpPermissions/443/443/tcp", "sg-028e2522c72719996"),
        (
            "sg-053dba35430032a0d/IpPermissionsEgress/None/None/-1",
            "sg-053dba35430032a0d",
        ),
        ("sg-053dba35430032a0d/IpPermissions/None/None/-1", "sg-053dba35430032a0d"),
        ("sg-06c795c66be8937be/IpPermissionsEgress/80/80/tcp", "sg-06c795c66be8937be"),
        (
            "sg-06c795c66be8937be/IpPermissionsEgress/443/443/tcp",
            "sg-06c795c66be8937be",
        ),
        (
            "sg-06c795c66be8937be/IpPermissionsEgress/None/None/-1",
            "sg-06c795c66be8937be",
        ),
        ("sg-06c795c66be8937be/IpPermissions/80/80/tcp", "sg-06c795c66be8937be"),
        ("sg-06c795c66be8937be/IpPermissions/443/443/tcp", "sg-06c795c66be8937be"),
        (
            "sg-0fd4fff275d63600f/IpPermissionsEgress/None/None/-1",
            "sg-0fd4fff275d63600f",
        ),
        ("sg-0fd4fff275d63600f/IpPermissions/None/None/-1", "sg-0fd4fff275d63600f"),
        ("sg-web-server-12345/IpPermissionsEgress/None/None/-1", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/22/22/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/22/2222/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/80/80/tcp", "sg-web-server-12345"),
        ("sg-web-server-12345/IpPermissions/222/222/tcp", "sg-web-server-12345"),
    }
    assert (
        check_nodes(neo4j_session, "IpRule", ["ruleid", "groupid"]) == expected_ip_rules
    )

    # Assert IpRule rules are connected to AWS account
    assert check_rels(
        neo4j_session,
        "IpRule",
        "ruleid",
        "AWSAccount",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("sg-028e2522c72719996/IpPermissionsEgress/80/80/tcp", "000000000000"),
        ("sg-028e2522c72719996/IpPermissionsEgress/443/443/tcp", "000000000000"),
        ("sg-028e2522c72719996/IpPermissionsEgress/None/None/-1", "000000000000"),
        ("sg-028e2522c72719996/IpPermissions/80/80/tcp", "000000000000"),
        ("sg-028e2522c72719996/IpPermissions/443/443/tcp", "000000000000"),
        ("sg-053dba35430032a0d/IpPermissionsEgress/None/None/-1", "000000000000"),
        ("sg-053dba35430032a0d/IpPermissions/None/None/-1", "000000000000"),
        ("sg-06c795c66be8937be/IpPermissionsEgress/80/80/tcp", "000000000000"),
        ("sg-06c795c66be8937be/IpPermissionsEgress/443/443/tcp", "000000000000"),
        ("sg-06c795c66be8937be/IpPermissionsEgress/None/None/-1", "000000000000"),
        ("sg-06c795c66be8937be/IpPermissions/80/80/tcp", "000000000000"),
        ("sg-06c795c66be8937be/IpPermissions/443/443/tcp", "000000000000"),
        ("sg-0fd4fff275d63600f/IpPermissionsEgress/None/None/-1", "000000000000"),
        ("sg-0fd4fff275d63600f/IpPermissions/None/None/-1", "000000000000"),
        ("sg-web-server-12345/IpPermissionsEgress/None/None/-1", "000000000000"),
        ("sg-web-server-12345/IpPermissions/22/22/tcp", "000000000000"),
        ("sg-web-server-12345/IpPermissions/22/2222/tcp", "000000000000"),
        ("sg-web-server-12345/IpPermissions/80/80/tcp", "000000000000"),
        ("sg-web-server-12345/IpPermissions/222/222/tcp", "000000000000"),
    }

    assert check_rels(
        neo4j_session,
        "AWSEC2SecurityGroup",
        "id",
        "AWSEC2SecurityGroup",
        "id",
        "ALLOWS_TRAFFIC_FROM",
        rel_direction_right=True,
    ) == {
        # Test self-referential security groups
        ("sg-053dba35430032a0d", "sg-053dba35430032a0d"),
        ("sg-0fd4fff275d63600f", "sg-0fd4fff275d63600f"),
        # Test cross-security group relationships
        ("sg-web-server-12345", "sg-028e2522c72719996"),
    }


def test_load_security_groups_ipv6_ranges_and_prefix_lists(neo4j_session):
    """
    IPv6 ranges and prefix lists in a rule are ingested next to the IPv4 ranges.
    """
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    data = tests.data.aws.ec2.security_groups.IPV6_AND_PREFIX_LIST_SGS

    # Act
    transformed = (
        cartography.intel.aws.ec2.security_groups.transform_ec2_security_group_data(
            data
        )
    )
    prefix_lists = cartography.intel.aws.ec2.security_groups.transform_ec2_security_group_prefix_lists(
        data
    )
    cartography.intel.aws.ec2.security_groups.load_ec2_security_groupinfo(
        neo4j_session,
        transformed,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        prefix_lists,
    )

    # Assert - IPv4 and IPv6 ranges link to the rules that name them
    https = "sg-dualstack0000001/IpPermissions/443/443/tcp"
    ssh = "sg-dualstack0000001/IpPermissions/22/22/tcp"
    egress = "sg-dualstack0000001/IpPermissionsEgress/None/None/-1"
    assert check_rels(
        neo4j_session,
        "AWSIpRange",
        "range",
        "AWSIpRule",
        "ruleid",
        "MEMBER_OF_IP_RULE",
        rel_direction_right=True,
    ) == {
        ("::/0", https),
        ("10.0.0.0/8", ssh),
        ("2001:db8::/32", ssh),
        ("0.0.0.0/0", egress),
        ("::/0", egress),
    }
    assert check_nodes(neo4j_session, "AWSIpRange", ["id", "family"]) == {
        ("::/0", "ipv6"),
        ("2001:db8::/32", "ipv6"),
        ("10.0.0.0/8", "ipv4"),
        ("0.0.0.0/0", "ipv4"),
    }

    # Assert - the prefix list links to its rule and to the account
    assert check_rels(
        neo4j_session,
        "AWSEC2PrefixList",
        "id",
        "AWSIpRule",
        "ruleid",
        "MEMBER_OF_IP_RULE",
        rel_direction_right=True,
    ) == {("pl-00000000000000001", ssh), ("pl-00000000000000002", egress)}
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSEC2PrefixList",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "pl-00000000000000001"),
        (TEST_ACCOUNT_ID, "pl-00000000000000002"),
    }

    # Act - cleanup with a later tag removes the stale prefix list
    cartography.intel.aws.ec2.security_groups.cleanup_ec2_security_groupinfo(
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG + 1, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSEC2PrefixList", ["id"]) == set()


def _load_ipv6_exposure_graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    # sg-ipv6-https opens tcp/443 to ::/0 only. sg-ipv6-ssh opens tcp/22 to ::/0 only.
    groups = [
        {
            "GroupId": group_id,
            "GroupName": group_id,
            "VpcId": "vpc-00000000000000001",
            "IpPermissions": [
                {
                    "IpProtocol": "tcp",
                    "FromPort": port,
                    "ToPort": port,
                    "IpRanges": [],
                    "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
                },
            ],
        }
        for group_id, port in (("sg-ipv6-https", 443), ("sg-ipv6-ssh", 22))
    ]
    cartography.intel.aws.ec2.security_groups.load_ec2_security_groupinfo(
        neo4j_session,
        cartography.intel.aws.ec2.security_groups.transform_ec2_security_group_data(
            groups
        ),
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    load_load_balancer_v2s(
        neo4j_session,
        [
            {
                "DNSName": f"{name}.elb.example.invalid",
                "LoadBalancerName": name,
                "LoadBalancerArn": f"arn:aws:elasticloadbalancing:{TEST_REGION}:{TEST_ACCOUNT_ID}:loadbalancer/app/{name}/1",
                "CreatedTime": "2026-01-01 00:00:00",
                "Type": "application",
                "Scheme": "internet-facing",
                "IpAddressType": address_type,
                "SecurityGroups": ["sg-ipv6-https"],
                "Listeners": [
                    {
                        "ListenerArn": f"arn:aws:elasticloadbalancing:{TEST_REGION}:{TEST_ACCOUNT_ID}:listener/app/{name}/1/1",
                        "Port": 443,
                        "Protocol": "HTTPS",
                    },
                ],
                "TargetGroups": [],
            }
            for name, address_type in (
                ("dualstack-alb", "dualstack"),
                ("ipv4-alb", "ipv4"),
            )
        ],
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    # Two instances in sg-ipv6-ssh: only one has an IPv6 address on its interface.
    # The address is an AWSEC2Ipv6Address node, as the instance sync loads it. The
    # interface has no ipv6_addresses property, which only the interface sync writes.
    for instance_id, ipv6 in (("i-ipv6", ["2001:db8::10"]), ("i-ipv4", [])):
        neo4j_session.run(
            """
            MATCH (sg:AWSEC2SecurityGroup {id: 'sg-ipv6-ssh'})
            MERGE (i:AWSEC2Instance {id: $instance_id})
            SET i.instanceid = $instance_id, i.lastupdated = $tag
            MERGE (ni:AWSNetworkInterface {id: 'eni-' + $instance_id})
            SET ni.lastupdated = $tag
            MERGE (i)-[:NETWORK_INTERFACE]->(ni)
            MERGE (ni)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(sg)
            WITH ni
            UNWIND $ipv6 AS address
            MERGE (ip:AWSEC2Ipv6Address {id: address})
            SET ip.lastupdated = $tag
            MERGE (ni)-[:IPV6_ADDRESS]->(ip)
            """,
            instance_id=instance_id,
            ipv6=ipv6,
            tag=TEST_UPDATE_TAG,
        )


def test_ipv6_open_rules_count_as_internet_exposure(neo4j_session):
    """
    ::/0 opens a target to the internet when the target can receive IPv6 traffic.
    """
    # Arrange
    _load_ipv6_exposure_graph(neo4j_session)
    params = {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID}

    # Act
    run_typed_analysis_job(
        AWS_EC2_ASSET_EXPOSURE_LOAD_BALANCER_V2, neo4j_session, params
    )
    run_typed_analysis_job(AWS_EC2_ASSET_EXPOSURE_INSTANCE, neo4j_session, params)

    # Assert - only the dual-stack load balancer accepts IPv6 clients
    assert check_nodes(
        neo4j_session,
        "AWSLoadBalancerV2",
        ["name", "ip_address_type", "exposed_internet"],
    ) == {
        ("dualstack-alb", "dualstack", True),
        ("ipv4-alb", "ipv4", None),
    }
    # Assert - only the instance with an IPv6 address is directly exposed
    exposure = {
        record["id"]: (record["exposed"], record["types"])
        for record in neo4j_session.run(
            """
            MATCH (i:AWSEC2Instance)
            RETURN i.id AS id, i.exposed_internet AS exposed,
                   i.exposed_internet_type AS types
            """,
        )
    }
    assert exposure == {
        "i-ipv6": (True, ["direct"]),
        "i-ipv4": (None, None),
    }
