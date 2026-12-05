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
class AzureContainerRegistryImageLayerNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "diff_id",
        description="Uncompressed layer digest used as the stable identifier.",
    )
    diff_id: PropertyRef = PropertyRef(
        "diff_id",
        extra_index=True,
        description="Uncompressed layer digest from the image config's `rootfs.diff_ids`.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Compressed layer digest from the image manifest.",
    )
    media_type: PropertyRef = PropertyRef(
        "media_type", description="OCI or Docker media type of the compressed layer."
    )
    size: PropertyRef = PropertyRef(
        "size", description="Compressed layer size in bytes."
    )
    is_empty: PropertyRef = PropertyRef(
        "is_empty", description="Whether the layer makes no filesystem changes."
    )
    history: PropertyRef = PropertyRef(
        "history",
        description="The `created_by` command from the image config that created the layer. Used for Dockerfile matching.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the layer as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerRegistryImageLayerRelProperties = (
        AzureContainerRegistryImageLayerRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerToNextRel(CartographyRelSchema):
    """The layer comes directly before the next layer in some image."""

    target_node_label: str = "AzureContainerRegistryImageLayer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"diff_id": PropertyRef("next_diff_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "NEXT"
    properties: AzureContainerRegistryImageLayerRelProperties = (
        AzureContainerRegistryImageLayerRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerSchema(CartographyNodeSchema):
    """A filesystem layer of an image in Azure Container Registry, keyed by its uncompressed digest and shared by every image built on it."""

    label: str = "AzureContainerRegistryImageLayer"
    properties: AzureContainerRegistryImageLayerNodeProperties = (
        AzureContainerRegistryImageLayerNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryImageLayerToSubscriptionRel = (
        AzureContainerRegistryImageLayerToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AzureContainerRegistryImageLayerToNextRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_LAYER])


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerNodeSchema(CartographyNodeSchema):
    """A filesystem layer of an image in Azure Container Registry, keyed by its uncompressed digest and shared by every image built on it."""

    # Implementation note:
    # Loads layer nodes without NEXT, which AzureContainerRegistryImageLayerNextRelSchema
    # loads one pair per row. AzureContainerRegistryImageLayerSchema keeps NEXT so
    # cleanup removes stale edges.

    label: str = "AzureContainerRegistryImageLayer"
    properties: AzureContainerRegistryImageLayerNodeProperties = (
        AzureContainerRegistryImageLayerNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryImageLayerToSubscriptionRel = (
        AzureContainerRegistryImageLayerToSubscriptionRel()
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_LAYER])


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerRelLoadProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "diff_id",
        description="Uncompressed layer digest used as the stable identifier.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageLayerNextRelSchema(CartographyNodeSchema):
    """A filesystem layer of an image in Azure Container Registry, keyed by its uncompressed digest and shared by every image built on it."""

    # Implementation note:
    # A shared base layer comes before a different layer in every image built on
    # it, and one row holding that whole list exceeds Neo4j's per-transaction
    # memory limit, so NEXT loads one (layer, next layer) pair per row.

    label: str = "AzureContainerRegistryImageLayer"
    properties: AzureContainerRegistryImageLayerRelLoadProperties = (
        AzureContainerRegistryImageLayerRelLoadProperties()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AzureContainerRegistryImageLayerToNextRel()],
    )
