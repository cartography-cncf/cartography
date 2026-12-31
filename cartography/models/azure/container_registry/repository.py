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
from cartography.models.ontology.labels import CONTAINER_REGISTRY


@dataclass(frozen=True)
class AzureContainerRegistryRepositoryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Repository URI, `<login server>/<repository name>`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Repository name, which can contain `/` separators.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Repository URI, e.g. `myregistry.azurecr.io/team/app`.",
    )
    location: PropertyRef = PropertyRef(
        "location", description="Azure region of the registry hosting the repository."
    )
    registry_id: PropertyRef = PropertyRef(
        "registry_id",
        description="Full Azure resource ID of the registry hosting the repository.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryRepositoryRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryRepositoryToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the registry repository as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerRegistryRepositoryRelProperties = (
        AzureContainerRegistryRepositoryRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryToRepositoryRel(CartographyRelSchema):
    """A container registry hosts the repository."""

    target_node_label: str = "AzureContainerRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("registry_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: AzureContainerRegistryRepositoryRelProperties = (
        AzureContainerRegistryRepositoryRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistryRepositorySchema(CartographyNodeSchema):
    """A named collection of image manifests and tags inside an Azure Container Registry."""

    label: str = "AzureContainerRegistryRepository"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([CONTAINER_REGISTRY])
    properties: AzureContainerRegistryRepositoryNodeProperties = (
        AzureContainerRegistryRepositoryNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryRepositoryToSubscriptionRel = (
        AzureContainerRegistryRepositoryToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AzureContainerRegistryToRepositoryRel()],
    )
