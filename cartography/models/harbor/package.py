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
class HarborPackageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and `normalized_id` joined by `|`. Without an SBOM, the registry ID, installed version, and package name joined by `|`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Package name.",
    )
    version: PropertyRef = PropertyRef(
        "version",
        description="Installed package version.",
    )
    type: PropertyRef = PropertyRef(
        "type",
        description="Package ecosystem, such as `deb` or `npm`. Set only when the package comes from an SBOM.",
    )
    purl: PropertyRef = PropertyRef(
        "purl",
        description="Package URL. Set only when the package comes from an SBOM.",
    )
    normalized_id: PropertyRef = PropertyRef(
        "normalized_id",
        extra_index=True,
        description="Normalized package ID for cross-tool matching, in the format `{type}|{namespace/}{normalized_name}|{version}`. Set only when the package comes from an SBOM.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` whose scanner reported the package.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborPackageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToPackageRel(CartographyRelSchema):
    """Links the Harbor registry to a package that its scanner found."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborPackageRelProperties = HarborPackageRelProperties()


@dataclass(frozen=True)
class HarborPackageToImageRel(CartographyRelSchema):
    """Links a package to a platform image where it is installed."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("image_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DEPLOYED"
    properties: HarborPackageRelProperties = HarborPackageRelProperties()


@dataclass(frozen=True)
class HarborPackageToFindingRel(CartographyRelSchema):
    """Links a finding to the vulnerable package it affects."""

    target_node_label: str = "HarborImageFinding"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("finding_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "AFFECTS"
    properties: HarborPackageRelProperties = HarborPackageRelProperties()


@dataclass(frozen=True)
class HarborPackageSchema(CartographyNodeSchema):
    """
    A package in at least one image of the registry.

    Harbor's vulnerability reports list only packages that have vulnerabilities, and
    they don't include the package ecosystem. When you sync SBOMs, every package of an
    image that has an SBOM gets a node with its ecosystem and package URL, and links to
    the ontology `PackageVersion`. A vulnerable package whose name and version match
    no SBOM package, or packages of two ecosystems, doesn't link to a
    `PackageVersion`.
    """

    label: str = "HarborPackage"
    properties: HarborPackageNodeProperties = HarborPackageNodeProperties()
    sub_resource_relationship: HarborRegistryToPackageRel = HarborRegistryToPackageRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborPackageToImageRel(),
            HarborPackageToFindingRel(),
        ],
    )
