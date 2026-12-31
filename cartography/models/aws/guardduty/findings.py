from dataclasses import dataclass

from cartography.models.aws.extra_labels import LEGACY_GUARD_DUTY_FINDING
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
from cartography.models.extra_labels import RISK
from cartography.models.ontology.labels import SECURITY_ISSUE


@dataclass(frozen=True)
class GuardDutyFindingNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Unique identifier for this `AWSGuardDutyFinding` node."
    )
    arn: PropertyRef = PropertyRef(
        "arn",
        extra_index=True,
        description="Amazon Resource Name (ARN) of this `AWSGuardDutyFinding` node.",
    )
    title: PropertyRef = PropertyRef(
        "title", description="Human-readable title of the GuardDuty finding."
    )
    description: PropertyRef = PropertyRef(
        "description", description="Description of this `AWSGuardDutyFinding` node."
    )
    type: PropertyRef = PropertyRef(
        "type", description="Type of this `AWSGuardDutyFinding` node."
    )
    severity: PropertyRef = PropertyRef(
        "severity",
        extra_index=True,
        description="GuardDuty finding severity on its numeric severity scale.",
    )
    # Normalized Low/Medium/High/Critical label derived from the numeric severity,
    # feeding the SecurityIssue ontology severity for cross-provider comparison.
    severity_label: PropertyRef = PropertyRef(
        "severity_label",
        description="Normalized severity label derived from the numeric severity.",
    )
    confidence: PropertyRef = PropertyRef(
        "confidence",
        description="Confidence score assigned to the GuardDuty finding.",
    )
    createdat: PropertyRef = PropertyRef(
        "createdat",
        description="Timestamp when GuardDuty created the finding.",
    )
    updatedat: PropertyRef = PropertyRef(
        "updatedat",
        description="Timestamp when GuardDuty last updated the finding.",
    )
    eventfirstseen: PropertyRef = PropertyRef(
        "eventfirstseen",
        description="Timestamp when the activity that produced the finding was first observed.",
    )
    eventlastseen: PropertyRef = PropertyRef(
        "eventlastseen",
        description="Timestamp when the activity that produced the finding was last observed.",
    )
    accountid: PropertyRef = PropertyRef(
        "accountid",
        description="Identifier of the account linked to this `AWSGuardDutyFinding` node.",
    )
    region: PropertyRef = PropertyRef(
        "region", description="AWS Region containing this `AWSGuardDutyFinding` node."
    )
    detectorid: PropertyRef = PropertyRef(
        "detectorid",
        description="Identifier of the detector linked to this `AWSGuardDutyFinding` node.",
    )
    resource_type: PropertyRef = PropertyRef(
        "resource_type",
        description="AWS resource type affected by the finding.",
    )
    resource_id: PropertyRef = PropertyRef(
        "resource_id",
        description="Identifier of the resource linked to this `AWSGuardDutyFinding` node.",
    )
    eks_cluster_arn: PropertyRef = PropertyRef(
        "eks_cluster_arn",
        extra_index=True,
        description="ARN of the EKS cluster linked to this `AWSGuardDutyFinding` node.",
    )
    ecs_cluster_arn: PropertyRef = PropertyRef(
        "ecs_cluster_arn",
        extra_index=True,
        description="ARN of the ECS cluster linked to this `AWSGuardDutyFinding` node.",
    )
    access_key_id: PropertyRef = PropertyRef(
        "access_key_id",
        extra_index=True,
        description="Identifier of the access key linked to this `AWSGuardDutyFinding` node.",
    )
    principal_user_id: PropertyRef = PropertyRef(
        "principal_user_id",
        extra_index=True,
        description="Identifier of the principal user linked to this `AWSGuardDutyFinding` node.",
    )
    principal_role_id: PropertyRef = PropertyRef(
        "principal_role_id",
        extra_index=True,
        description="Identifier of the principal role linked to this `AWSGuardDutyFinding` node.",
    )
    archived: PropertyRef = PropertyRef(
        "archived",
        extra_index=True,
        description="Whether this `AWSGuardDutyFinding` node is archived.",
    )
    sample: PropertyRef = PropertyRef(
        "sample",
        description="Whether this `AWSGuardDutyFinding` node is a sample finding.",
    )
    # Service-level fields (apply to all action types)
    service_action_type: PropertyRef = PropertyRef(
        "service_action_type",
        description="GuardDuty action category associated with the finding.",
    )
    service_count: PropertyRef = PropertyRef(
        "service_count",
        description="Number of times GuardDuty observed the activity.",
    )
    service_resource_role: PropertyRef = PropertyRef(
        "service_resource_role",
        description="Role of the affected resource in the observed activity.",
    )
    # AwsApiCallAction fields (None for non-AWS_API_CALL findings)
    api_call_name: PropertyRef = PropertyRef(
        "api_call_name",
        description="Name of the API operation associated with the finding.",
    )
    api_call_service_name: PropertyRef = PropertyRef(
        "api_call_service_name",
        description="AWS service on which the API operation was invoked.",
    )
    api_call_caller_type: PropertyRef = PropertyRef(
        "api_call_caller_type",
        description="Identity category of the API caller.",
    )
    api_call_error_code: PropertyRef = PropertyRef(
        "api_call_error_code",
        description="Error code returned by the API operation, when present.",
    )
    api_call_remote_ip: PropertyRef = PropertyRef(
        "api_call_remote_ip",
        description="Remote IP address from which the API operation originated.",
    )
    api_call_remote_country: PropertyRef = PropertyRef(
        "api_call_remote_country",
        description="Country associated with the remote API caller.",
    )
    api_call_remote_city: PropertyRef = PropertyRef(
        "api_call_remote_city",
        description="City associated with the remote API caller.",
    )
    api_call_remote_org: PropertyRef = PropertyRef(
        "api_call_remote_org",
        description="Organization associated with the remote API caller.",
    )
    api_call_remote_asn: PropertyRef = PropertyRef(
        "api_call_remote_asn",
        description="Autonomous system number associated with the remote API caller.",
    )
    api_call_remote_asn_org: PropertyRef = PropertyRef(
        "api_call_remote_asn_org",
        description="Organization registered to the remote caller's autonomous system.",
    )
    api_call_remote_isp: PropertyRef = PropertyRef(
        "api_call_remote_isp",
        description="Internet service provider associated with the remote API caller.",
    )
    api_call_remote_lat: PropertyRef = PropertyRef(
        "api_call_remote_lat",
        description="Latitude associated with the remote API caller.",
    )
    api_call_remote_lon: PropertyRef = PropertyRef(
        "api_call_remote_lon",
        description="Longitude associated with the remote API caller.",
    )
    api_call_remote_account_id: PropertyRef = PropertyRef(
        "api_call_remote_account_id",
        extra_index=True,
        description="Identifier of the API call remote account linked to this `AWSGuardDutyFinding` node.",
    )
    api_call_remote_account_affiliated: PropertyRef = PropertyRef(
        "api_call_remote_account_affiliated",
        description="Whether the remote AWS account is affiliated with the affected account.",
    )
    associated_attack_sequence_arn: PropertyRef = PropertyRef(
        "associated_attack_sequence_arn",
        extra_index=True,
        description="ARN of the Extended Threat Detection attack sequence finding that this finding is a signal of.",
    )
    sequence_tactics: PropertyRef = PropertyRef(
        "sequence_tactics",
        description="MITRE ATT&CK tactics GuardDuty observed across an attack sequence. Set on attack sequence findings only.",
    )
    sequence_techniques: PropertyRef = PropertyRef(
        "sequence_techniques",
        description="MITRE ATT&CK techniques GuardDuty observed across an attack sequence. Set on attack sequence findings only.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: GuardDutyFindingToAWSAccountRelRelProperties = (
        GuardDutyFindingToAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToMemberAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


# RESOURCE points at the account that listed the finding, which for a delegated
# GuardDuty administrator includes its members' findings. MEMBER points at the
# account the finding is actually in, matching AWSInspectorFinding.
@dataclass(frozen=True)
class GuardDutyFindingToMemberAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("accountid")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER"
    properties: GuardDutyFindingToMemberAWSAccountRelRelProperties = (
        GuardDutyFindingToMemberAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToEC2InstanceRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToEC2InstanceRel(CartographyRelSchema):
    target_node_label: str = "AWSEC2Instance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_instance_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToEC2InstanceRelRelProperties = (
        GuardDutyFindingToEC2InstanceRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToGuardDutyDetectorRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToGuardDutyDetectorRel(CartographyRelSchema):
    target_node_label: str = "AWSGuardDutyDetector"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("detectorid")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DETECTED_BY"
    properties: GuardDutyFindingToGuardDutyDetectorRelRelProperties = (
        GuardDutyFindingToGuardDutyDetectorRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingTriggeredByAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingTriggeredByAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("api_call_remote_account_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "REMOTE_ACCOUNT"
    properties: GuardDutyFindingTriggeredByAWSAccountRelRelProperties = (
        GuardDutyFindingTriggeredByAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToEKSClusterRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToEKSClusterRel(CartographyRelSchema):
    target_node_label: str = "AWSEKSCluster"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_eks_cluster_arns", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToEKSClusterRelRelProperties = (
        GuardDutyFindingToEKSClusterRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToECSClusterRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToECSClusterRel(CartographyRelSchema):
    target_node_label: str = "AWSECSCluster"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ecs_cluster_arn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToECSClusterRelRelProperties = (
        GuardDutyFindingToECSClusterRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToS3BucketRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToS3BucketRel(CartographyRelSchema):
    target_node_label: str = "AWSS3Bucket"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_s3_bucket_names", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToS3BucketRelRelProperties = (
        GuardDutyFindingToS3BucketRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToAccountAccessKeyRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAccountAccessKeyRel(CartographyRelSchema):
    target_node_label: str = "AWSAccountAccessKey"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_access_key_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToAccountAccessKeyRelRelProperties = (
        GuardDutyFindingToAccountAccessKeyRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToAWSUserRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAWSUserRel(CartographyRelSchema):
    target_node_label: str = "AWSUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"userid": PropertyRef("_principal_user_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToAWSUserRelRelProperties = (
        GuardDutyFindingToAWSUserRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToAWSRoleRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAWSRoleRel(CartographyRelSchema):
    target_node_label: str = "AWSRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"roleid": PropertyRef("_principal_role_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: GuardDutyFindingToAWSRoleRelRelProperties = (
        GuardDutyFindingToAWSRoleRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingToAttackSequenceRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GuardDutyFindingToAttackSequenceRel(CartographyRelSchema):
    target_node_label: str = "AWSGuardDutyFinding"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("associated_attack_sequence_arn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "PART_OF_SEQUENCE"
    properties: GuardDutyFindingToAttackSequenceRelRelProperties = (
        GuardDutyFindingToAttackSequenceRelRelProperties()
    )


@dataclass(frozen=True)
class GuardDutyFindingSchema(CartographyNodeSchema):
    """Representation of an AWS [GuardDuty Finding](https://docs.aws.amazon.com/guardduty/latest/APIReference/API_Finding.html)."""

    label: str = "AWSGuardDutyFinding"
    properties: GuardDutyFindingNodeProperties = GuardDutyFindingNodeProperties()
    # DEPRECATED: legacy GuardDutyFinding node label will be removed in v1.0.0.
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [LEGACY_GUARD_DUTY_FINDING, RISK, SECURITY_ISSUE]
    )
    sub_resource_relationship: GuardDutyFindingToAWSAccountRel = (
        GuardDutyFindingToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            GuardDutyFindingToMemberAWSAccountRel(),
            GuardDutyFindingToGuardDutyDetectorRel(),
            GuardDutyFindingTriggeredByAWSAccountRel(),
            GuardDutyFindingToEC2InstanceRel(),
            GuardDutyFindingToEKSClusterRel(),
            GuardDutyFindingToECSClusterRel(),
            GuardDutyFindingToS3BucketRel(),
            GuardDutyFindingToAccountAccessKeyRel(),
            GuardDutyFindingToAWSUserRel(),
            GuardDutyFindingToAWSRoleRel(),
            GuardDutyFindingToAttackSequenceRel(),
        ],
    )
