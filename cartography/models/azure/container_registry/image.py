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
from cartography.models.ontology.labels import IMAGE
from cartography.models.ontology.labels import IMAGE_ATTESTATION
from cartography.models.ontology.labels import IMAGE_MANIFEST_LIST


@dataclass(frozen=True)
class AzureContainerRegistryImageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "digest", description="Manifest digest used as the stable identifier."
    )
    digest: PropertyRef = PropertyRef(
        "digest", extra_index=True, description="Manifest digest, `sha256:...`."
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Digest-qualified pullable image URI, `<login server>/<repository>@<digest>`. When the same digest is in several repositories, this is one of them.",
    )
    type: PropertyRef = PropertyRef(
        "type",
        extra_index=True,
        description="Manifest kind: `image`, `manifest_list`, `attestation` for a build attestation, or `artifact` for anything else stored in the registry, such as a Helm chart.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type",
        description="Manifest media type, read only for manifests the registry reports no platform for.",
    )
    architecture: PropertyRef = PropertyRef(
        "architecture",
        description="Normalized CPU architecture of a single-platform image, e.g. `amd64`; `unknown` for an attestation.",
    )
    os: PropertyRef = PropertyRef(
        "os", description="Operating system of a single-platform image."
    )
    variant: PropertyRef = PropertyRef(
        "variant",
        description="Architecture variant of a platform image in a manifest list, such as `v8` for ARM.",
    )
    attestation_type: PropertyRef = PropertyRef(
        "attestation_type",
        description="For an attestation listed in a manifest list, its reference type, such as `attestation-manifest`.",
    )
    attests_digest: PropertyRef = PropertyRef(
        "attests_digest",
        description="For an attestation listed in a manifest list, the digest of the image it attests.",
    )
    size_bytes: PropertyRef = PropertyRef(
        "size_bytes", description="Image size in bytes reported by the registry."
    )
    created_at: PropertyRef = PropertyRef(
        "created_at", description="Timestamp when the manifest was pushed."
    )
    last_updated_at: PropertyRef = PropertyRef(
        "last_updated_at", description="Timestamp when the manifest last changed."
    )
    child_image_digests: PropertyRef = PropertyRef(
        "child_image_digests",
        description="Platform image digests referenced by a manifest list.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the registry image as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryRepositoryToImageRel(CartographyRelSchema):
    """A registry repository holds the image, tagged or not."""

    target_node_label: str = "AzureContainerRegistryRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("repository_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageContainsImageRel(CartographyRelSchema):
    """A manifest list references a platform-specific image."""

    target_node_label: str = "AzureContainerRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("child_image_digests", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS_IMAGE"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageAttestsRel(CartographyRelSchema):
    """An attestation describes the image with the digest it references."""

    target_node_label: str = "AzureContainerRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("attests_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ATTESTS"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageToLayerRel(CartographyRelSchema):
    """The image is built from the layer."""

    target_node_label: str = "AzureContainerRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("layer_diff_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_LAYER"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageToHeadLayerRel(CartographyRelSchema):
    """The layer is the image's base layer."""

    target_node_label: str = "AzureContainerRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("head_layer_diff_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HEAD"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageToTailLayerRel(CartographyRelSchema):
    """The layer is the image's topmost layer."""

    target_node_label: str = "AzureContainerRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("tail_layer_diff_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "TAIL"
    properties: AzureContainerRegistryImageRelProperties = (
        AzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageToParentImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    from_attestation: PropertyRef = PropertyRef(
        "from_attestation",
        description="Whether the parent image came from a provenance attestation.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference as the provenance attestation names it.",
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageToParentImageRel(CartographyRelSchema):
    """The image was built from the parent image its provenance attestation names."""

    target_node_label: str = "AzureContainerRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("parent_image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BUILT_FROM"
    properties: AzureContainerRegistryImageToParentImageRelProperties = (
        AzureContainerRegistryImageToParentImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageEnrichmentNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "digest", description="Manifest digest used as the stable identifier."
    )
    digest: PropertyRef = PropertyRef(
        "digest", extra_index=True, description="Manifest digest, `sha256:...`."
    )
    layer_diff_ids: PropertyRef = PropertyRef(
        "layer_diff_ids",
        description="Ordered uncompressed layer digests from a single-platform image's config.",
    )
    head_layer_diff_id: PropertyRef = PropertyRef(
        "head_layer_diff_id", description="Uncompressed digest of the base layer."
    )
    tail_layer_diff_id: PropertyRef = PropertyRef(
        "tail_layer_diff_id", description="Uncompressed digest of the topmost layer."
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        extra_index=True,
        description="Repository the image was built from, from its provenance attestation or the `org.opencontainers.image.source` config label. Match key for `PACKAGED_FROM`.",
    )
    source_path_uri: PropertyRef = PropertyRef(
        "source_path_uri",
        description="URL of the branch, folder or file inside the source repository that the `org.opencontainers.image.source` label names, e.g. `https://github.com/owner/repo/tree/main/services/api`. Set only when the label is not the repository URL itself, and dropped when the attestation names another repository.",
    )
    source_revision: PropertyRef = PropertyRef(
        "source_revision",
        description="Commit the image was built from, from its provenance attestation or the `org.opencontainers.image.revision` config label.",
    )
    source_file: PropertyRef = PropertyRef(
        "source_file",
        description="Dockerfile path in the source repository, from the provenance attestation.",
    )
    label_provenance_version: PropertyRef = PropertyRef(
        "label_provenance_version",
        description="Version of the config label extraction last applied to the image. An image below the current version has its config read again, except one read at version 1 with no `source_uri`, which has no source label.",
    )
    invocation_uri: PropertyRef = PropertyRef(
        "invocation_uri",
        extra_index=True,
        description="Repository whose CI run built the image, from the provenance attestation. Match key for `PACKAGED_BY`.",
    )
    invocation_workflow: PropertyRef = PropertyRef(
        "invocation_workflow",
        extra_index=True,
        description="Workflow path of the CI run that built the image, e.g. `.github/workflows/build.yml`.",
    )
    invocation_run_number: PropertyRef = PropertyRef(
        "invocation_run_number",
        description="Run number of the CI run that built the image.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference from the provenance attestation.",
    )
    parent_image_digest: PropertyRef = PropertyRef(
        "parent_image_digest",
        description="Parent image digest from the provenance attestation.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageSchema(CartographyNodeSchema):
    """A digest-addressed manifest stored in Azure Container Registry: an image, a manifest list, an attestation or another artifact."""

    label: str = "AzureContainerRegistryImage"
    properties: AzureContainerRegistryImageNodeProperties = (
        AzureContainerRegistryImageNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryImageToSubscriptionRel = (
        AzureContainerRegistryImageToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AzureContainerRegistryRepositoryToImageRel(),
            AzureContainerRegistryImageContainsImageRel(),
            AzureContainerRegistryImageAttestsRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            IMAGE.when(type="image"),
            IMAGE_MANIFEST_LIST.when(type="manifest_list"),
            IMAGE_ATTESTATION.when(type="attestation"),
        ],
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageEnrichmentSchema(CartographyNodeSchema):
    """Layers and build provenance of a single-platform image in Azure Container Registry."""

    # Implementation note:
    # Loaded only for the images whose config this sync read. The registry listing
    # loads AzureContainerRegistryImageSchema every sync, which leaves these
    # properties alone, so an image read in an earlier sync keeps them. Cleanup runs
    # this schema too, to remove stale layer and parent image edges.

    label: str = "AzureContainerRegistryImage"
    properties: AzureContainerRegistryImageEnrichmentNodeProperties = (
        AzureContainerRegistryImageEnrichmentNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryImageToSubscriptionRel = (
        AzureContainerRegistryImageToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AzureContainerRegistryImageToLayerRel(),
            AzureContainerRegistryImageToHeadLayerRel(),
            AzureContainerRegistryImageToTailLayerRel(),
            AzureContainerRegistryImageToParentImageRel(),
        ],
    )
