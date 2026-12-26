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
from cartography.models.ontology.labels import CONTAINER


@dataclass(frozen=True)
class AzureContainerAppContainerProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Identifier derived from the container app ID and the container name.",
    )
    name: PropertyRef = PropertyRef(
        "name", description="Name of the container in the app template."
    )
    app_id: PropertyRef = PropertyRef(
        "app_id", description="Full Azure resource ID of the parent container app."
    )
    init_container: PropertyRef = PropertyRef(
        "init_container",
        description="`True` for an init container, which runs to completion before the app containers start.",
    )
    image: PropertyRef = PropertyRef(
        "image", description="Container image reference configured in the template."
    )
    image_digest: PropertyRef = PropertyRef(
        "image_digest",
        description="Digest parsed from the image reference when it is pinned by digest; `None` for tag-only references.",
    )
    image_tag_uri: PropertyRef = PropertyRef(
        "image_tag_uri",
        description="Tag the image reference pulls, as `<registry>/<repository>:<tag>` with an omitted tag written as `latest`; `None` when the reference is pinned by digest.",
    )
    architecture: PropertyRef = PropertyRef(
        "architecture",
        description="CPU architecture. Always `amd64`: Azure Container Apps runs only linux/amd64 images.",
    )
    architecture_normalized: PropertyRef = PropertyRef(
        "architecture_normalized",
        description="Normalized architecture value. Always `amd64`.",
    )
    os_normalized: PropertyRef = PropertyRef(
        "os_normalized",
        description="Operating system of the container. Always `linux`: Azure Container Apps runs only Linux containers. `RESOLVED_IMAGE` uses it with `architecture_normalized` to pick the platform image from a manifest list.",
    )
    architecture_source: PropertyRef = PropertyRef(
        "architecture_source",
        description="How the architecture was determined. Always `platform_requirement`.",
    )
    cpu: PropertyRef = PropertyRef(
        "cpu", description="CPU cores allocated to the container."
    )
    memory: PropertyRef = PropertyRef(
        "memory",
        description="Memory allocated to the container, such as `0.5Gi`.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToSubscriptionRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the container app container as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerAppContainerToSubscriptionRelProperties = (
        AzureContainerAppContainerToSubscriptionRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToAppWorkloadParentRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToAppWorkloadParentRel(CartographyRelSchema):
    """A container runs within an Azure container app."""

    target_node_label: str = "AzureContainerApp"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("app_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "WORKLOAD_PARENT"
    properties: AzureContainerAppContainerToAppWorkloadParentRelProperties = (
        AzureContainerAppContainerToAppWorkloadParentRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToECRImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToECRImageRel(CartographyRelSchema):
    """A container app container uses an Amazon ECR image with the same digest."""

    target_node_label: str = "AWSECRImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToECRImageRelProperties = (
        AzureContainerAppContainerToECRImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToGitLabContainerImageRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToGitLabContainerImageRel(CartographyRelSchema):
    """A container app container uses a GitLab container image with the same digest."""

    target_node_label: str = "GitLabContainerImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToGitLabContainerImageRelProperties = (
        AzureContainerAppContainerToGitLabContainerImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToOCIRegistryImageRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToOCIRegistryImageRel(CartographyRelSchema):
    """A container app container uses an OCI Distribution registry container image with the same digest."""

    target_node_label: str = "OCIRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToOCIRegistryImageRelProperties = (
        AzureContainerAppContainerToOCIRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToHarborImageRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToHarborImageRel(CartographyRelSchema):
    """A container app container uses a Harbor registry container image with the same digest."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToHarborImageRelProperties = (
        AzureContainerAppContainerToHarborImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToGCPArtifactRegistryImageRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToGCPArtifactRegistryImageRel(CartographyRelSchema):
    """A container app container uses a Google Artifact Registry image with the same digest."""

    target_node_label: str = "GCPArtifactRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToGCPArtifactRegistryImageRelProperties = (
        AzureContainerAppContainerToGCPArtifactRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToGitHubContainerImageRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToGitHubContainerImageRel(CartographyRelSchema):
    """A container app container uses a GitHub container image with the same digest."""

    target_node_label: str = "GitHubContainerImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToGitHubContainerImageRelProperties = (
        AzureContainerAppContainerToGitHubContainerImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerToAzureContainerRegistryImageRelProperties(
    CartographyRelProperties
):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppContainerToAzureContainerRegistryImageRel(CartographyRelSchema):
    """A container app container uses an Azure Container Registry image with the same digest."""

    target_node_label: str = "AzureContainerRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"digest": PropertyRef("image_digest")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_IMAGE"
    properties: AzureContainerAppContainerToAzureContainerRegistryImageRelProperties = (
        AzureContainerAppContainerToAzureContainerRegistryImageRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppContainerSchema(CartographyNodeSchema):
    """A container declared in the template of an Azure container app."""

    label: str = "AzureContainerAppContainer"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([CONTAINER])
    properties: AzureContainerAppContainerProperties = (
        AzureContainerAppContainerProperties()
    )
    sub_resource_relationship: AzureContainerAppContainerToSubscriptionRel = (
        AzureContainerAppContainerToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AzureContainerAppContainerToAppWorkloadParentRel(),
            AzureContainerAppContainerToECRImageRel(),
            AzureContainerAppContainerToGitLabContainerImageRel(),
            AzureContainerAppContainerToOCIRegistryImageRel(),
            AzureContainerAppContainerToHarborImageRel(),
            AzureContainerAppContainerToGCPArtifactRegistryImageRel(),
            AzureContainerAppContainerToGitHubContainerImageRel(),
            AzureContainerAppContainerToAzureContainerRegistryImageRel(),
        ],
    )
