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
