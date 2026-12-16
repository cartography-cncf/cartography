import logging
from typing import Any

import boto3
import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.aws.util.botocore_config import get_botocore_config
from cartography.models.aws.ec2.auto_scaling_groups import AutoScalingGroupSchema
from cartography.models.aws.ec2.launch_configurations import LaunchConfigurationSchema
from cartography.util import aws_handle_regions
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
@aws_handle_regions
def get_ec2_auto_scaling_groups(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict]:
    client = create_boto3_client(
        boto3_session,
        "autoscaling",
        region_name=region,
        config=get_botocore_config(),
    )
    paginator = client.get_paginator("describe_auto_scaling_groups")
    asgs: list[dict] = []
    for page in paginator.paginate():
        asgs.extend(page["AutoScalingGroups"])
    return asgs


@timeit
@aws_handle_regions
def get_launch_configurations(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict]:
    client = create_boto3_client(
        boto3_session,
        "autoscaling",
        region_name=region,
        config=get_botocore_config(),
    )
    paginator = client.get_paginator("describe_launch_configurations")
    lcs: list[dict] = []
    for page in paginator.paginate():
        lcs.extend(page["LaunchConfigurations"])
    return lcs


def transform_launch_configurations(
    configurations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    transformed_configurations = []
    for config in configurations:
        transformed_configurations.append(
            {
                "AssociatePublicIpAddress": config.get("AssociatePublicIpAddress"),
                "LaunchConfigurationARN": config.get("LaunchConfigurationARN"),
                "LaunchConfigurationName": config.get("LaunchConfigurationName"),
                "CreatedTime": config.get("CreatedTime"),
                "ImageId": config.get("ImageId"),
                "KeyName": config.get("KeyName"),
                "SecurityGroups": config.get("SecurityGroups"),
                "InstanceType": config.get("InstanceType"),
                "KernelId": config.get("KernelId"),
                "RamdiskId": config.get("RamdiskId"),
                "InstanceMonitoring": config.get("InstanceMonitoring", {}).get(
                    "Enabled",
                ),
                "SpotPrice": config.get("SpotPrice"),
                "IamInstanceProfile": config.get("IamInstanceProfile"),
                "EbsOptimized": config.get("EbsOptimized"),
                "PlacementTenancy": config.get("PlacementTenancy"),
            },
        )
    return transformed_configurations


def transform_auto_scaling_groups(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    transformed_groups = []
    for group in groups:
        vpc_zone_identifier = group.get("VPCZoneIdentifier")
        transformed_groups.append(
            {
                "AutoScalingGroupARN": group["AutoScalingGroupARN"],
                "CapacityRebalance": group.get("CapacityRebalance"),
                "CreatedTime": str(group.get("CreatedTime")),
                "DefaultCooldown": group.get("DefaultCooldown"),
                "DesiredCapacity": group.get("DesiredCapacity"),
                "HealthCheckGracePeriod": group.get("HealthCheckGracePeriod"),
                "HealthCheckType": group.get("HealthCheckType"),
                "LaunchConfigurationName": group.get("LaunchConfigurationName"),
                "LaunchTemplateName": group.get("LaunchTemplate", {}).get(
                    "LaunchTemplateName",
                ),
                "LaunchTemplateId": group.get("LaunchTemplate", {}).get(
                    "LaunchTemplateId",
                ),
                "LaunchTemplateVersion": group.get("LaunchTemplate", {}).get("Version"),
                "MaxInstanceLifetime": group.get("MaxInstanceLifetime"),
                "MaxSize": group.get("MaxSize"),
                "MinSize": group.get("MinSize"),
                "AutoScalingGroupName": group.get("AutoScalingGroupName"),
                "NewInstancesProtectedFromScaleIn": group.get(
                    "NewInstancesProtectedFromScaleIn",
                ),
                "Status": group.get("Status"),
                "InstanceIds": [
                    instance["InstanceId"] for instance in group.get("Instances", [])
                ],
                "SubnetIds": (
                    vpc_zone_identifier.split(",") if vpc_zone_identifier else []
                ),
            },
        )
    return transformed_groups


@timeit
def load_launch_configurations(
    neo4j_session: neo4j.Session,
    data: list[dict],
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        LaunchConfigurationSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=update_tag,
    )


@timeit
def load_auto_scaling_groups(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AutoScalingGroupSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    logger.debug("Running EC2 instance cleanup")
    GraphJob.from_node_schema(AutoScalingGroupSchema(), common_job_parameters).run(
        neo4j_session,
    )
    GraphJob.from_node_schema(LaunchConfigurationSchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def sync_ec2_auto_scaling_groups(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    for region in regions:
        logger.debug(
            "Syncing auto scaling groups for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        lc_data = get_launch_configurations(boto3_session, region)
        asg_data = get_ec2_auto_scaling_groups(boto3_session, region)
        lc_transformed = transform_launch_configurations(lc_data)
        asg_transformed = transform_auto_scaling_groups(asg_data)
        load_launch_configurations(
            neo4j_session,
            lc_transformed,
            region,
            current_aws_account_id,
            update_tag,
        )
        load_auto_scaling_groups(
            neo4j_session,
            asg_transformed,
            region,
            current_aws_account_id,
            update_tag,
        )
    cleanup(neo4j_session, common_job_parameters)
