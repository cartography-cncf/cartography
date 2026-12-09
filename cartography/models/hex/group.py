from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.hex.workspace import HexResourceNodeProperties
from cartography.models.hex.workspace import HexResourceRelProperties
from cartography.models.hex.workspace import HexResourceToWorkspaceRel
from cartography.models.ontology.labels import USER_GROUP


@dataclass(frozen=True)
class HexGroupNodeProperties(HexResourceNodeProperties):
    created_at: PropertyRef = PropertyRef(
        "created_at", description="Timestamp when the group was created."
    )
    member_ids: PropertyRef = PropertyRef(
        "member_ids", description="Hex user IDs of the group's members."
    )


@dataclass(frozen=True)
class HexGroupToUserRel(CartographyRelSchema):
    """The Hex group includes this member in the same workspace."""

    target_node_label: str = "HexUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("member_user_ids", one_to_many=True)}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_MEMBER"
    properties: HexResourceRelProperties = HexResourceRelProperties()


@dataclass(frozen=True)
class HexGroupSchema(CartographyNodeSchema):
    """A group of users in one Hex workspace."""

    label: str = "HexGroup"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_GROUP])
    properties: HexGroupNodeProperties = HexGroupNodeProperties()
    sub_resource_relationship: HexResourceToWorkspaceRel = HexResourceToWorkspaceRel()
    other_relationships: OtherRelationships = OtherRelationships([HexGroupToUserRel()])
