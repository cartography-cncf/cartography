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
from cartography.models.ontology.labels import NETWORK_ACCESS_CONTROL


@dataclass(frozen=True)
class VultrFirewallGroupNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr firewall group ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    description: PropertyRef = PropertyRef(
        "description",
        description="User-supplied description, which Vultr shows as its name.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="Firewall group creation timestamp.",
    )
    date_modified: PropertyRef = PropertyRef(
        "date_modified",
        description="Firewall group last-modification timestamp.",
    )
    instance_count: PropertyRef = PropertyRef(
        "instance_count",
        description=(
            "Number of instances the firewall group is attached to. Null when "
            "the API omits it; count the `PROTECTS` relationships instead."
        ),
    )
    rule_count: PropertyRef = PropertyRef(
        "rule_count",
        description=(
            "Number of rules in the firewall group. Null when the API omits "
            "it; count the rules' `MEMBER_OF_VULTR_FIREWALL_GROUP` "
            "relationships instead."
        ),
    )
    max_rule_count: PropertyRef = PropertyRef(
        "max_rule_count",
        description=(
            "Maximum number of rules the firewall group may hold. Null when "
            "the API omits it."
        ),
    )


@dataclass(frozen=True)
class VultrFirewallGroupToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrFirewallGroupToAccountRel(CartographyRelSchema):
    """A Vultr account contains the firewall group as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrFirewallGroupToAccountRelProperties = (
        VultrFirewallGroupToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrFirewallGroupSchema(CartographyNodeSchema):
    """
    A Vultr firewall group.

    A firewall group holds inbound rules only. Vultr allows all outbound
    traffic from an instance and drops inbound traffic that no rule accepts.
    """

    label: str = "VultrFirewallGroup"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([NETWORK_ACCESS_CONTROL])
    properties: VultrFirewallGroupNodeProperties = VultrFirewallGroupNodeProperties()
    sub_resource_relationship: VultrFirewallGroupToAccountRel = (
        VultrFirewallGroupToAccountRel()
    )
