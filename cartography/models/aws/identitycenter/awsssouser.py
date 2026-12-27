from dataclasses import dataclass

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
class AWSSSOUserProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "UserId", description="Unique identifier for the SSO user"
    )
    user_name: PropertyRef = PropertyRef(
        "UserName", description="The username of the SSO user"
    )
    identity_store_id: PropertyRef = PropertyRef(
        "IdentityStoreId", description="The identity store ID of the SSO user"
    )
    external_id: PropertyRef = PropertyRef(
        "ExternalId", extra_index=True, description="The external ID of the SSO user"
    )
    display_name: PropertyRef = PropertyRef(
        "DisplayName", description="The display name of the SSO user"
    )
    user_status: PropertyRef = PropertyRef(
        "UserStatus",
        description=(
            "Whether the SSO user can sign in: ENABLED or DISABLED. A disabled "
            "user keeps its group memberships and assignments but cannot sign in. "
            "Null when the AWS SDK does not return the field."
        ),
    )
    created_at: PropertyRef = PropertyRef(
        "CreatedAt", description="When the SSO user was created"
    )
    updated_at: PropertyRef = PropertyRef(
        "UpdatedAt", description="When the SSO user was last updated"
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="The AWS region"
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSSSOUserToOktaUserRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSSSOUserToOktaUserRel(CartographyRelSchema):
    target_node_label: str = "UserAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ExternalId")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CAN_ASSUME_IDENTITY"
    properties: AWSSSOUserToOktaUserRelRelProperties = (
        AWSSSOUserToOktaUserRelRelProperties()
    )


@dataclass(frozen=True)
class AWSSSOUserToAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:IdentityCenter)<-[:RESOURCE]-(:AWSAccount)
class AWSSSOUserToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSSSOUserToAWSAccountRelRelProperties = (
        AWSSSOUserToAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class AWSSSOUserToSSOGroupRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# DEPRECATED: replaced by the canonical (:UserAccount)-[:MEMBER_OF]->(:UserGroup)
# edge (AWSSSOUserToSSOGroupMemberOfRel). Kept for backward compatibility, will
# be removed in v1.0.0.
class AWSSSOUserToSSOGroupRel(CartographyRelSchema):
    target_node_label: str = "AWSSSOGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("MemberOfGroups", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF_SSO_GROUP"
    properties: AWSSSOUserToSSOGroupRelProperties = AWSSSOUserToSSOGroupRelProperties()


@dataclass(frozen=True)
class AWSSSOUserToSSOGroupMemberOfRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# Canonical ontology edge: (:UserAccount)-[:MEMBER_OF]->(:UserGroup)
class AWSSSOUserToSSOGroupMemberOfRel(CartographyRelSchema):
    target_node_label: str = "AWSSSOGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("MemberOfGroups", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF"
    properties: AWSSSOUserToSSOGroupMemberOfRelProperties = (
        AWSSSOUserToSSOGroupMemberOfRelProperties()
    )


@dataclass(frozen=True)
class AWSSSOUserToPermissionSetRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# DEPRECATED: replaced by the canonical (:UserAccount)-[:HAS_ROLE]->(:PermissionRole)
# edge (AWSSSOUserToPermissionSetHasRoleRel). Kept for backward compatibility,
# will be removed in v1.0.0.
class AWSSSOUserToPermissionSetRel(CartographyRelSchema):
    target_node_label: str = "AWSPermissionSet"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("AssignedPermissionSets", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_PERMISSION_SET"
    properties: AWSSSOUserToPermissionSetRelProperties = (
        AWSSSOUserToPermissionSetRelProperties()
    )


@dataclass(frozen=True)
class AWSSSOUserToPermissionSetHasRoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# Canonical ontology edge: (:UserAccount)-[:HAS_ROLE]->(:PermissionRole)
class AWSSSOUserToPermissionSetHasRoleRel(CartographyRelSchema):
    target_node_label: str = "AWSPermissionSet"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("AssignedPermissionSets", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE"
    properties: AWSSSOUserToPermissionSetHasRoleRelProperties = (
        AWSSSOUserToPermissionSetHasRoleRelProperties()
    )


@dataclass(frozen=True)
class AWSSSOUserSchema(CartographyNodeSchema):
    """Representation of an AWS SSO User."""

    label: str = "AWSSSOUser"
    properties: AWSSSOUserProperties = AWSSSOUserProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [USER_ACCOUNT]
    )  # UserAccount label is used for ontology mapping
    sub_resource_relationship: AWSSSOUserToAWSAccountRel = AWSSSOUserToAWSAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AWSSSOUserToOktaUserRel(),
            AWSSSOUserToSSOGroupRel(),
            AWSSSOUserToSSOGroupMemberOfRel(),
            AWSSSOUserToPermissionSetRel(),
            AWSSSOUserToPermissionSetHasRoleRel(),
        ],
    )
