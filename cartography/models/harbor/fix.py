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
from cartography.models.extra_labels import FIX


@dataclass(frozen=True)
class HarborFixNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="JSON array of the image ID, vulnerability identifier, installed package ID, and fixed version.",
    )
    version: PropertyRef = PropertyRef(
        "fix_version",
        description="Package version that fixes the vulnerability, as the scanner reports it. It can list several versions.",
    )
    package_name: PropertyRef = PropertyRef(
        "name",
        description="Name of the package to update.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` whose scanner reported the fix.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborFixRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToFixRel(CartographyRelSchema):
    """Links the Harbor registry to a fix that its scanner reported."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborFixRelProperties = HarborFixRelProperties()


@dataclass(frozen=True)
class HarborPackageToFixRel(CartographyRelSchema):
    """Links a vulnerable package to the version that fixes it."""

    target_node_label: str = "HarborPackage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("package_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "SHOULD_UPDATE_TO"
    properties: HarborFixRelProperties = HarborFixRelProperties()


@dataclass(frozen=True)
class HarborFixToFindingRel(CartographyRelSchema):
    """Links a fix to the finding it resolves."""

    target_node_label: str = "HarborImageFinding"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("finding_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "APPLIES_TO"
    properties: HarborFixRelProperties = HarborFixRelProperties()


@dataclass(frozen=True)
class HarborFixToImageRel(CartographyRelSchema):
    """Links a fix to the image whose scan reported it."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("image_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "APPLIES_TO"
    properties: HarborFixRelProperties = HarborFixRelProperties()


@dataclass(frozen=True)
class HarborFixSchema(CartographyNodeSchema):
    """
    An update that a Harbor scan reports for an installed package and finding in one image.
    """

    label: str = "HarborFix"
    properties: HarborFixNodeProperties = HarborFixNodeProperties()
    sub_resource_relationship: HarborRegistryToFixRel = HarborRegistryToFixRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborPackageToFixRel(),
            HarborFixToFindingRel(),
            HarborFixToImageRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([FIX])
