from unittest.mock import MagicMock
from unittest.mock import patch

from cartography.intel.aws.ec2 import auto_scaling_groups
from cartography.intel.aws.ec2 import instances
from cartography.intel.aws.ec2 import subnets
from cartography.intel.aws.ec2.auto_scaling_groups import sync_ec2_auto_scaling_groups
from cartography.intel.aws.ec2.instances import sync_ec2_instances
from cartography.intel.aws.ec2.subnets import sync_subnets
from tests.data.aws.ec2.auto_scaling_groups import GET_AUTO_SCALING_GROUPS
from tests.data.aws.ec2.auto_scaling_groups import GET_LAUNCH_CONFIGURATIONS
from tests.data.aws.ec2.instances import DESCRIBE_INSTANCES
from tests.data.aws.ec2.subnets import DESCRIBE_SUBNETS
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789


def test_transform_auto_scaling_group_uses_aws_launch_template_fields():
    transformed = auto_scaling_groups.transform_auto_scaling_groups(
        [
            {
                "AutoScalingGroupARN": "arn:aws:autoscaling:us-east-1:123:group/test",
                "LaunchTemplate": {
                    "LaunchTemplateName": "template-name",
                    "LaunchTemplateId": "lt-123",
                    "Version": "7",
                },
            }
        ]
    )

    assert transformed[0]["LaunchTemplateName"] == "template-name"
    assert transformed[0]["LaunchTemplateId"] == "lt-123"
    assert transformed[0]["LaunchTemplateVersion"] == "7"


@patch.object(
    auto_scaling_groups,
    "get_ec2_auto_scaling_groups",
    return_value=GET_AUTO_SCALING_GROUPS,
)
@patch.object(
    auto_scaling_groups,
    "get_launch_configurations",
    return_value=GET_LAUNCH_CONFIGURATIONS,
)
@patch.object(
    instances,
    "get_ec2_instances",
    return_value=DESCRIBE_INSTANCES["Reservations"],
)
def test_sync_ec2_auto_scaling_groups(
    mock_get_instances,
    mock_get_launch_configs,
    mock_get_asgs,
    neo4j_session,
):
    """
    Ensure that auto scaling groups actually get loaded and have their key fields
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    # Ensure there are instances in the graph
    instances.sync_ec2_instances(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Act
    sync_ec2_auto_scaling_groups(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSAutoScalingGroup", ["arn", "name"]) == {
        (
            GET_AUTO_SCALING_GROUPS[0]["AutoScalingGroupARN"],
            GET_AUTO_SCALING_GROUPS[0]["AutoScalingGroupName"],
        ),
        (
            GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"],
            GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupName"],
        ),
    }

    assert check_nodes(
        neo4j_session, "AWSLaunchConfiguration", ["id", "arn", "name"]
    ) == {
        (
            GET_LAUNCH_CONFIGURATIONS[0]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[0]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[0]["LaunchConfigurationName"],
        ),
        (
            GET_LAUNCH_CONFIGURATIONS[1]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[1]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[1]["LaunchConfigurationName"],
        ),
        (
            GET_LAUNCH_CONFIGURATIONS[2]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[2]["LaunchConfigurationARN"],
            GET_LAUNCH_CONFIGURATIONS[2]["LaunchConfigurationName"],
        ),
    }

    assert check_rels(
        neo4j_session,
        node_1_label="AWSAutoScalingGroup",
        node_1_attr="id",
        node_2_label="AWSAccount",
        node_2_attr="id",
        rel_label="RESOURCE",
        rel_direction_right=False,
    ) == {
        (GET_AUTO_SCALING_GROUPS[0]["AutoScalingGroupARN"], TEST_ACCOUNT_ID),
        (GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"], TEST_ACCOUNT_ID),
    }

    assert check_rels(
        neo4j_session,
        node_1_label="AWSAutoScalingGroup",
        node_1_attr="id",
        node_2_label="AWSLaunchConfiguration",
        node_2_attr="name",
        rel_label="HAS_LAUNCH_CONFIG",
        rel_direction_right=True,
    ) == {
        (
            GET_AUTO_SCALING_GROUPS[0]["AutoScalingGroupARN"],
            GET_LAUNCH_CONFIGURATIONS[0]["LaunchConfigurationName"],
        ),
    }

    assert check_rels(
        neo4j_session,
        node_1_label="AWSAutoScalingGroup",
        node_1_attr="id",
        node_2_label="AWSEC2Instance",
        node_2_attr="id",
        rel_label="MEMBER_AUTO_SCALE_GROUP",
        rel_direction_right=False,
    ) == {
        (GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"], "i-01"),
        (GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"], "i-02"),
        (GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"], "i-03"),
        (GET_AUTO_SCALING_GROUPS[1]["AutoScalingGroupARN"], "i-04"),
    }


def _asg_links(neo4j_session):
    members = check_rels(
        neo4j_session,
        "AWSEC2Instance",
        "id",
        "AWSAutoScalingGroup",
        "name",
        "MEMBER_AUTO_SCALE_GROUP",
    )
    subnets = check_rels(
        neo4j_session,
        "AWSAutoScalingGroup",
        "name",
        "AWSEC2Subnet",
        "id",
        "VPC_IDENTIFIER",
    )
    return members, subnets


@patch.object(
    auto_scaling_groups,
    "get_ec2_auto_scaling_groups",
    return_value=GET_AUTO_SCALING_GROUPS,
)
@patch.object(
    auto_scaling_groups,
    "get_launch_configurations",
    return_value=GET_LAUNCH_CONFIGURATIONS,
)
@patch.object(subnets, "get_subnet_data", return_value=DESCRIBE_SUBNETS)
@patch.object(
    instances,
    "get_ec2_instances",
    return_value=DESCRIBE_INSTANCES["Reservations"],
)
def test_asg_links_survive_instance_and_subnet_cleanup_until_asg_sync(
    mock_get_instances,
    mock_get_subnets,
    mock_get_launch_configs,
    mock_get_asgs,
    neo4j_session,
):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    boto3_session = MagicMock()
    first_tag = TEST_UPDATE_TAG + 1
    second_tag = TEST_UPDATE_TAG + 2
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, first_tag)
    for sync in (sync_ec2_instances, sync_subnets, sync_ec2_auto_scaling_groups):
        sync(
            neo4j_session,
            boto3_session,
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            first_tag,
            {"UPDATE_TAG": first_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )
    links_after_first_sync = _asg_links(neo4j_session)
    assert links_after_first_sync == (
        {
            ("i-01", "example-asg-2"),
            ("i-02", "example-asg-2"),
            ("i-03", "example-asg-2"),
            ("i-04", "example-asg-2"),
        },
        {
            ("example-asg-1", "subnet-0773409557644dca4"),
            ("example-asg-1", "subnet-020b2f3928f190ce8"),
            ("example-asg-2", "subnet-0773409557644dca4"),
            ("example-asg-2", "subnet-020b2f3928f190ce8"),
        },
    )

    # The next run reaches the instance and subnet syncs well before the ASG sync.
    for sync in (sync_ec2_instances, sync_subnets):
        sync(
            neo4j_session,
            boto3_session,
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            second_tag,
            {"UPDATE_TAG": second_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )
    assert _asg_links(neo4j_session) == links_after_first_sync

    # The ASG sync owns the links, so it is the one that drops an instance that left.
    mock_get_asgs.return_value = [
        GET_AUTO_SCALING_GROUPS[0],
        {
            **GET_AUTO_SCALING_GROUPS[1],
            "Instances": GET_AUTO_SCALING_GROUPS[1]["Instances"][:3],
        },
    ]
    sync_ec2_auto_scaling_groups(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        second_tag,
        {"UPDATE_TAG": second_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )
    members, subnet_links = _asg_links(neo4j_session)
    assert members == links_after_first_sync[0] - {("i-04", "example-asg-2")}
    assert subnet_links == links_after_first_sync[1]
