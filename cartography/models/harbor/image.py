from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import IMAGE
from cartography.models.ontology.labels import IMAGE_MANIFEST_LIST


@dataclass(frozen=True)
class HarborImageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and digest joined by `@`, such as `harbor.example.com@sha256:...`. The registry ID keeps an image pushed to two registries as two nodes.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Content-addressable digest of the image manifest or manifest list.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Pull location of a repository that holds the image, without a tag or digest. When several repositories hold the same digest, this names one of them. `CONTAINS` relationships name them all.",
    )
    type: PropertyRef = PropertyRef(
        "type",
        extra_index=True,
        description="`image` for a platform image, or `manifest_list` for an image index or Docker manifest list.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type",
        description="OCI or Docker media type of the manifest.",
    )
    size_bytes: PropertyRef = PropertyRef(
        "size",
        description="Image size in bytes, as reported by Harbor.",
    )
    architecture: PropertyRef = PropertyRef(
        "architecture",
        description="CPU architecture, such as `amd64`.",
    )
    os: PropertyRef = PropertyRef(
        "os",
        description="Operating system, such as `linux`.",
    )
    variant: PropertyRef = PropertyRef(
        "variant",
        description="CPU architecture variant, such as `v8`, from the manifest list that contains the image.",
    )
    created_at: PropertyRef = PropertyRef(
        "created",
        description="When the image was built, from the image config.",
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        extra_index=True,
        description="Normalized source repository URL from the `org.opencontainers.image.source` label of the image config, or from the manifest annotation of the same name when the config has no such label.",
    )
    source_path_uri: PropertyRef = PropertyRef(
        "source_path_uri",
        description="URL of the branch, folder, or file that the `org.opencontainers.image.source` value names, when the value is not the repository URL itself.",
    )
    source_revision: PropertyRef = PropertyRef(
        "source_revision",
        description="Source revision from the `org.opencontainers.image.revision` label or annotation.",
    )
    child_image_digests: PropertyRef = PropertyRef(
        "child_image_digests",
        description="Digests of the platform images that a manifest list contains, excluding attestation manifests.",
    )
    child_image_variants: PropertyRef = PropertyRef(
        "child_image_variants",
        description="CPU variants in the order of `child_image_digests`. An empty string means the manifest list didn't specify a variant for that digest.",
    )
    scan_status: PropertyRef = PropertyRef(
        "scan_status",
        description="State of the latest vulnerability scan, such as `Success`, `Running`, or `Error`. Not set when Harbor has not scanned the image.",
    )
    scan_severity: PropertyRef = PropertyRef(
        "scan_severity",
        description="Highest severity that the latest scan found, as Harbor reports it.",
    )
    scan_completed_at: PropertyRef = PropertyRef(
        "scan_completed_at",
        description="When the latest scan ended.",
    )
    scanner_name: PropertyRef = PropertyRef(
        "scanner_name",
        description="Name of the scanner that produced the report, such as `Trivy`.",
    )
    scanner_version: PropertyRef = PropertyRef(
        "scanner_version",
        description="Version of that scanner.",
    )
    vulnerability_count: PropertyRef = PropertyRef(
        "vulnerability_count",
        description="Number of vulnerable package and vulnerability pairs in the latest scan.",
    )
    fixable_vulnerability_count: PropertyRef = PropertyRef(
        "fixable_vulnerability_count",
        description="Number of those pairs that a package update fixes.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` that holds the image.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToImageRel(CartographyRelSchema):
    """Links the Harbor registry to an image it holds."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborImageRelProperties = HarborImageRelProperties()


@dataclass(frozen=True)
class HarborImageContainsImageRel(CartographyRelSchema):
    """Links a manifest list to each platform image it contains."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "digest": PropertyRef("child_image_digests", one_to_many=True),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS_IMAGE"
    properties: HarborImageRelProperties = HarborImageRelProperties()


@dataclass(frozen=True)
class HarborImageSchema(CartographyNodeSchema):
    """
    A platform image or a manifest list in a Harbor registry, keyed by digest.
    Platform images carry the `Image` label and manifest lists carry the
    `ImageManifestList` label, so runtime containers that report a matching
    digest resolve to them like images in any other registry. Helm charts,
    signatures, attestations, and other artifacts are not recorded.

    Vulnerability findings and packages attach to platform images only. Harbor's
    report for a manifest list merges the reports of its platform images.
    """

    label: str = "HarborImage"
    properties: HarborImageNodeProperties = HarborImageNodeProperties()
    sub_resource_relationship: HarborRegistryToImageRel = HarborRegistryToImageRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborImageContainsImageRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [IMAGE.when(type="image"), IMAGE_MANIFEST_LIST.when(type="manifest_list")]
    )


@dataclass(frozen=True)
class HarborRepositoryToImageMatchLinkProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)
    image_pushed_at: PropertyRef = PropertyRef(
        "push_time", description="When the image was pushed to this repository."
    )
    last_pulled_at: PropertyRef = PropertyRef(
        "pull_time",
        description="When the image was last pulled from this repository. Not set when it was never pulled.",
    )
    labels: PropertyRef = PropertyRef(
        "labels",
        description="Names of the Harbor labels on the image in this repository.",
    )


@dataclass(frozen=True)
class HarborRepositoryToImageMatchLink(CartographyRelSchema):
    """
    Links a repository to every image it holds, tagged or not. Push and pull
    times are on this relationship because each repository tracks its own.
    """

    # NOTE: A MatchLink, because images load once per digest while this edge
    # exists once per repository that holds the digest, with its own properties.
    source_node_label: str = "HarborRepository"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("repository_uri")},
    )
    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS"
    properties: HarborRepositoryToImageMatchLinkProperties = (
        HarborRepositoryToImageMatchLinkProperties()
    )
