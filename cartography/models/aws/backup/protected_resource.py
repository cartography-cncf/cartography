from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class AWSBackupProtectedResourceNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "ResourceArn", description="The ARN of the protected resource."
    )
    resource_arn: PropertyRef = PropertyRef(
        "ResourceArn",
        extra_index=True,
        description="The ARN of the resource that AWS Backup protects.",
    )
    resource_type: PropertyRef = PropertyRef(
        "ResourceType",
        description="The AWS Backup resource type, such as `EBS`, `RDS`, `Aurora`, `DynamoDB`, `EFS`, `EC2`, or `S3`.",
    )
    resource_name: PropertyRef = PropertyRef(
        "ResourceName",
        description="The name of the resource, when AWS Backup reports one.",
    )
    region: PropertyRef = PropertyRef(
        "Region",
        set_in_kwargs=True,
        description="The AWS region in which AWS Backup reported the resource.",
    )
    last_backup_time: PropertyRef = PropertyRef(
        "LastBackupTime",
        description="When AWS Backup last created a recovery point of the resource.",
    )
    last_backup_vault_arn: PropertyRef = PropertyRef(
        "LastBackupVaultArn",
        description="The ARN of the vault that holds the latest recovery point.",
    )
    last_recovery_point_arn: PropertyRef = PropertyRef(
        "LastRecoveryPointArn",
        description="The ARN of the latest recovery point of the resource.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupProtectedResourceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupProtectedResourceToAWSAccountRel(CartographyRelSchema):
    """
    Scopes each protected resource to the AWS account it was found in.
    """

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToVaultRel(CartographyRelSchema):
    """Links a protected resource to the vault that holds its latest recovery point."""

    target_node_label: str = "AWSBackupVault"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("LastBackupVaultArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "LAST_BACKED_UP_TO"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToEC2InstanceRel(CartographyRelSchema):
    """Links a protected resource to the EC2 instance with the same ARN."""

    target_node_label: str = "AWSEC2Instance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToEBSVolumeRel(CartographyRelSchema):
    """Links a protected resource to the EBS volume with the same ARN."""

    target_node_label: str = "AWSEBSVolume"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToRDSInstanceRel(CartographyRelSchema):
    """Links a protected resource to the RDS DB instance with the same ARN."""

    target_node_label: str = "AWSRDSInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToRDSClusterRel(CartographyRelSchema):
    """Links a protected resource to the RDS or Aurora DB cluster with the same ARN."""

    target_node_label: str = "AWSRDSCluster"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToDynamoDBTableRel(CartographyRelSchema):
    """Links a protected resource to the DynamoDB table with the same ARN."""

    target_node_label: str = "AWSDynamoDBTable"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToEfsFileSystemRel(CartographyRelSchema):
    """Links a protected resource to the EFS file system with the same ARN."""

    target_node_label: str = "AWSEfsFileSystem"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceToS3BucketRel(CartographyRelSchema):
    """Links a protected resource to the S3 bucket with the same ARN."""

    target_node_label: str = "AWSS3Bucket"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ResourceArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP"
    properties: AWSBackupProtectedResourceRelProperties = (
        AWSBackupProtectedResourceRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupProtectedResourceSchema(CartographyNodeSchema):
    """Representation of a resource that AWS Backup has backed up at least once, from [`ListProtectedResources`](https://docs.aws.amazon.com/aws-backup/latest/devguide/API_ProtectedResource.html).

    The node exists whether or not Cartography has synced the resource itself.
    `BACKS_UP` links it to the EC2 instance, EBS volume, RDS instance or cluster,
    DynamoDB table, EFS file system, or S3 bucket node with the same ARN, so the
    resource's own sync must run first. Other resource types, such as FSx file
    systems, keep the node with no `BACKS_UP` relationship.
    """

    label: str = "AWSBackupProtectedResource"
    properties: AWSBackupProtectedResourceNodeProperties = (
        AWSBackupProtectedResourceNodeProperties()
    )
    sub_resource_relationship: AWSBackupProtectedResourceToAWSAccountRel = (
        AWSBackupProtectedResourceToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AWSBackupProtectedResourceToVaultRel(),
            AWSBackupProtectedResourceToEC2InstanceRel(),
            AWSBackupProtectedResourceToEBSVolumeRel(),
            AWSBackupProtectedResourceToRDSInstanceRel(),
            AWSBackupProtectedResourceToRDSClusterRel(),
            AWSBackupProtectedResourceToDynamoDBTableRel(),
            AWSBackupProtectedResourceToEfsFileSystemRel(),
            AWSBackupProtectedResourceToS3BucketRel(),
        ],
    )
