from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class InsightVMAssetNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Console id and InsightVM asset id, joined with a slash.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    asset_id: PropertyRef = PropertyRef(
        "asset_id",
        extra_index=True,
        description="Asset id assigned by this InsightVM console.",
    )
    host_name: PropertyRef = PropertyRef(
        "host_name",
        extra_index=True,
        description="Primary host name reported by the console.",
    )
    ip: PropertyRef = PropertyRef("ip", description="Primary IP address of the asset.")
    mac: PropertyRef = PropertyRef(
        "mac", description="Primary MAC address of the asset."
    )
    os: PropertyRef = PropertyRef("os", description="Operating system description.")
    os_product: PropertyRef = PropertyRef(
        "os_product",
        description="Operating system product from the fingerprint.",
    )
    os_version: PropertyRef = PropertyRef(
        "os_version",
        description="Operating system version from the fingerprint.",
    )
    os_architecture: PropertyRef = PropertyRef(
        "os_architecture",
        description="Operating system architecture from the fingerprint.",
    )
    risk_score: PropertyRef = PropertyRef(
        "risk_score",
        description="InsightVM risk score for the asset.",
    )
    assessed_for_vulnerabilities: PropertyRef = PropertyRef(
        "assessed_for_vulnerabilities",
        description="Whether the asset has been assessed for vulnerabilities.",
    )
    vulnerabilities_critical: PropertyRef = PropertyRef(
        "vulnerabilities_critical",
        description="Count of critical vulnerabilities on the asset.",
    )
    vulnerabilities_severe: PropertyRef = PropertyRef(
        "vulnerabilities_severe",
        description="Count of severe vulnerabilities on the asset.",
    )
    vulnerabilities_moderate: PropertyRef = PropertyRef(
        "vulnerabilities_moderate",
        description="Count of moderate vulnerabilities on the asset.",
    )
    vulnerabilities_total: PropertyRef = PropertyRef(
        "vulnerabilities_total",
        description="Count of vulnerabilities on the asset.",
    )
    vulnerability_exploits: PropertyRef = PropertyRef(
        "vulnerability_exploits",
        description="Count of vulnerabilities on the asset that have known exploits.",
    )


@dataclass(frozen=True)
class InsightVMAssetToConsoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InsightVMAssetToConsoleRel(CartographyRelSchema):
    """Links an InsightVM console to one of its assets."""

    target_node_label: str = "InsightVMConsole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSIGHTVM_CONSOLE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InsightVMAssetToConsoleRelProperties = (
        InsightVMAssetToConsoleRelProperties()
    )


@dataclass(frozen=True)
class InsightVMAssetSchema(CartographyNodeSchema):
    """A host or other asset assessed by an InsightVM Security Console."""

    label: str = "InsightVMAsset"
    properties: InsightVMAssetNodeProperties = InsightVMAssetNodeProperties()
    sub_resource_relationship: InsightVMAssetToConsoleRel = InsightVMAssetToConsoleRel()
