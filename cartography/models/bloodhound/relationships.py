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
class ADMemberOfMatchLinkProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label",
        set_in_kwargs=True,
    )
    _sub_resource_id: PropertyRef = PropertyRef(
        "_sub_resource_id",
        set_in_kwargs=True,
    )
    is_primary_group: PropertyRef = PropertyRef(
        "is_primary_group",
        description="Whether this membership comes from the user or computer's AD primary group, rather than the group's member list.",
    )


@dataclass(frozen=True)
# (:ADObject)-[:MEMBER_OF]->(:ADGroup)
class ADMemberOfMatchLink(CartographyRelSchema):
    """Membership of a user, computer or group in an AD group, including primary group membership."""

    source_node_label: str = "ADObject"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id"), "domainsid": PropertyRef("domainsid")},
    )
    target_node_label: str = "ADGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id"), "domainsid": PropertyRef("domainsid")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF"
    properties: ADMemberOfMatchLinkProperties = ADMemberOfMatchLinkProperties()
