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
from cartography.models.extra_labels import RISK
from cartography.models.ontology.labels import CVE


@dataclass(frozen=True)
class HarborImageFindingNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and vulnerability identifier joined by `|`.",
    )
    name: PropertyRef = PropertyRef(
        "vulnerability_id",
        extra_index=True,
        description="Vulnerability identifier reported by the scanner, such as `CVE-2024-6119` or `GHSA-...`.",
    )
    cve_id: PropertyRef = PropertyRef(
        "cve_id",
        extra_index=True,
        description="CVE identifier. Not set for findings that have only another type of identifier.",
    )
    has_cve: PropertyRef = PropertyRef(
        "has_cve",
        description="Whether the vulnerability identifier is a CVE.",
    )
    severity: PropertyRef = PropertyRef(
        "severity",
        extra_index=True,
        description="Severity as Harbor reports it: `Critical`, `High`, `Medium`, `Low`, `Negligible`, or `Unknown`. From the last package row ingested for this finding, across all images. Per-image values are on `AFFECTS`.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Fix status in the scanner's vocabulary, such as `fixed`, `affected`, or `will_not_fix`. `fixed` means that a fixed version exists. From the last package row ingested for this finding, across all images. Per-image values are on `AFFECTS`.",
    )
    description: PropertyRef = PropertyRef(
        "description",
        description="Vulnerability description.",
    )
    references: PropertyRef = PropertyRef(
        "links",
        description="URLs that describe the vulnerability.",
    )
    cwe_ids: PropertyRef = PropertyRef(
        "cwe_ids",
        description="Associated CWE identifiers.",
    )
    cvss_v3_score: PropertyRef = PropertyRef(
        "cvss_v3_score",
        description="CVSS v3 score that Harbor prefers for the vulnerability. Not set when the scanner reports none.",
    )
    cvss_v3_vector: PropertyRef = PropertyRef(
        "cvss_v3_vector",
        description="CVSS v3 vector that goes with `cvss_v3_score`.",
    )
    cvss_v2_score: PropertyRef = PropertyRef(
        "cvss_v2_score",
        description="CVSS v2 score that Harbor prefers for the vulnerability.",
    )
    cvss_v2_vector: PropertyRef = PropertyRef(
        "cvss_v2_vector",
        description="CVSS v2 vector that goes with `cvss_v2_score`.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` whose scanner reported the finding.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborImageFindingRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToImageFindingRel(CartographyRelSchema):
    """Links the Harbor registry to a vulnerability that its scanner found."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborImageFindingRelProperties = HarborImageFindingRelProperties()


@dataclass(frozen=True)
class HarborImageFindingToImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    severity: PropertyRef = PropertyRef(
        "image_severity",
        description="Highest severity that Harbor reports for this finding in this image, across every package that carries it.",
    )
    status: PropertyRef = PropertyRef(
        "image_status",
        description="Fix status reported with that severity. When packages tie, a status with no fix available is preferred over `fixed`.",
    )


@dataclass(frozen=True)
class HarborImageFindingToImageRel(CartographyRelSchema):
    """Links a finding to a platform image it affects, with the severity and fix status for that image."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("image_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AFFECTS"
    properties: HarborImageFindingToImageRelProperties = (
        HarborImageFindingToImageRelProperties()
    )


@dataclass(frozen=True)
class HarborImageFindingSchema(CartographyNodeSchema):
    """
    A vulnerability that the scanner configured in Harbor, Trivy by default, found
    in at least one image. One node represents the vulnerability in every image
    of the registry that has it.

    For an image that Harbor still lists, Cartography keeps the findings,
    packages, and fixes from its last report while the scan overview or report
    is unavailable. Read the severity and fix status for each image on its
    `AFFECTS` relationship.
    """

    label: str = "HarborImageFinding"
    properties: HarborImageFindingNodeProperties = HarborImageFindingNodeProperties()
    sub_resource_relationship: HarborRegistryToImageFindingRel = (
        HarborRegistryToImageFindingRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborImageFindingToImageRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [RISK, CVE.when(has_cve="true")]
    )
