from copy import deepcopy
from unittest.mock import MagicMock
from unittest.mock import patch

from botocore.exceptions import ClientError

import cartography.intel.aws.ec2.load_balancer_v2s
from cartography.analysis.aws.analysis import AWS_LB_CONTAINER_EXPOSURE
from cartography.analysis.aws.analysis import AWS_LB_NACL_DIRECT
from cartography.intel.aws.ec2.load_balancer_v2s import (
    _migrate_legacy_loadbalancerv2_labels,
)
from cartography.intel.aws.ec2.load_balancer_v2s import sync_load_balancer_v2_expose
from cartography.intel.aws.ec2.load_balancer_v2s import sync_load_balancer_v2s
from cartography.util import run_typed_analysis_job
from tests.data.aws.ec2.load_balancer_v2s import GET_LOAD_BALANCER_V2_DATA
from tests.data.aws.ec2.load_balancer_v2s import REGION_ATTACHED_TG_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_LB_DNS_NAME
from tests.data.aws.ec2.load_balancer_v2s import REGION_LOAD_BALANCERS
from tests.data.aws.ec2.load_balancer_v2s import REGION_SECOND_LB_DNS_NAME
from tests.data.aws.ec2.load_balancer_v2s import REGION_SHARED_TG_ARN
from tests.data.aws.ec2.load_balancer_v2s import REGION_TARGET_GROUPS
from tests.data.aws.ec2.load_balancer_v2s import REGION_TARGET_HEALTH
from tests.data.aws.ec2.load_balancer_v2s import REGION_UNATTACHED_TG_ARN
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789


def _create_test_subnets_security_groups_and_instances(neo4j_session):
    """Create test subnets, security groups, and EC2 instances for relationship testing."""
    # Create subnets
    for subnet_id in ["subnet-11111111", "subnet-22222222", "subnet-33333333"]:
        neo4j_session.run(
            """
            MERGE (s:AWSEC2Subnet{subnetid: $subnet_id})
            SET s.lastupdated = $update_tag
            """,
            subnet_id=subnet_id,
            update_tag=TEST_UPDATE_TAG,
        )
    # Create security groups
    for sg_id in ["sg-12345678", "sg-87654321"]:
        neo4j_session.run(
            """
            MERGE (sg:AWSEC2SecurityGroup{groupid: $sg_id})
            SET sg.lastupdated = $update_tag
            """,
            sg_id=sg_id,
            update_tag=TEST_UPDATE_TAG,
        )
    # Create EC2 instances
    for instance_id in ["i-1234567890abcdef0", "i-0987654321fedcba0"]:
        neo4j_session.run(
            """
            MERGE (i:AWSEC2Instance{instanceid: $instance_id})
            SET i.lastupdated = $update_tag
            """,
            instance_id=instance_id,
            update_tag=TEST_UPDATE_TAG,
        )


@patch.object(
    cartography.intel.aws.ec2.load_balancer_v2s,
    "get_loadbalancer_v2_data",
    return_value=GET_LOAD_BALANCER_V2_DATA,
)
def test_sync_load_balancer_v2s(mock_get_loadbalancer_v2_data, neo4j_session):
    """
    Ensure that AWSLoadBalancerV2 and AWSELBV2Listener are synced correctly with relationships.
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _create_test_subnets_security_groups_and_instances(neo4j_session)

    # Act
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - AWSLoadBalancerV2 nodes exist
    assert check_nodes(
        neo4j_session,
        "AWSLoadBalancerV2",
        ["id", "name", "type", "scheme"],
    ) == {
        (
            "test-alb-1234567890.us-east-1.elb.amazonaws.com",
            "test-alb",
            "application",
            "internet-facing",
        ),
        (
            "test-nlb-abcdef0123.us-east-1.elb.amazonaws.com",
            "test-nlb",
            "network",
            "internal",
        ),
    }

    # Assert - Relationships (AWSAccount)-[RESOURCE]->(AWSLoadBalancerV2)
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSLoadBalancerV2",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "test-alb-1234567890.us-east-1.elb.amazonaws.com"),
        (TEST_ACCOUNT_ID, "test-nlb-abcdef0123.us-east-1.elb.amazonaws.com"),
    }

    # Assert - AWSELBV2Listener nodes exist with mTLS fields
    assert check_nodes(
        neo4j_session,
        "AWSELBV2Listener",
        [
            "id",
            "port",
            "protocol",
            "mutual_authentication_mode",
            "trust_store_arn",
            "ignore_client_certificate_expiry",
            "trust_store_association_status",
            "advertise_trust_store_ca_names",
        ],
    ) == {
        (
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/abcdef1234567890",
            443,
            "HTTPS",
            "verify",
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:truststore/test-ts/1111222233334444",
            False,
            "active",
            "on",
        ),
        (
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/1234567890abcdef",
            80,
            "HTTP",
            None,
            None,
            None,
            None,
            None,
        ),
        (
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/net/test-nlb/abcdef0123456789/fedcba9876543210",
            443,
            "TLS",
            None,
            None,
            None,
            None,
            None,
        ),
    }

    # Assert - Relationships (AWSLoadBalancerV2)-[ELBV2_LISTENER]->(AWSELBV2Listener)
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSELBV2Listener",
        "id",
        "ELBV2_LISTENER",
        rel_direction_right=True,
    ) == {
        (
            "test-alb-1234567890.us-east-1.elb.amazonaws.com",
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/abcdef1234567890",
        ),
        (
            "test-alb-1234567890.us-east-1.elb.amazonaws.com",
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/1234567890abcdef",
        ),
        (
            "test-nlb-abcdef0123.us-east-1.elb.amazonaws.com",
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/net/test-nlb/abcdef0123456789/fedcba9876543210",
        ),
    }

    # Assert - Relationships (AWSLoadBalancerV2)-[SUBNET]->(AWSEC2Subnet)
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSEC2Subnet",
        "subnetid",
        "SUBNET",
        rel_direction_right=True,
    ) == {
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "subnet-11111111"),
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "subnet-22222222"),
        ("test-nlb-abcdef0123.us-east-1.elb.amazonaws.com", "subnet-33333333"),
    }

    # Assert - Relationships (AWSLoadBalancerV2)-[MEMBER_OF_EC2_SECURITY_GROUP]->(AWSEC2SecurityGroup)
    # Only ALBs have security groups, not NLBs
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSEC2SecurityGroup",
        "groupid",
        "MEMBER_OF_EC2_SECURITY_GROUP",
        rel_direction_right=True,
    ) == {
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "sg-12345678"),
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "sg-87654321"),
    }

    # Assert - Relationships (AWSLoadBalancerV2)-[EXPOSE]->(AWSEC2Instance)
    # Only for target groups with target type = instance
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSEC2Instance",
        "instanceid",
        "EXPOSE",
        rel_direction_right=True,
    ) == {
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "i-1234567890abcdef0"),
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "i-0987654321fedcba0"),
    }


@patch.object(
    cartography.intel.aws.ec2.load_balancer_v2s,
    "get_loadbalancer_v2_data",
    return_value=GET_LOAD_BALANCER_V2_DATA,
)
def test_sync_load_balancer_v2_expose(mock_get_loadbalancer_v2_data, neo4j_session):
    """
    Ensure that Phase 2 (sync_load_balancer_v2_expose) creates EXPOSE rels to AWSEC2PrivateIp.
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _create_test_subnets_security_groups_and_instances(neo4j_session)

    # Phase 1: sync LB nodes + non-IP matchlinks
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Create AWSEC2PrivateIp nodes (normally created by ec2:network_interface)
    for ip in ["10.0.0.50", "10.0.0.51"]:
        neo4j_session.run(
            """
            MERGE (ip:AWSEC2PrivateIp{id: $ip})
            SET ip.lastupdated = $tag, ip.private_ip_address = $ip
            MERGE (eni:AWSNetworkInterface {id: 'eni-' + $ip})
            SET eni.region = $region
            MERGE (eni)-[:PRIVATE_IP_ADDRESS]->(ip)
            MERGE (subnet:AWSEC2Subnet {id: 'subnet-ip-targets'})
            SET subnet.vpc_id = 'vpc-12345678'
            MERGE (eni)-[:PART_OF_SUBNET]->(subnet)
            """,
            region=TEST_REGION,
            ip=ip,
            tag=TEST_UPDATE_TAG,
        )

    # Act: Phase 2 - sync IP target matchlinks
    sync_load_balancer_v2_expose(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - Relationships (AWSLoadBalancerV2)-[EXPOSE]->(AWSEC2PrivateIp)
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSEC2PrivateIp",
        "id",
        "EXPOSE",
        rel_direction_right=True,
    ) == {
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "10.0.0.50"),
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "10.0.0.51"),
    }

    # Assert - Instance EXPOSE rels from Phase 1 still exist
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSEC2Instance",
        "instanceid",
        "EXPOSE",
        rel_direction_right=True,
    ) == {
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "i-1234567890abcdef0"),
        ("test-alb-1234567890.us-east-1.elb.amazonaws.com", "i-0987654321fedcba0"),
    }


@patch.object(
    cartography.intel.aws.ec2.load_balancer_v2s,
    "get_loadbalancer_v2_data",
    return_value=GET_LOAD_BALANCER_V2_DATA,
)
def test_nacl_protects_lb_analysis(mock_get_loadbalancer_v2_data, neo4j_session):
    """
    Test that the aws_lb_nacl_direct analysis job creates PROTECTS rels from NACLs to LBs.
    """
    # Arrange: sync LBs (creates LB nodes with SUBNET rels)
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _create_test_subnets_security_groups_and_instances(neo4j_session)
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Create a NACL attached to subnet-11111111
    neo4j_session.run(
        "MERGE (nacl:AWSEC2NetworkAcl{id: 'acl-11111111'}) SET nacl.lastupdated = $tag",
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (nacl:AWSEC2NetworkAcl{id: 'acl-11111111'}), (s:AWSEC2Subnet{subnetid: 'subnet-11111111'}) "
        "MERGE (nacl)-[:PART_OF_SUBNET]->(s)",
    )

    # Act
    run_typed_analysis_job(
        AWS_LB_NACL_DIRECT,
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_rels(
        neo4j_session,
        "AWSEC2NetworkAcl",
        "id",
        "AWSLoadBalancerV2",
        "id",
        "PROTECTS",
        rel_direction_right=True,
    ) == {
        ("acl-11111111", "test-alb-1234567890.us-east-1.elb.amazonaws.com"),
    }


@patch.object(
    cartography.intel.aws.ec2.load_balancer_v2s,
    "get_loadbalancer_v2_data",
    return_value=GET_LOAD_BALANCER_V2_DATA,
)
def test_lb_expose_container_analysis(mock_get_loadbalancer_v2_data, neo4j_session):
    """
    Test that the aws_lb_container_exposure analysis job creates EXPOSE rels from LBs to ECS containers.
    """
    # Arrange: sync LBs to get the internet-facing ALB with RESOURCE rel to AWSAccount
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _create_test_subnets_security_groups_and_instances(neo4j_session)
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # The job gates on lb.exposed_internet (computed by AWS_EC2_ASSET_EXPOSURE_LOAD_BALANCER_V2 in
    # a full sync); set it directly here.
    lb_id = "test-alb-1234567890.us-east-1.elb.amazonaws.com"
    neo4j_session.run(
        "MATCH (lb:AWSLoadBalancerV2{id: $lb_id}) SET lb.exposed_internet = true",
        lb_id=lb_id,
    )

    # Manually create the full traversal chain:
    # LB -[:EXPOSE]-> AWSEC2PrivateIp <-[:PRIVATE_IP_ADDRESS]- AWSNetworkInterface
    #   <-[:NETWORK_INTERFACE]- AWSECSTask -[:HAS_CONTAINER]-> AWSECSContainer
    # The private IP carries a public_ip: the edge must still be created (the old
    # `ip.public_ip IS NULL` filter was dropped so the edge covers direct-public-IP Fargate tasks).
    neo4j_session.run(
        "MERGE (ip:AWSEC2PrivateIp{id: '10.0.0.50'}) SET ip.lastupdated = $tag, ip.public_ip = '52.1.2.3'",
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (lb:AWSLoadBalancerV2{id: $lb_id}), (ip:AWSEC2PrivateIp{id: '10.0.0.50'}) "
        "MERGE (lb)-[:EXPOSE]->(ip)",
        lb_id=lb_id,
    )
    neo4j_session.run(
        "MERGE (ni:AWSNetworkInterface{id: 'eni-test123'}) SET ni.lastupdated = $tag",
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (ni:AWSNetworkInterface{id: 'eni-test123'}), (ip:AWSEC2PrivateIp{id: '10.0.0.50'}) "
        "MERGE (ni)-[:PRIVATE_IP_ADDRESS]->(ip)",
    )
    neo4j_session.run(
        "MERGE (task:AWSECSTask{id: 'arn:aws:ecs:us-east-1:000000000000:task/cluster/task1'}) "
        "SET task.lastupdated = $tag",
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (task:AWSECSTask{id: 'arn:aws:ecs:us-east-1:000000000000:task/cluster/task1'}), "
        "(ni:AWSNetworkInterface{id: 'eni-test123'}) "
        "MERGE (task)-[:NETWORK_INTERFACE]->(ni)",
    )
    neo4j_session.run(
        "MERGE (c:AWSECSContainer{id: 'arn:aws:ecs:us-east-1:000000000000:container/cluster/task1/web'}) "
        "SET c.lastupdated = $tag, c.name = 'web'",
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (task:AWSECSTask{id: 'arn:aws:ecs:us-east-1:000000000000:task/cluster/task1'}), "
        "(c:AWSECSContainer{id: 'arn:aws:ecs:us-east-1:000000000000:container/cluster/task1/web'}) "
        "MERGE (task)-[:HAS_CONTAINER]->(c)",
    )

    # Act (the job is unscoped: it runs in the cross-account analysis phase with no AWS_ID)
    run_typed_analysis_job(
        AWS_LB_CONTAINER_EXPOSURE,
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    # Assert
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSECSContainer",
        "id",
        "EXPOSE",
        rel_direction_right=True,
    ) == {
        (
            lb_id,
            "arn:aws:ecs:us-east-1:000000000000:container/cluster/task1/web",
        ),
    }


def test_migrate_legacy_loadbalancerv2_labels_repairs_partial_state(
    neo4j_session,
):
    # Arrange
    other_account_id = "111111111111"
    record = neo4j_session.run(
        """
        CREATE (account:AWSAccount{id: $account_id})
        CREATE (other:AWSAccount{id: $other_account_id})
        CREATE (lb:LoadBalancerV2:LoadBalancer{id: 'legacy-v2'})
        CREATE (other_lb:LoadBalancerV2{id: 'other-legacy-v2'})
        CREATE (listener:AWSELBV2Listener{id: 'legacy-v2-listener'})
        CREATE (account)-[:RESOURCE]->(lb)
        CREATE (other)-[:RESOURCE]->(other_lb)
        CREATE (lb)-[:ELBV2_LISTENER]->(listener)
        RETURN elementId(lb) AS element_id
        """,
        account_id=TEST_ACCOUNT_ID,
        other_account_id=other_account_id,
    ).single()
    original_element_id = record["element_id"]

    # Act
    _migrate_legacy_loadbalancerv2_labels(neo4j_session, TEST_ACCOUNT_ID)
    _migrate_legacy_loadbalancerv2_labels(neo4j_session, TEST_ACCOUNT_ID)

    # Assert
    migrated = neo4j_session.run(
        """
        MATCH (:AWSAccount{id: $account_id})-[:RESOURCE]->(lb{id: 'legacy-v2'})
        RETURN elementId(lb) AS element_id,
               lb:AWSLoadBalancerV2 AS has_aws_label,
               lb:LoadBalancer AS has_semantic_label,
               lb:LoadBalancerV2 AS has_legacy_label,
               count { (lb)-[:ELBV2_LISTENER]->(:AWSELBV2Listener) } AS listener_count
        """,
        account_id=TEST_ACCOUNT_ID,
    ).single()
    assert migrated["element_id"] == original_element_id
    assert migrated["has_aws_label"] is True
    assert migrated["has_semantic_label"] is True
    assert migrated["has_legacy_label"] is True
    assert migrated["listener_count"] == 1

    other_migrated = neo4j_session.run(
        """
        MATCH (:AWSAccount{id: $account_id})-[:RESOURCE]->(lb{id: 'other-legacy-v2'})
        RETURN lb:AWSLoadBalancerV2 AS has_aws_label,
               lb:LoadBalancer AS has_semantic_label
        """,
        account_id=other_account_id,
    ).single()
    assert other_migrated["has_aws_label"] is False
    assert other_migrated["has_semantic_label"] is False


def _region_elbv2_session(
    target_groups=REGION_TARGET_GROUPS,
    deny_target_groups=False,
) -> MagicMock:
    """boto3 session whose ELBv2 client filters DescribeTargetGroups like AWS."""

    def _describe_target_groups(**kwargs):
        if deny_target_groups:
            raise ClientError(
                {"Error": {"Code": "AccessDenied", "Message": "denied"}},
                "DescribeTargetGroups",
            )
        lb_arn = kwargs.get("LoadBalancerArn")
        groups = [
            tg
            for tg in target_groups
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
    client.get_paginator.side_effect = _paginator
    client.describe_target_health.side_effect = lambda TargetGroupArn: {
        "TargetHealthDescriptions": deepcopy(REGION_TARGET_HEALTH[TargetGroupArn])
    }
    session = MagicMock()
    session.client.return_value = client
    return session


def test_sync_load_balancer_v2s_ingests_unattached_target_groups(neo4j_session):
    """
    A target group that no load balancer uses is still an AWSELBV2TargetGroup node.
    """
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    boto3_session = _region_elbv2_session()

    # Act
    sync_load_balancer_v2s(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - every target group in the region exists, attached or not
    assert check_nodes(
        neo4j_session,
        "AWSELBV2TargetGroup",
        ["id", "name", "region"],
    ) == {
        (REGION_ATTACHED_TG_ARN, "attached", TEST_REGION),
        (REGION_SHARED_TG_ARN, "shared", TEST_REGION),
        (REGION_UNATTACHED_TG_ARN, "unattached", TEST_REGION),
    }
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSELBV2TargetGroup",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, REGION_ATTACHED_TG_ARN),
        (TEST_ACCOUNT_ID, REGION_SHARED_TG_ARN),
        (TEST_ACCOUNT_ID, REGION_UNATTACHED_TG_ARN),
    }
    # Assert - a shared target group links to both load balancers, an unattached one to none
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSELBV2TargetGroup",
        "id",
        "ELBV2_TARGET_GROUP",
        rel_direction_right=True,
    ) == {
        (REGION_LB_DNS_NAME, REGION_ATTACHED_TG_ARN),
        (REGION_LB_DNS_NAME, REGION_SHARED_TG_ARN),
        (REGION_SECOND_LB_DNS_NAME, REGION_SHARED_TG_ARN),
    }

    # Act - a later sync where AWS no longer returns the unattached target group
    next_tag = TEST_UPDATE_TAG + 1
    sync_load_balancer_v2s(
        neo4j_session,
        _region_elbv2_session(
            [tg for tg in REGION_TARGET_GROUPS if tg["LoadBalancerArns"]],
        ),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        next_tag,
        {"UPDATE_TAG": next_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - cleanup removes it and keeps the attached target groups
    assert check_nodes(neo4j_session, "AWSELBV2TargetGroup", ["id"]) == {
        (REGION_ATTACHED_TG_ARN,),
        (REGION_SHARED_TG_ARN,),
    }


def test_sync_load_balancer_v2s_keeps_target_groups_when_listing_is_denied(
    neo4j_session,
):
    """
    A denied DescribeTargetGroups keeps the last-known-good target groups.
    """
    # Arrange - a complete first sync
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    sync_load_balancer_v2s(
        neo4j_session,
        _region_elbv2_session(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Act - a later sync where the region denies DescribeTargetGroups
    next_tag = TEST_UPDATE_TAG + 1
    sync_load_balancer_v2s(
        neo4j_session,
        _region_elbv2_session(deny_target_groups=True),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        next_tag,
        {"UPDATE_TAG": next_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - the load balancers still sync
    assert check_nodes(
        neo4j_session,
        "AWSLoadBalancerV2",
        ["id", "lastupdated"],
    ) == {
        (REGION_LB_DNS_NAME, next_tag),
        (REGION_SECOND_LB_DNS_NAME, next_tag),
    }
    # Assert - cleanup keeps every target group and its load balancer edges
    assert check_nodes(neo4j_session, "AWSELBV2TargetGroup", ["id"]) == {
        (REGION_ATTACHED_TG_ARN,),
        (REGION_SHARED_TG_ARN,),
        (REGION_UNATTACHED_TG_ARN,),
    }
    assert check_rels(
        neo4j_session,
        "AWSLoadBalancerV2",
        "id",
        "AWSELBV2TargetGroup",
        "id",
        "ELBV2_TARGET_GROUP",
        rel_direction_right=True,
    ) == {
        (REGION_LB_DNS_NAME, REGION_ATTACHED_TG_ARN),
        (REGION_LB_DNS_NAME, REGION_SHARED_TG_ARN),
        (REGION_SECOND_LB_DNS_NAME, REGION_SHARED_TG_ARN),
    }
