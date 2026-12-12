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
from cartography.models.ontology.labels import IMAGE_MANIFEST_LIST


@dataclass(frozen=True)
class OCIRegistryImageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and manifest digest joined by `@`, such as `registry.example.com@sha256:...`. The registry ID keeps an image pushed to two registries as two nodes.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Content-addressable digest of the image manifest or manifest list.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Pull location of a repository that holds the image, without a tag or digest. When several repositories in the registry hold the same digest, this names one of them.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type",
        description="OCI or Docker media type of the manifest.",
    )
    schema_version: PropertyRef = PropertyRef(
        "schema_version",
        description="Manifest schema version.",
    )
    type: PropertyRef = PropertyRef(
        "type",
        extra_index=True,
        description="`image` for a platform image, or `manifest_list` for an image index or Docker manifest list.",
    )
    architecture: PropertyRef = PropertyRef(
        "architecture",
        description="CPU architecture from the image config, such as `amd64`.",
    )
    os: PropertyRef = PropertyRef(
        "os",
        description="Operating system from the image config, such as `linux`.",
    )
    variant: PropertyRef = PropertyRef(
        "variant",
        description="CPU architecture variant from the image config, such as `v8`.",
    )
    source_uri: PropertyRef = PropertyRef(
        "source_uri",
        extra_index=True,
        description="Normalized source repository URL from the `org.opencontainers.image.source` label of the image config, or from the manifest annotation of the same name when the config has no such label.",
    )
    source_path_uri: PropertyRef = PropertyRef(
        "source_path_uri",
        description="URL of the branch, folder, or file that the `org.opencontainers.image.source` value names, from the config label or the manifest annotation, when the value is not the repository URL itself.",
    )
    source_revision: PropertyRef = PropertyRef(
        "source_revision",
        description="Source revision from the `org.opencontainers.image.revision` label of the image config, or from the manifest annotation of the same name when the config has no such label.",
    )
    label_provenance_version: PropertyRef = PropertyRef(
        "label_provenance_version",
        description="Version of the config-label provenance extraction last applied to the image. Cartography compares it with the current version to decide whether to read the image config again.",
    )
    child_image_digests: PropertyRef = PropertyRef(
        "child_image_digests",
        description="Digests of the platform images that a manifest list contains, excluding attestation manifests.",
    )
    layer_diff_ids: PropertyRef = PropertyRef(
        "layer_diff_ids",
        description="Ordered uncompressed layer digests from the image config.",
    )
    head_layer_diff_id: PropertyRef = PropertyRef(
        "head_layer_diff_id",
        description="Uncompressed digest of the first, base layer.",
    )
    tail_layer_diff_id: PropertyRef = PropertyRef(
        "tail_layer_diff_id",
        description="Uncompressed digest of the last, topmost layer.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `OCIRegistry` that holds the image.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryToImageRel(CartographyRelSchema):
    """Links the registry to an image it holds."""

    target_node_label: str = "OCIRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OCIRegistryImageRelProperties = OCIRegistryImageRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageContainsImageRel(CartographyRelSchema):
    """Links a manifest list to each platform image it contains."""

    target_node_label: str = "OCIRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "digest": PropertyRef("child_image_digests", one_to_many=True),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONTAINS_IMAGE"
    properties: OCIRegistryImageRelProperties = OCIRegistryImageRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageToLayerRel(CartographyRelSchema):
    """Links a platform image to each of its layers."""

    target_node_label: str = "OCIRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "diff_id": PropertyRef("layer_diff_ids", one_to_many=True),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_LAYER"
    properties: OCIRegistryImageRelProperties = OCIRegistryImageRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageToHeadLayerRel(CartographyRelSchema):
    """Links a platform image to its first, base layer."""

    target_node_label: str = "OCIRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "diff_id": PropertyRef("head_layer_diff_id"),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HEAD"
    properties: OCIRegistryImageRelProperties = OCIRegistryImageRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageToTailLayerRel(CartographyRelSchema):
    """Links a platform image to its last, topmost layer."""

    target_node_label: str = "OCIRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "diff_id": PropertyRef("tail_layer_diff_id"),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "TAIL"
    properties: OCIRegistryImageRelProperties = OCIRegistryImageRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageSchema(CartographyNodeSchema):
    """
    A platform image or a manifest list in an OCI registry, keyed by digest.
    Platform images carry the `Image` label and manifest lists carry the
    `ImageManifestList` label, so runtime containers that report a matching
    digest resolve to them like images in any other registry.
    """

    label: str = "OCIRegistryImage"
    properties: OCIRegistryImageNodeProperties = OCIRegistryImageNodeProperties()
    sub_resource_relationship: OCIRegistryToImageRel = OCIRegistryToImageRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            OCIRegistryImageContainsImageRel(),
            OCIRegistryImageToLayerRel(),
            OCIRegistryImageToHeadLayerRel(),
            OCIRegistryImageToTailLayerRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [
            IMAGE.when(type="image"),
            IMAGE_MANIFEST_LIST.when(type="manifest_list"),
        ],
    )
