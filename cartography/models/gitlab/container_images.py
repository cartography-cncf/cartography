"""
GitLab Container Image Schema

Represents container images stored in GitLab container registries.
Images are identified by their digest (sha256:...) and can be referenced by multiple tags.
Manifest lists (multi-architecture images) contain references to platform-specific images.

See: https://docs.gitlab.com/ee/user/packages/container_registry/
"""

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
class GitLabContainerImageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "digest",
        description="Content-addressable container image digest.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Content-addressable container image digest.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="URI, without a tag or digest, of one container registry repository that holds the image. An image is keyed by its digest, so when several repositories hold it, this is the one synced last. The tags that point to a tagged image record each repository that holds it.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type",
        description="OCI or Docker media type of the image manifest.",
    )
    schema_version: PropertyRef = PropertyRef(
        "schema_version",
        description="Container image manifest schema version.",
    )
    type: PropertyRef = PropertyRef(
        "type",
        extra_index=True,
        description="Image type: image, manifest_list, attestation, or artifact (such as a Helm chart).",
    )
    architecture: PropertyRef = PropertyRef(
        "architecture",
        description="CPU architecture from the image config.",
    )
    os: PropertyRef = PropertyRef(
        "os",
        description="Operating system from the image config.",
    )
    variant: PropertyRef = PropertyRef(
        "variant",
        description="CPU architecture variant from the image config.",
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        extra_index=True,
        description="Normalized source repository URL extracted from image provenance.",
    )
    source_revision: PropertyRef = PropertyRef(
        "source_revision",
        description="Source revision extracted from image provenance.",
    )
    source_path_uri: PropertyRef = PropertyRef(
        "source_path_uri",
        description="URL of the branch, folder or file inside the source repository that the image's `org.opencontainers.image.source` label names, e.g. `https://github.com/owner/repo/tree/main/services/api`. Set only when the label is not the repository URL itself. Cleared when an attestation supplies the source, because the label may name another repository.",
    )
    source_file: PropertyRef = PropertyRef(
        "source_file",
        description="Source definition file extracted from image provenance.",
    )
    label_provenance_version: PropertyRef = PropertyRef(
        "label_provenance_version",
        description="Version of the image-config label provenance extraction last applied to this image. Images below the current version have their config re-read once.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference extracted from image provenance.",
    )
    parent_image_digest: PropertyRef = PropertyRef(
        "parent_image_digest",
        description="Parent image digest extracted from image provenance.",
    )
    child_image_digests: PropertyRef = PropertyRef(
        "child_image_digests",
        description="Digests of platform-specific images contained by a manifest list.",
    )
    # Layer diff IDs from the image config (used for Dockerfile matching and layer relationships)
    layer_diff_ids: PropertyRef = PropertyRef(
        "layer_diff_ids",
        description="Ordered uncompressed layer digests that compose the image.",
    )
    head_layer_diff_id: PropertyRef = PropertyRef(
        "head_layer_diff_id",
        description="Uncompressed digest of the first base layer.",
    )
    tail_layer_diff_id: PropertyRef = PropertyRef(
        "tail_layer_diff_id",
        description="Uncompressed digest of the final topmost layer.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageToOrgRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageToOrgRel(CartographyRelSchema):
    """
    Sub-resource relationship from GitLabContainerImage to GitLabOrganization.
    Images are scoped to organizations for cleanup and to allow cross-project deduplication.
    """

    target_node_label: str = "GitLabOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("org_id", set_in_kwargs=True),
            "gitlab_url": PropertyRef("gitlab_url", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: GitLabContainerImageToOrgRelProperties = (
        GitLabContainerImageToOrgRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageContainsImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageContainsImageRel(CartographyRelSchema):
    """
    Relationship from a manifest list to its platform-specific child images.
    Only applies to images with type="manifest_list".
    """

    target_node_label: str = "GitLabContainerImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("child_image_digests", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS_IMAGE"
    properties: GitLabContainerImageContainsImageRelProperties = (
        GitLabContainerImageContainsImageRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageToLayerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageToLayerRel(CartographyRelSchema):
    """
    Relationship from an image to its constituent layers.
    Only applies to images with type="image" (not manifest lists).
    Layers are ordered using NEXT relationships and layer_diff_ids array on the image.
    """

    target_node_label: str = "GitLabContainerImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("layer_diff_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_LAYER"
    properties: GitLabContainerImageToLayerRelProperties = (
        GitLabContainerImageToLayerRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageToHeadLayerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageToHeadLayerRel(CartographyRelSchema):
    """
    Relationship from an image to its first (base) layer.
    Direction: (GitLabContainerImage)-[:HEAD]->(GitLabContainerImageLayer)
    """

    target_node_label: str = "GitLabContainerImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("head_layer_diff_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HEAD"
    properties: GitLabContainerImageToHeadLayerRelProperties = (
        GitLabContainerImageToHeadLayerRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageToTailLayerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageToTailLayerRel(CartographyRelSchema):
    """
    Relationship from an image to its last (topmost) layer.
    Direction: (GitLabContainerImage)-[:TAIL]->(GitLabContainerImageLayer)
    """

    target_node_label: str = "GitLabContainerImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("tail_layer_diff_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "TAIL"
    properties: GitLabContainerImageToTailLayerRelProperties = (
        GitLabContainerImageToTailLayerRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageToParentImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    from_attestation: PropertyRef = PropertyRef(
        "from_attestation",
        description="Whether the parent image was identified from an attestation.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference reported by provenance.",
    )
    confidence: PropertyRef = PropertyRef(
        "confidence",
        description="Confidence score for the parent image match.",
    )


@dataclass(frozen=True)
class GitLabContainerImageToParentImageRel(CartographyRelSchema):
    """
    Relationship from a GitLabContainerImage to its parent/base image.
    """

    target_node_label: str = "GitLabContainerImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("parent_image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "BUILT_FROM"
    properties: GitLabContainerImageToParentImageRelProperties = (
        GitLabContainerImageToParentImageRelProperties()
    )


@dataclass(frozen=True)
class GitLabContainerImageSchema(CartographyNodeSchema):
    """A digest-addressed container image or multi-architecture manifest list."""

    label: str = "GitLabContainerImage"
    properties: GitLabContainerImageNodeProperties = (
        GitLabContainerImageNodeProperties()
    )
    sub_resource_relationship: GitLabContainerImageToOrgRel = (
        GitLabContainerImageToOrgRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            GitLabContainerImageContainsImageRel(),
            GitLabContainerImageToLayerRel(),
            GitLabContainerImageToHeadLayerRel(),
            GitLabContainerImageToTailLayerRel(),
            GitLabContainerImageToParentImageRel(),
        ],
    )
    # Add generic ontology labels for cross-registry querying
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            IMAGE.when(type="image"),
            IMAGE_ATTESTATION.when(type="attestation"),
            IMAGE_MANIFEST_LIST.when(type="manifest_list"),
        ],
    )


@dataclass(frozen=True)
class GitLabContainerImageProvenanceNodeProperties(CartographyNodeProperties):
    """
    Minimal property set for provenance-only updates on existing GitLabContainerImage nodes.
    """

    id: PropertyRef = PropertyRef(
        "digest",
        description="Content-addressable container image digest.",
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        extra_index=True,
        description="Normalized source repository URL extracted from image provenance.",
    )
    source_revision: PropertyRef = PropertyRef(
        "source_revision",
        description="Source revision extracted from image provenance.",
    )
    # Attestation rows never carry this key, so loading them clears the property.
    source_path_uri: PropertyRef = PropertyRef(
        "source_path_uri",
        description="URL of the branch, folder or file inside the source repository that the image's `org.opencontainers.image.source` label names, e.g. `https://github.com/owner/repo/tree/main/services/api`. Set only when the label is not the repository URL itself. Cleared when an attestation supplies the source, because the label may name another repository.",
    )
    source_file: PropertyRef = PropertyRef(
        "source_file",
        description="Source definition file extracted from image provenance.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference extracted from image provenance.",
    )
    parent_image_digest: PropertyRef = PropertyRef(
        "parent_image_digest",
        description="Parent image digest extracted from image provenance.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageProvenanceSchema(CartographyNodeSchema):
    """Build provenance attached to an image already present in the graph."""

    label: str = "GitLabContainerImage"
    properties: GitLabContainerImageProvenanceNodeProperties = (
        GitLabContainerImageProvenanceNodeProperties()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            GitLabContainerImageToParentImageRel(),
        ],
    )


@dataclass(frozen=True)
class GitLabContainerImageParentProvenanceNodeProperties(CartographyNodeProperties):
    """
    Parent-image provenance for an attestation that names no source, so the image's
    label-derived source fields are left in place.
    """

    id: PropertyRef = PropertyRef(
        "digest",
        description="Content-addressable container image digest.",
    )
    parent_image_uri: PropertyRef = PropertyRef(
        "parent_image_uri",
        description="Parent image reference extracted from image provenance.",
    )
    parent_image_digest: PropertyRef = PropertyRef(
        "parent_image_digest",
        description="Parent image digest extracted from image provenance.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitLabContainerImageParentProvenanceSchema(CartographyNodeSchema):
    """Parent-image provenance attached to an image already present in the graph."""

    label: str = "GitLabContainerImage"
    properties: GitLabContainerImageParentProvenanceNodeProperties = (
        GitLabContainerImageParentProvenanceNodeProperties()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            GitLabContainerImageToParentImageRel(),
        ],
    )
