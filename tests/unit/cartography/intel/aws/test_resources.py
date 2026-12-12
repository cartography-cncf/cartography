from cartography.intel.aws import AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP_DEPS
from cartography.intel.aws import AWS_EC2_ASSET_EXPOSURE_INSTANCE_DEPS
from cartography.intel.aws import AWS_EC2_IAM_INSTANCE_PROFILE_DEPS
from cartography.intel.aws import AWS_LAMBDA_ECR_DEPS
from cartography.intel.aws import AWS_LB_NACL_DIRECT_DEPS
from cartography.intel.aws.resources import RESOURCE_FUNCTIONS


def test_ip_targets_resolve_after_ecs_and_network_interfaces():
    # Arrange
    resource_order = list(RESOURCE_FUNCTIONS)

    # Act
    last_resource = resource_order[-1]

    # Assert
    assert last_resource == "ec2:load_balancer_v2:expose"
    assert resource_order[-2] == "ecs"
    assert resource_order.index("ec2:network_interface") < resource_order.index(
        last_resource
    )
    assert resource_order.index("ec2:instance") < resource_order.index("ecs")
    assert resource_order.index("ec2:load_balancer_v2") < resource_order.index("ecs")


def test_cloudfront_syncs_before_route53():
    # route53 creates DNS_POINTS_TO edges to AWSCloudFrontDistribution by matching
    # domain_name against nodes that already exist, so a first scan run in dict order
    # produces no CloudFront edges if cloudfront has not synced yet. cloudfront in turn
    # needs s3, lambda_function, iam and ec2:load_balancer_v2 for its own edges.
    resource_order = list(RESOURCE_FUNCTIONS)

    assert resource_order.index("cloudfront") < resource_order.index("route53")
    # cloudfront's outgoing edges target these nodes, so each must already exist.
    for producer in ("s3", "lambda_function", "acm:certificate"):
        assert resource_order.index(producer) < resource_order.index("cloudfront")
    # acm links certificates to listeners, so it needs ELBv2 first.
    assert resource_order.index("ec2:load_balancer_v2") < resource_order.index(
        "acm:certificate",
    )


def test_analysis_producers_sync_close_to_their_analysis_jobs():
    # Arrange
    resource_order = list(RESOURCE_FUNCTIONS)

    # Act
    analysis_tail = resource_order[-4:]

    # Assert
    assert analysis_tail == [
        "ec2:autoscalinggroup",
        "ec2:keypair",
        "ecs",
        "ec2:load_balancer_v2:expose",
    ]
    assert resource_order.index("eks") + 1 == resource_order.index("guardduty")


def test_analysis_dependency_sets_include_all_required_producers():
    # Arrange
    expected_dependencies = {
        "instance_profile": {"iam", "iaminstanceprofiles", "ec2:instance"},
        "lambda_ecr": {"ecr", "lambda_function"},
        "lb_nacl": {
            "ec2:network_acls",
            "ec2:load_balancer_v2",
            "ec2:subnet",
        },
    }

    # Act
    actual_dependencies = {
        "instance_profile": AWS_EC2_IAM_INSTANCE_PROFILE_DEPS,
        "lambda_ecr": AWS_LAMBDA_ECR_DEPS,
        "lb_nacl": AWS_LB_NACL_DIRECT_DEPS,
    }

    # Assert
    assert actual_dependencies == expected_dependencies
    assert "ec2:autoscalinggroup" in AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP_DEPS


def test_instance_exposure_requires_ip_target_producers():
    # Arrange
    ip_target_producers = {"ec2:network_interface", "ec2:load_balancer_v2:expose"}

    # Act
    instance_dependencies = AWS_EC2_ASSET_EXPOSURE_INSTANCE_DEPS
    auto_scaling_group_dependencies = AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP_DEPS

    # Assert
    assert ip_target_producers <= instance_dependencies
    assert instance_dependencies <= auto_scaling_group_dependencies
