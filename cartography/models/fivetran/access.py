from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.fivetran.relationships import FivetranAccountResourceRel
from cartography.models.fivetran.relationships import FivetranRelProperties


@dataclass(frozen=True)
class FivetranTeamProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Account-scoped team ID.")
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="Fivetran team ID."
    )
    name: PropertyRef = PropertyRef("name", description="Team display name.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranTeamSchema(CartographyNodeSchema):
    """A team listed by Fivetran, not a computed set of users with effective access."""

    label: str = "FivetranTeam"
    properties: FivetranTeamProperties = FivetranTeamProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()


@dataclass(frozen=True)
class FivetranAssignmentRelProperties(FivetranRelProperties):
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    role: PropertyRef = PropertyRef(
        "role", description="Role reported by the membership endpoint."
    )


@dataclass(frozen=True)
class _FivetranAssignmentMixin:
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id")}
    )
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    properties: FivetranAssignmentRelProperties = FivetranAssignmentRelProperties()


@dataclass(frozen=True)
class FivetranTeamMemberRel(_FivetranAssignmentMixin, CartographyRelSchema):
    """The user is a member of the team with the reported team role."""

    source_node_label: str = "FivetranUser"
    target_node_label: str = "FivetranTeam"
    rel_label: str = "MEMBER_OF"


@dataclass(frozen=True)
class FivetranTeamGroupRoleRel(_FivetranAssignmentMixin, CartographyRelSchema):
    """The team has an explicit role on the group, reported by the team API."""

    source_node_label: str = "FivetranTeam"
    target_node_label: str = "FivetranGroup"
    rel_label: str = "HAS_TEAM_GROUP_ROLE"


@dataclass(frozen=True)
class FivetranTeamConnectionRoleRel(_FivetranAssignmentMixin, CartographyRelSchema):
    """The team has an explicit role on the connection, reported by the team API."""

    source_node_label: str = "FivetranTeam"
    target_node_label: str = "FivetranConnection"
    rel_label: str = "HAS_TEAM_CONNECTION_ROLE"


@dataclass(frozen=True)
class FivetranDirectConnectionRoleRel(_FivetranAssignmentMixin, CartographyRelSchema):
    """The user has a connection role reported by the user membership API."""

    source_node_label: str = "FivetranUser"
    target_node_label: str = "FivetranConnection"
    rel_label: str = "HAS_DIRECT_CONNECTION_ROLE"
