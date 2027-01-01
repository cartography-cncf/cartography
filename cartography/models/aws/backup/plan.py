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
class AWSBackupPlanNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("BackupPlanArn", description="The plan ARN.")
    arn: PropertyRef = PropertyRef(
        "BackupPlanArn",
        extra_index=True,
        description="The Amazon Resource Name (ARN) of the backup plan.",
    )
    plan_id: PropertyRef = PropertyRef(
        "BackupPlanId",
        extra_index=True,
        description="The ID that AWS Backup assigns to the backup plan.",
    )
    name: PropertyRef = PropertyRef(
        "BackupPlanName", description="The display name of the backup plan."
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="The AWS region of the plan."
    )
    version_id: PropertyRef = PropertyRef(
        "VersionId", description="The ID of the current version of the plan."
    )
    creation_date: PropertyRef = PropertyRef(
        "CreationDate", description="When AWS Backup created the plan."
    )
    last_execution_date: PropertyRef = PropertyRef(
        "LastExecutionDate", description="When the plan last ran a backup job."
    )
    rule_count: PropertyRef = PropertyRef(
        "rule_count", description="The number of backup rules in the plan."
    )
    target_vault_names: PropertyRef = PropertyRef(
        "target_vault_names",
        description="The names of the vaults that the plan's rules write recovery points to.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupPlanToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupPlanToAWSAccountRel(CartographyRelSchema):
    """
    Scopes each backup plan to the AWS account it was found in.
    """

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSBackupPlanToAWSAccountRelProperties = (
        AWSBackupPlanToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupPlanToVaultRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupPlanToVaultRel(CartographyRelSchema):
    """Links a backup plan to each vault in the same region that one of its rules targets."""

    target_node_label: str = "AWSBackupVault"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("target_vault_arns", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BACKS_UP_TO"
    properties: AWSBackupPlanToVaultRelProperties = AWSBackupPlanToVaultRelProperties()


@dataclass(frozen=True)
class AWSBackupPlanSchema(CartographyNodeSchema):
    """Representation of an AWS Backup [backup plan](https://docs.aws.amazon.com/aws-backup/latest/devguide/API_BackupPlansListMember.html).

    Cartography reads the plan's rules with `GetBackupPlan` and links the plan to
    the vaults its rules target.
    """

    label: str = "AWSBackupPlan"
    properties: AWSBackupPlanNodeProperties = AWSBackupPlanNodeProperties()
    sub_resource_relationship: AWSBackupPlanToAWSAccountRel = (
        AWSBackupPlanToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AWSBackupPlanToVaultRel()],
    )
