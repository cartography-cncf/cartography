from dataclasses import dataclass

from cartography.models.aws.extra_labels import AWS_PRINCIPAL
from cartography.models.aws.iam.permissions_boundary import (
    AWSPrincipalToPermissionsBoundaryRel,
)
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
from cartography.models.ontology.labels import PERMISSION_ROLE


@dataclass(frozen=True)
class AWSRoleNodeProperties(CartographyNodeProperties):
    # Required unique identifier
    id: PropertyRef = PropertyRef(
        "arn", description="Unique identifier for this `AWSRole` node."
    )
    arn: PropertyRef = PropertyRef(
        "arn",
        extra_index=True,
        description="Amazon Resource Name (ARN) of this `AWSRole` node.",
    )

    # Automatic fields (set by cartography)
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)

    # Business fields from AWS IAM roles
    roleid: PropertyRef = PropertyRef(
        "roleid",
        extra_index=True,
        description="Identifier of the roleid linked to this `AWSRole` node.",
    )
    name: PropertyRef = PropertyRef("name", description="Name of this `AWSRole` node.")
    path: PropertyRef = PropertyRef(
        "path", description="IAM path under which the IAM role is organized."
    )
    createdate: PropertyRef = PropertyRef(
        "createdate", description="Timestamp when the IAM role was created."
    )
    createdate_dt: PropertyRef = PropertyRef(
        "createdate_dt",
        description="Creation timestamp for the IAM role normalized as a Neo4j datetime.",
    )

    is_admin: PropertyRef = PropertyRef(
        "is_admin",
        set_by_analysis=True,
        description="True when the identity-based policies of the IAM role grant `*` on every resource with no condition, or attach the AWS managed `AdministratorAccess` policy, and no unconditional `Deny` takes part of it away. Unset when the analysis did not prove the grant, which does not mean that the IAM role lacks it. Never set to false. Statements with `NotAction`, `NotResource`, or a `Condition` never set it. Permissions boundaries and service control policies are not evaluated. Set by the `aws_iam_principal_privileges` analysis job.",
    )
    has_high_privileges: PropertyRef = PropertyRef(
        "has_high_privileges",
        set_by_analysis=True,
        description="True when `is_admin` is true, or when the identity-based policies of the IAM role grant `iam:*`, `sts:*`, or `organizations:*` on every resource with no condition (or attach `IAMFullAccess`), and no unconditional `Deny` on that service applies. Unset when the analysis did not prove the grant, which does not mean that the IAM role lacks it. Never set to false. Uses the same limits as `is_admin`. Set by the `aws_iam_principal_privileges` analysis job.",
    )
    privileges_checked_at: PropertyRef = PropertyRef(
        "privileges_checked_at",
        set_by_analysis=True,
        description="Update tag of the run of the `aws_iam_principal_privileges` analysis job that last evaluated the principal's `is_admin` and `has_high_privileges` flags.",
    )
    permissions_boundary_arn: PropertyRef = PropertyRef(
        "permissions_boundary_arn",
        description="ARN of the managed policy set as the permissions boundary of the IAM role, or null when the role has no boundary. Cartography reads it from `GetAccountAuthorizationDetails`. When that call is denied (`AccessDenied`), the sync keeps the value that an earlier sync loaded.",
    )
    permissions_boundary_type: PropertyRef = PropertyRef(
        "permissions_boundary_type",
        description="Type of the permissions boundary of the IAM role. AWS sets it to `Policy` when a boundary exists.",
    )


@dataclass(frozen=True)
class AWSRoleToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSRoleToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("AWS_ID", set_in_kwargs=True),
        }
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSRoleToAWSAccountRelProperties = AWSRoleToAWSAccountRelProperties()


@dataclass(frozen=True)
class AWSRoleSchema(CartographyNodeSchema):
    """Representation of an AWS [IAM Role](https://docs.aws.amazon.com/IAM/latest/APIReference/API_Role.html). An AWS Role is a type of AWS Principal."""

    # The TRUSTS_AWS_PRINCIPAL relationship is deliberately not declared here. It is
    # loaded as a MatchLink instead (cartography.models.aws.iam.role_trust) so that each
    # (role, principal) edge can carry its own trust-condition properties.
    label: str = "AWSRole"
    properties: AWSRoleNodeProperties = AWSRoleNodeProperties()
    sub_resource_relationship: AWSRoleToAWSAccountRel = AWSRoleToAWSAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [AWSPrincipalToPermissionsBoundaryRel()]
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [AWS_PRINCIPAL, PERMISSION_ROLE]
    )
