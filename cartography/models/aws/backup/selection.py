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
class AWSBackupSelectionNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="The plan ARN and the selection ID, joined as `<plan_arn>/selection/<selection_id>`. A selection has no ARN of its own.",
    )
    selection_id: PropertyRef = PropertyRef(
        "SelectionId", description="The ID that AWS Backup assigns to the selection."
    )
    name: PropertyRef = PropertyRef(
        "SelectionName", description="The display name of the selection."
    )
    backup_plan_id: PropertyRef = PropertyRef(
        "BackupPlanId", description="The ID of the plan that owns the selection."
    )
    backup_plan_arn: PropertyRef = PropertyRef(
        "BackupPlanArn", description="The ARN of the plan that owns the selection."
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="The AWS region of the selection."
    )
    creation_date: PropertyRef = PropertyRef(
        "CreationDate", description="When AWS Backup created the selection."
    )
    iam_role_arn: PropertyRef = PropertyRef(
        "IamRoleArn",
        description="The ARN of the IAM role that AWS Backup uses to back up the selected resources.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupSelectionToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupSelectionToAWSAccountRel(CartographyRelSchema):
    """
    Scopes each backup selection to the AWS account it was found in.
    """

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSBackupSelectionToAWSAccountRelProperties = (
        AWSBackupSelectionToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupSelectionToPlanRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupSelectionToPlanRel(CartographyRelSchema):
    """Links a selection to the backup plan that owns it."""

    target_node_label: str = "AWSBackupPlan"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("BackupPlanArn")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_SELECTION"
    properties: AWSBackupSelectionToPlanRelProperties = (
        AWSBackupSelectionToPlanRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupSelectionToRoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupSelectionToRoleRel(CartographyRelSchema):
    """Links a selection to the IAM role that AWS Backup assumes for it."""

    target_node_label: str = "AWSRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("IamRoleArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ASSOCIATED_WITH"
    properties: AWSBackupSelectionToRoleRelProperties = (
        AWSBackupSelectionToRoleRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupSelectionSchema(CartographyNodeSchema):
    """Representation of an AWS Backup [backup selection](https://docs.aws.amazon.com/aws-backup/latest/devguide/API_BackupSelectionsListMember.html).

    A selection names the resources that a backup plan backs up. Cartography reads
    the selection list only, so the resource and tag conditions are not stored.
    """

    label: str = "AWSBackupSelection"
    properties: AWSBackupSelectionNodeProperties = AWSBackupSelectionNodeProperties()
    sub_resource_relationship: AWSBackupSelectionToAWSAccountRel = (
        AWSBackupSelectionToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AWSBackupSelectionToPlanRel(), AWSBackupSelectionToRoleRel()],
    )
