from dataclasses import dataclass

from cartography.models.aws.extra_labels import AWS_PRINCIPAL
from cartography.models.aws.iam.group_membership import AWSGroupToAWSUserMemberOfRel
from cartography.models.aws.iam.group_membership import AWSGroupToAWSUserRel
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
from cartography.models.ontology.labels import USER_GROUP


@dataclass(frozen=True)
class AWSGroupNodeProperties(CartographyNodeProperties):
    # Required unique identifier
    id: PropertyRef = PropertyRef(
        "arn", description="Unique identifier for this `AWSGroup` node."
    )
    arn: PropertyRef = PropertyRef(
        "arn",
        extra_index=True,
        description="Amazon Resource Name (ARN) of this `AWSGroup` node.",
    )

    # Automatic fields (set by cartography)
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)

    # Business fields from AWS IAM groups
    groupid: PropertyRef = PropertyRef(
        "groupid",
        description="Identifier of the group linked to this `AWSGroup` node.",
    )
    name: PropertyRef = PropertyRef("name", description="Name of this `AWSGroup` node.")
    path: PropertyRef = PropertyRef(
        "path", description="IAM path under which the IAM group is organized."
    )
    createdate: PropertyRef = PropertyRef(
        "createdate", description="Timestamp when the IAM group was created."
    )
    createdate_dt: PropertyRef = PropertyRef(
        "createdate_dt",
        description="Creation timestamp for the IAM group normalized as a Neo4j datetime.",
    )

    is_admin: PropertyRef = PropertyRef(
        "is_admin",
        set_by_analysis=True,
        description="True when the identity-based policies of the IAM group grant `*` on every resource with no condition, or attach the AWS managed `AdministratorAccess` policy, and no unconditional `Deny` takes part of it away. Unset when the analysis did not prove the grant, which does not mean that the IAM group lacks it. Never set to false. Statements with `NotAction`, `NotResource`, or a `Condition` never set it. Permissions boundaries and service control policies are not evaluated. Set by the `aws_iam_principal_privileges` analysis job.",
    )
    has_high_privileges: PropertyRef = PropertyRef(
        "has_high_privileges",
        set_by_analysis=True,
        description="True when `is_admin` is true, or when the identity-based policies of the IAM group grant `iam:*`, `sts:*`, or `organizations:*` on every resource with no condition (or attach `IAMFullAccess`), and no unconditional `Deny` on that service applies. Unset when the analysis did not prove the grant, which does not mean that the IAM group lacks it. Never set to false. Uses the same limits as `is_admin`. Set by the `aws_iam_principal_privileges` analysis job.",
    )
    privileges_checked_at: PropertyRef = PropertyRef(
        "privileges_checked_at",
        set_by_analysis=True,
        description="Update tag of the run of the `aws_iam_principal_privileges` analysis job that last evaluated the principal's `is_admin` and `has_high_privileges` flags.",
    )


@dataclass(frozen=True)
class AWSGroupToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSGroupToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("AWS_ID", set_in_kwargs=True),
        }
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSGroupToAWSAccountRelProperties = AWSGroupToAWSAccountRelProperties()


@dataclass(frozen=True)
class AWSGroupSchema(CartographyNodeSchema):
    """Representation of AWS [IAM Groups](https://docs.aws.amazon.com/IAM/latest/APIReference/API_Group.html)."""

    label: str = "AWSGroup"
    properties: AWSGroupNodeProperties = AWSGroupNodeProperties()
    sub_resource_relationship: AWSGroupToAWSAccountRel = AWSGroupToAWSAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AWSGroupToAWSUserRel(),
            AWSGroupToAWSUserMemberOfRel(),
        ]
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([AWS_PRINCIPAL, USER_GROUP])
