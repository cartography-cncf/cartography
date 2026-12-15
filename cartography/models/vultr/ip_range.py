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
from cartography.models.extra_labels import IP_RANGE


@dataclass(frozen=True)
class VultrIpRangeNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Account ID and CIDR joined by `/`, so each account owns its own "
            "IP range node."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    range: PropertyRef = PropertyRef(
        "range",
        extra_index=True,
        description="CIDR selected as a source by a Vultr firewall rule.",
    )


@dataclass(frozen=True)
class VultrIpRangeToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrIpRangeToAccountRel(CartographyRelSchema):
    """A Vultr account contains the IP range as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrIpRangeToAccountRelProperties = (
        VultrIpRangeToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrIpRangeSchema(CartographyNodeSchema):
    """A CIDR that a Vultr firewall rule accepts traffic from."""

    label: str = "VultrIpRange"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IP_RANGE])
    properties: VultrIpRangeNodeProperties = VultrIpRangeNodeProperties()
    sub_resource_relationship: VultrIpRangeToAccountRel = VultrIpRangeToAccountRel()
