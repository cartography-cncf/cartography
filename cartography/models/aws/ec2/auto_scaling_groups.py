from dataclasses import dataclass

from cartography.models.aws.extra_labels import LEGACY_AUTO_SCALING_GROUP
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class AutoScalingGroupNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "AutoScalingGroupARN",
        description="The ARN of the Auto Scaling Group (same as arn)",
    )
    arn: PropertyRef = PropertyRef(
        "AutoScalingGroupARN", description="The ARN of the Auto Scaling Group"
    )
    capacityrebalance: PropertyRef = PropertyRef(
        "CapacityRebalance",
        description="Indicates whether Capacity Rebalancing is enabled.",
    )
    createdtime: PropertyRef = PropertyRef(
        "CreatedTime", description="The date and time the group was created."
    )
    defaultcooldown: PropertyRef = PropertyRef(
        "DefaultCooldown",
        description="The duration of the default cooldown period, in seconds.",
    )
    desiredcapacity: PropertyRef = PropertyRef(
        "DesiredCapacity", description="The desired size of the group."
    )
    healthcheckgraceperiod: PropertyRef = PropertyRef(
        "HealthCheckGracePeriod",
        description="The amount of time, in seconds, that Amazon EC2 Auto Scaling waits before checking the health status of an EC2 instance that has come into service.",
    )
    healthchecktype: PropertyRef = PropertyRef(
        "HealthCheckType", description="The service to use for the health checks."
    )
    launchconfigurationname: PropertyRef = PropertyRef(
        "LaunchConfigurationName",
        description="The name of the associated launch configuration.",
    )
    launchtemplatename: PropertyRef = PropertyRef(
        "LaunchTemplateName", description="The name of the launch template."
    )
    launchtemplateid: PropertyRef = PropertyRef(
        "LaunchTemplateId", description="The ID of the launch template."
    )
    launchtemplateversion: PropertyRef = PropertyRef(
        "LaunchTemplateVersion",
        description="The version number of the launch template.",
    )
    maxinstancelifetime: PropertyRef = PropertyRef(
        "MaxInstanceLifetime",
        description="The maximum amount of time, in seconds, that an instance can be in service.",
    )
    maxsize: PropertyRef = PropertyRef(
        "MaxSize", description="The maximum size of the group."
    )
    minsize: PropertyRef = PropertyRef(
        "MinSize", description="The minimum size of the group."
    )
    name: PropertyRef = PropertyRef(
        "AutoScalingGroupName", description="The name of the Auto Scaling group"
    )
    newinstancesprotectedfromscalein: PropertyRef = PropertyRef(
        "NewInstancesProtectedFromScaleIn",
        description="Indicates whether newly launched instances are protected from termination by Amazon EC2 Auto Scaling when scaling in.",
    )
    region: PropertyRef = PropertyRef(
        "Region",
        set_in_kwargs=True,
        description="The region of the auto scaling group.",
    )
    status: PropertyRef = PropertyRef(
        "Status",
        description="The current state of the group when the DeleteAutoScalingGroup operation is in progress.",
    )
    exposed_internet: PropertyRef = PropertyRef(
        "exposed_internet",
        set_by_analysis=True,
        extra_index=True,
        description="`True` when at least one member EC2 instance is exposed. `False` otherwise.",
    )  # Populated by the AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP analysis job.
    exposed_internet_type: PropertyRef = PropertyRef(
        "exposed_internet_type",
        set_by_analysis=True,
        extra_index=True,
        description="The paths by which member instances are exposed, inherited from them.",
    )  # Populated by the AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP analysis job.
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


# AWSAutoScalingGroup
@dataclass(frozen=True)
class AutoScalingGroupToAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AutoScalingGroupToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AutoScalingGroupToAWSAccountRelRelProperties = (
        AutoScalingGroupToAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class AutoScalingGroupToLaunchTemplateRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AutoScalingGroupToLaunchTemplateRel(CartographyRelSchema):
    target_node_label: str = "AWSLaunchTemplate"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("LaunchTemplateId")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_LAUNCH_TEMPLATE"
    properties: AutoScalingGroupToLaunchTemplateRelRelProperties = (
        AutoScalingGroupToLaunchTemplateRelRelProperties()
    )


@dataclass(frozen=True)
class AutoScalingGroupToLaunchConfigurationRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AutoScalingGroupToLaunchConfigurationRel(CartographyRelSchema):
    target_node_label: str = "AWSLaunchConfiguration"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"name": PropertyRef("LaunchConfigurationName")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_LAUNCH_CONFIG"
    properties: AutoScalingGroupToLaunchConfigurationRelRelProperties = (
        AutoScalingGroupToLaunchConfigurationRelRelProperties()
    )


@dataclass(frozen=True)
class AutoScalingGroupToEC2InstanceRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AutoScalingGroupToEC2InstanceRel(CartographyRelSchema):
    target_node_label: str = "AWSEC2Instance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("InstanceIds", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER_AUTO_SCALE_GROUP"
    properties: AutoScalingGroupToEC2InstanceRelRelProperties = (
        AutoScalingGroupToEC2InstanceRelRelProperties()
    )


@dataclass(frozen=True)
class AutoScalingGroupToEC2SubnetRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AutoScalingGroupToEC2SubnetRel(CartographyRelSchema):
    target_node_label: str = "AWSEC2Subnet"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("SubnetIds", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "VPC_IDENTIFIER"
    properties: AutoScalingGroupToEC2SubnetRelRelProperties = (
        AutoScalingGroupToEC2SubnetRelRelProperties()
    )


@dataclass(frozen=True)
class AutoScalingGroupSchema(CartographyNodeSchema):
    """Representation of an AWS [Auto Scaling Group Resource](https://docs.aws.amazon.com/autoscaling/ec2/userguide/AWSAutoScalingGroup.html)."""

    label: str = "AWSAutoScalingGroup"
    # DEPRECATED: legacy AutoScalingGroup node label will be removed in v1.0.0.
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([LEGACY_AUTO_SCALING_GROUP])
    properties: AutoScalingGroupNodeProperties = AutoScalingGroupNodeProperties()
    sub_resource_relationship: AutoScalingGroupToAWSAccountRel = (
        AutoScalingGroupToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AutoScalingGroupToLaunchTemplateRel(),
            AutoScalingGroupToLaunchConfigurationRel(),
            AutoScalingGroupToEC2InstanceRel(),
            AutoScalingGroupToEC2SubnetRel(),
        ],
    )
