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
from cartography.models.ontology.labels import IMAGE_TAG


@dataclass(frozen=True)
class AzureContainerRegistryImageTagNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "uri", description="Tag URI used as the stable identifier."
    )
    name: PropertyRef = PropertyRef(
        "name", extra_index=True, description="Tag name, e.g. `latest`."
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Pullable tag URI, `<login server>/<repository>:<tag>`.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Digest of the manifest the tag points to.",
    )
    repository_id: PropertyRef = PropertyRef(
        "repository_id", description="URI of the repository holding the tag."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageTagRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryImageTagToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the registry tag as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerRegistryImageTagRelProperties = (
        AzureContainerRegistryImageTagRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryRepositoryToImageTagRel(CartographyRelSchema):
    """A registry repository holds the tag."""

    target_node_label: str = "AzureContainerRegistryRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("repository_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "REPO_IMAGE"
    properties: AzureContainerRegistryImageTagRelProperties = (
        AzureContainerRegistryImageTagRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageTagToImageRel(CartographyRelSchema):
    """A registry tag points to an image or manifest list."""

    target_node_label: str = "AzureContainerRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IMAGE"
    properties: AzureContainerRegistryImageTagRelProperties = (
        AzureContainerRegistryImageTagRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryImageTagSchema(CartographyNodeSchema):
    """A mutable Azure Container Registry tag that resolves to an image digest."""

    label: str = "AzureContainerRegistryImageTag"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_TAG])
    properties: AzureContainerRegistryImageTagNodeProperties = (
        AzureContainerRegistryImageTagNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryImageTagToSubscriptionRel = (
        AzureContainerRegistryImageTagToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AzureContainerRegistryRepositoryToImageTagRel(),
            AzureContainerRegistryImageTagToImageRel(),
        ],
    )
