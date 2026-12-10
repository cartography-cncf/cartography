from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.hex.workspace import HexResourceRelProperties


@dataclass(frozen=True)
class HexGroupGrantMatchLinkProperties(HexResourceRelProperties):
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    access: PropertyRef = PropertyRef(
        "access", description="Explicit group access level: `QUERY` or `VIEW_RESULTS`."
    )


@dataclass(frozen=True)
class HexGroupGrantMatchLink(CartographyRelSchema):
    """Hex grants the group access to this data connection in its workspace.

    Cleanup removes stale grants only when Hex reports group access for every
    data connection in the workspace. Otherwise, the sync keeps the workspace's
    existing grants, because a missing report does not mean that Hex revoked them.
    """

    source_node_label: str = "HexGroup"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("group_id")}
    )
    target_node_label: str = "HexDataConnection"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("connection_id")}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CAN_ACCESS"
    properties: HexGroupGrantMatchLinkProperties = HexGroupGrantMatchLinkProperties()
