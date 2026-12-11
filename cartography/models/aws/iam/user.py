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
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class AWSUserNodeProperties(CartographyNodeProperties):
    # Required unique identifier
    id: PropertyRef = PropertyRef(
        "arn", description="Unique identifier for this `AWSUser` node."
    )
    arn: PropertyRef = PropertyRef(
        "arn",
        extra_index=True,
        description="Amazon Resource Name (ARN) of this `AWSUser` node.",
    )

    # Automatic fields (set by cartography)
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)

    # Business fields from AWS IAM users
    userid: PropertyRef = PropertyRef(
        "userid",
        extra_index=True,
        description="Identifier of the user linked to this `AWSUser` node.",
    )
    name: PropertyRef = PropertyRef("name", description="Name of this `AWSUser` node.")
    path: PropertyRef = PropertyRef(
        "path", description="IAM path under which the IAM user is organized."
    )
    createdate: PropertyRef = PropertyRef(
        "createdate", description="Timestamp when the IAM user was created."
    )
    createdate_dt: PropertyRef = PropertyRef(
        "createdate_dt",
        description="Creation timestamp for the IAM user normalized as a Neo4j datetime.",
    )
    passwordlastused: PropertyRef = PropertyRef(
        "passwordlastused",
        description="Timestamp when the IAM user's password was last used.",
    )
    passwordlastused_dt: PropertyRef = PropertyRef(
        "passwordlastused_dt",
        description="Last password-use timestamp normalized as a Neo4j datetime.",
    )

    permissions_boundary_arn: PropertyRef = PropertyRef(
        "permissions_boundary_arn",
        description="ARN of the managed policy set as the permissions boundary of the IAM user, or null when the user has no boundary. Cartography reads it from `GetAccountAuthorizationDetails`. When that call is denied (`AccessDenied`), the sync keeps the value that an earlier sync loaded.",
    )
    permissions_boundary_type: PropertyRef = PropertyRef(
        "permissions_boundary_type",
        description="Type of the permissions boundary of the IAM user. AWS sets it to `Policy` when a boundary exists.",
    )


@dataclass(frozen=True)
class AWSUserToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSUserToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("AWS_ID", set_in_kwargs=True),
        }
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSUserToAWSAccountRelProperties = AWSUserToAWSAccountRelProperties()


@dataclass(frozen=True)
class AWSUserSchema(CartographyNodeSchema):
    """Representation of an [AWSUser](https://docs.aws.amazon.com/IAM/latest/APIReference/API_User.html).  An AWS User is a type of AWS Principal."""

    label: str = "AWSUser"
    properties: AWSUserNodeProperties = AWSUserNodeProperties()
    sub_resource_relationship: AWSUserToAWSAccountRel = AWSUserToAWSAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [AWSPrincipalToPermissionsBoundaryRel()]
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            AWS_PRINCIPAL,
            USER_ACCOUNT,
        ]  # UserAccount label is used for ontology mapping
    )
