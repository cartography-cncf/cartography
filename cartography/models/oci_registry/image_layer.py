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
from cartography.models.ontology.labels import IMAGE_LAYER


@dataclass(frozen=True)
class OCIRegistryImageLayerNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and uncompressed layer digest joined by `@`.",
    )
    diff_id: PropertyRef = PropertyRef(
        "diff_id",
        extra_index=True,
        description="Uncompressed layer digest from the image config, which matches the same layer in other registries.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Compressed layer digest from the image manifest.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type",
        description="OCI or Docker media type of the compressed layer.",
    )
    size: PropertyRef = PropertyRef(
        "size",
        description="Compressed layer size in bytes.",
    )
    is_empty: PropertyRef = PropertyRef(
        "is_empty",
        description="Whether the layer represents an empty filesystem change.",
    )
    history: PropertyRef = PropertyRef(
        "history",
        description="Build command that created the layer, from the image config history.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        description="ID of the `OCIRegistry` that holds the layer.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryImageLayerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryToImageLayerRel(CartographyRelSchema):
    """Links the registry to a layer that one of its images uses."""

    target_node_label: str = "OCIRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OCIRegistryImageLayerRelProperties = (
        OCIRegistryImageLayerRelProperties()
    )


@dataclass(frozen=True)
class OCIRegistryImageLayerToNextRel(CartographyRelSchema):
    """Links a layer to the layer stacked on it in at least one image."""

    target_node_label: str = "OCIRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "diff_id": PropertyRef("next_diff_ids", one_to_many=True),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "NEXT"
    properties: OCIRegistryImageLayerRelProperties = (
        OCIRegistryImageLayerRelProperties()
    )


@dataclass(frozen=True)
class OCIRegistryImageLayerSchema(CartographyNodeSchema):
    """
    An uncompressed layer of an image in an OCI registry. `NEXT` edges order
    the layers of each image from base to top, and images link to their layers
    through `HAS_LAYER`, `HEAD`, and `TAIL`.
    """

    label: str = "OCIRegistryImageLayer"
    properties: OCIRegistryImageLayerNodeProperties = (
        OCIRegistryImageLayerNodeProperties()
    )
    sub_resource_relationship: OCIRegistryToImageLayerRel = OCIRegistryToImageLayerRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [OCIRegistryImageLayerToNextRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_LAYER])


@dataclass(frozen=True)
class OCIRegistryImageLayerNodeSchema(CartographyNodeSchema):
    """An uncompressed layer of an image in an OCI registry."""

    # NOTE: Loads layer nodes without NEXT. A shared base layer precedes a
    # different layer in every image built on it, so NEXT loads one pair per row
    # through OCIRegistryImageLayerNextRelSchema. OCIRegistryImageLayerSchema keeps
    # NEXT so that cleanup removes stale edges.
    label: str = "OCIRegistryImageLayer"
    properties: OCIRegistryImageLayerNodeProperties = (
        OCIRegistryImageLayerNodeProperties()
    )
    sub_resource_relationship: OCIRegistryToImageLayerRel = OCIRegistryToImageLayerRel()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_LAYER])


@dataclass(frozen=True)
class OCIRegistryImageLayerNextRelLoadProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry ID and uncompressed layer digest joined by `@`.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryImageLayerNextRelSchema(CartographyNodeSchema):
    """An uncompressed layer of an image in an OCI registry."""

    # NOTE: Loads NEXT one (layer, next layer) pair per row, so a base layer
    # shared by many images never sends its whole fan-out in one row.
    label: str = "OCIRegistryImageLayer"
    properties: OCIRegistryImageLayerNextRelLoadProperties = (
        OCIRegistryImageLayerNextRelLoadProperties()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [OCIRegistryImageLayerToNextRel()],
    )
