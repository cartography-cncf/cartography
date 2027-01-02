from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class CursorUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Team ID and Cursor user ID, joined by a slash. A user in several teams has one node per team.",
    )
    user_id: PropertyRef = PropertyRef(
        "user_id",
        extra_index=True,
        description="Cursor user ID, the same in every team the user belongs to.",
    )
    email: PropertyRef = PropertyRef(
        "email",
        extra_index=True,
        description="User email address.",
    )
    name: PropertyRef = PropertyRef("name", description="User display name.")
    role: PropertyRef = PropertyRef(
        "role",
        description="Role in the team, such as `member` or `owner`.",
    )
    is_removed: PropertyRef = PropertyRef(
        "is_removed",
        description="Whether the user has been removed from the team. Removal doesn't revoke the user's personal API keys.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CursorUserToTeamRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:CursorTeam)-[:RESOURCE]->(:CursorUser)
class CursorUserToTeamRel(CartographyRelSchema):
    """The team contains the user."""

    target_node_label: str = "CursorTeam"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TEAM_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: CursorUserToTeamRelProperties = CursorUserToTeamRelProperties()


@dataclass(frozen=True)
class CursorUserSchema(CartographyNodeSchema):
    """A user's membership in one Cursor team."""

    label: str = "CursorUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])
    properties: CursorUserNodeProperties = CursorUserNodeProperties()
    sub_resource_relationship: CursorUserToTeamRel = CursorUserToTeamRel()
