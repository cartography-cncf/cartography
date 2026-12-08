from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class FivetranRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranAccountResourceRel(CartographyRelSchema):
    """The account contains this resource."""

    target_node_label: str = "FivetranAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: FivetranRelProperties = FivetranRelProperties()


@dataclass(frozen=True)
class FivetranGroupResourceRel(CartographyRelSchema):
    """The group contains this destination or connection."""

    target_node_label: str = "FivetranGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("scoped_group_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: FivetranRelProperties = FivetranRelProperties()


@dataclass(frozen=True)
class FivetranAccountRoleRel(CartographyRelSchema):
    """The user has this account-level role."""

    target_node_label: str = "FivetranRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("scoped_role_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE"
    properties: FivetranRelProperties = FivetranRelProperties()


@dataclass(frozen=True)
class FivetranConnectedByRel(CartographyRelSchema):
    """The user connected this connection."""

    target_node_label: str = "FivetranUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("scoped_connected_by")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONNECTED_BY"
    properties: FivetranRelProperties = FivetranRelProperties()


@dataclass(frozen=True)
class FivetranMembershipRelProperties(FivetranRelProperties):
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    role: PropertyRef = PropertyRef(
        "role", description="Role returned by the group membership listing."
    )


@dataclass(frozen=True)
class FivetranMembershipRel(CartographyRelSchema):
    """The user is a member of the group with the reported role."""

    source_node_label: str = "FivetranUser"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("user_id")},
    )
    target_node_label: str = "FivetranGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("group_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF"
    properties: FivetranMembershipRelProperties = FivetranMembershipRelProperties()
