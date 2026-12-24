from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class InsightVMFindingNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Console id, asset id, and vulnerability id, joined with slashes.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    vulnerability_id: PropertyRef = PropertyRef(
        "vulnerability_id",
        extra_index=True,
        description="InsightVM vulnerability id named by this finding.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Finding status reported for this asset, such as vulnerable.",
    )
    since: PropertyRef = PropertyRef(
        "since",
        description="Timestamp when the console first recorded the finding on this asset.",
    )
    instances: PropertyRef = PropertyRef(
        "instances",
        description="Number of times the vulnerability was found on the asset.",
    )


@dataclass(frozen=True)
class InsightVMFindingToConsoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InsightVMFindingToConsoleRel(CartographyRelSchema):
    """Links an InsightVM console to a finding from one of its assets."""

    target_node_label: str = "InsightVMConsole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSIGHTVM_CONSOLE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InsightVMFindingToConsoleRelProperties = (
        InsightVMFindingToConsoleRelProperties()
    )


@dataclass(frozen=True)
class InsightVMFindingToAssetRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InsightVMFindingToAssetRel(CartographyRelSchema):
    """Links a finding to the asset it was detected on."""

    target_node_label: str = "InsightVMAsset"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("asset_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: InsightVMFindingToAssetRelProperties = (
        InsightVMFindingToAssetRelProperties()
    )


@dataclass(frozen=True)
class InsightVMFindingToVulnerabilityRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InsightVMFindingToVulnerabilityRel(CartographyRelSchema):
    """Links a finding to the vulnerability definition it reports."""

    target_node_label: str = "InsightVMVulnerability"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("vulnerability_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_VULNERABILITY"
    properties: InsightVMFindingToVulnerabilityRelProperties = (
        InsightVMFindingToVulnerabilityRelProperties()
    )


@dataclass(frozen=True)
class InsightVMFindingSchema(CartographyNodeSchema):
    """A vulnerability detected on one InsightVM asset."""

    label: str = "InsightVMFinding"
    properties: InsightVMFindingNodeProperties = InsightVMFindingNodeProperties()
    sub_resource_relationship: InsightVMFindingToConsoleRel = (
        InsightVMFindingToConsoleRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            InsightVMFindingToAssetRel(),
            InsightVMFindingToVulnerabilityRel(),
        ]
    )
