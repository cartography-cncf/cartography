"""Relationships between AD objects, built from BloodHound collector output.

Each BloodHound edge kind gets its own relationship label so path queries can
traverse specific abuse primitives. Every edge is a MatchLink between nodes the
import already created. The trusting domain is the sub-resource for outgoing
trusts once it reports them.
"""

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
class ADEdgeMatchLinkProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label",
        set_in_kwargs=True,
    )
    _sub_resource_id: PropertyRef = PropertyRef(
        "_sub_resource_id",
        set_in_kwargs=True,
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        description="URI of the collector output file the edge was read from.",
    )
    collected_at: PropertyRef = PropertyRef(
        "collected_at",
        description=(
            "Collection time from the collector output, as an ISO 8601 timestamp. "
            "SharpHound writes the collector host's local time without an offset."
        ),
    )
    collector_version: PropertyRef = PropertyRef(
        "collector_version",
        description="Version of the collector that produced the output.",
    )


@dataclass(frozen=True)
class ADMemberOfMatchLinkProperties(ADEdgeMatchLinkProperties):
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
        {"id": PropertyRef("source_id")},
    )
    target_node_label: str = "ADGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF"
    properties: ADMemberOfMatchLinkProperties = ADMemberOfMatchLinkProperties()


@dataclass(frozen=True)
# (:ADObject)-[:CONTAINS]->(:ADObject)
class ADContainsMatchLink(CartographyRelSchema):
    """The parent directly holds the child in the directory tree (domain → OU or container → child), as in BloodHound's `Contains`. Follow it to find which OU an object is in, which objects a linked GPO applies to (`GP_LINK` then `CONTAINS*`), and which objects inherit control over an OU. Unlike `RESOURCE`, which links the domain to every object directly, this follows the nesting."""

    source_node_label: str = "ADObject"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id")},
    )
    target_node_label: str = "ADObject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS"
    properties: ADEdgeMatchLinkProperties = ADEdgeMatchLinkProperties()


@dataclass(frozen=True)
class ADGPLinkMatchLinkProperties(ADEdgeMatchLinkProperties):
    enforced: PropertyRef = PropertyRef(
        "enforced",
        description="Whether the link is enforced, so OUs that block inheritance still apply it.",
    )


@dataclass(frozen=True)
# (:ADGPO)-[:GP_LINK]->(:ADObject)
class ADGPLinkMatchLink(CartographyRelSchema):
    """A group policy object is linked to a domain or OU and applies to the objects under it."""

    source_node_label: str = "ADGPO"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id")},
    )
    target_node_label: str = "ADObject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GP_LINK"
    properties: ADGPLinkMatchLinkProperties = ADGPLinkMatchLinkProperties()


@dataclass(frozen=True)
class ADTrustCommonMatchLinkProperties(ADEdgeMatchLinkProperties):
    trust_type: PropertyRef = PropertyRef(
        "trust_type",
        description="Trust type as SharpHound reports it, such as `ParentChild`, `TreeRoot`, `Shortcut`, `External`, `Forest`, `Realm` or `Unknown`.",
    )
    transitive: PropertyRef = PropertyRef(
        "transitive",
        description="Whether authentication through the AD trust extends to other trusted domains.",
    )


@dataclass(frozen=True)
class ADTrustOutboundMatchLinkProperties(ADTrustCommonMatchLinkProperties):
    sid_filtering_enabled: PropertyRef = PropertyRef(
        "spoof_sid_history_blocked",
        description="SID filtering enabled by the trusting domain; the AD name for `spoof_sid_history_blocked`, with the same value.",
    )
    spoof_sid_history_blocked: PropertyRef = PropertyRef(
        "spoof_sid_history_blocked",
        description="SID filtering enabled by the trusting domain, blocking spoofed SID history.",
    )
    trust_attributes_outbound: PropertyRef = PropertyRef(
        "trust_attributes_outbound",
        description="Raw AD `trustAttributes` bitmask recorded by the trusting domain.",
    )


@dataclass(frozen=True)
class ADTrustInboundMatchLinkProperties(ADTrustCommonMatchLinkProperties):
    tgt_delegation: PropertyRef = PropertyRef(
        "tgt_delegation",
        description="Whether the trusted domain permits TGT delegation across this trust.",
    )
    trust_attributes_inbound: PropertyRef = PropertyRef(
        "trust_attributes_inbound",
        description="Raw AD `trustAttributes` bitmask recorded by the trusted domain.",
    )


@dataclass(frozen=True)
class ADTrustMatchLinkProperties(
    ADTrustOutboundMatchLinkProperties, ADTrustInboundMatchLinkProperties
):
    """Complete properties for a direct trust between two domains."""


@dataclass(frozen=True)
# (:ADDomain)-[:SAME_FOREST_TRUST]->(:ADDomain)
class ADSameForestTrustMatchLink(CartographyRelSchema):
    """The source domain trusts the target domain in the same forest (`ParentChild`, `TreeRoot` or `CrossLink`), so the target's principals can authenticate in the source."""

    source_node_label: str = "ADDomain"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id")},
    )
    target_node_label: str = "ADDomain"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "SAME_FOREST_TRUST"
    properties: ADTrustCommonMatchLinkProperties = ADTrustMatchLinkProperties()


@dataclass(frozen=True)
# (:ADDomain)-[:CROSS_FOREST_TRUST]->(:ADDomain)
class ADCrossForestTrustMatchLink(CartographyRelSchema):
    """The source domain trusts the target domain across forests (any trust type other than `ParentChild`, `TreeRoot` or `CrossLink`), so the target's principals can authenticate in the source."""

    source_node_label: str = "ADDomain"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("source_id")},
    )
    target_node_label: str = "ADDomain"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("target_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CROSS_FOREST_TRUST"
    properties: ADTrustCommonMatchLinkProperties = ADTrustMatchLinkProperties()
