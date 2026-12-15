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
from cartography.models.extra_labels import IP_PERMISSION_INBOUND
from cartography.models.extra_labels import IP_RULE


@dataclass(frozen=True)
class VultrFirewallRuleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Firewall group ID and rule ID joined by `/`. Vultr numbers rules "
            "within each firewall group, so the rule ID alone is not unique."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    rule_id: PropertyRef = PropertyRef(
        "rule_id",
        description="Rule number within its firewall group.",
    )
    firewall_group_id: PropertyRef = PropertyRef(
        "firewall_group_id",
        extra_index=True,
        description="ID of the firewall group that holds the rule.",
    )
    direction: PropertyRef = PropertyRef(
        "direction",
        description="Traffic direction. Always `inbound`: Vultr rules filter inbound traffic only.",
    )
    action: PropertyRef = PropertyRef(
        "action",
        description="Action taken when the rule matches, for example `accept`.",
    )
    ip_type: PropertyRef = PropertyRef(
        "ip_type",
        description="IP version the rule applies to: `v4` or `v6`.",
    )
    protocol: PropertyRef = PropertyRef(
        "protocol",
        description="Network protocol matched by the rule, for example `tcp`.",
    )
    port: PropertyRef = PropertyRef(
        "port",
        description="Port or `from:to` port range as Vultr reports it.",
    )
    fromport: PropertyRef = PropertyRef(
        "fromport",
        description="Lowest port matched by the rule.",
    )
    toport: PropertyRef = PropertyRef(
        "toport",
        description="Highest port matched by the rule.",
    )
    subnet: PropertyRef = PropertyRef(
        "subnet",
        description="Source network address of the rule.",
    )
    subnet_size: PropertyRef = PropertyRef(
        "subnet_size",
        description="Source prefix length of the rule.",
    )
    source: PropertyRef = PropertyRef(
        "source",
        description=(
            "Named source that replaces `subnet` when set: `cloudflare` for "
            "Cloudflare's IP ranges, or a Vultr load balancer ID."
        ),
    )
    notes: PropertyRef = PropertyRef(
        "notes",
        description="User-supplied notes on the rule.",
    )


@dataclass(frozen=True)
class VultrFirewallRuleToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrFirewallRuleToAccountRel(CartographyRelSchema):
    """A Vultr account contains the firewall rule as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrFirewallRuleToAccountRelProperties = (
        VultrFirewallRuleToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrFirewallRuleToGroupRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrFirewallRuleToGroupRel(CartographyRelSchema):
    """A firewall rule belongs to a Vultr firewall group."""

    target_node_label: str = "VultrFirewallGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("firewall_group_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF_VULTR_FIREWALL_GROUP"
    properties: VultrFirewallRuleToGroupRelProperties = (
        VultrFirewallRuleToGroupRelProperties()
    )


@dataclass(frozen=True)
class VultrFirewallRuleToIpRangeRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrFirewallRuleToSourceIpRangeRel(CartographyRelSchema):
    """A firewall rule accepts traffic from an IP range."""

    target_node_label: str = "VultrIpRange"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("source_ip_range_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_SOURCE"
    properties: VultrFirewallRuleToIpRangeRelProperties = (
        VultrFirewallRuleToIpRangeRelProperties()
    )


@dataclass(frozen=True)
class VultrFirewallRuleSchema(CartographyNodeSchema):
    """An inbound rule in a Vultr firewall group."""

    label: str = "VultrFirewallRule"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            IP_RULE,
            IP_PERMISSION_INBOUND.when(direction="inbound", action="accept"),
        ],
    )
    properties: VultrFirewallRuleNodeProperties = VultrFirewallRuleNodeProperties()
    sub_resource_relationship: VultrFirewallRuleToAccountRel = (
        VultrFirewallRuleToAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            VultrFirewallRuleToGroupRel(),
            VultrFirewallRuleToSourceIpRangeRel(),
        ],
    )
