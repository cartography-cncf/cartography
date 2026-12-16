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
class OCIRegistryImageTagNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "uri",
        description="Tag reference, such as `registry.example.com/team/app:v1.2.0`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Tag name, such as `v1.2.0`.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Tag reference that pulls the tagged image.",
    )
    repository_uri: PropertyRef = PropertyRef(
        "repository_uri",
        description="Pull location of the repository that holds the tag.",
    )
    digest: PropertyRef = PropertyRef(
        "digest",
        extra_index=True,
        description="Digest of the manifest the tag pointed to when Cartography synced it.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        description="ID of the `OCIRegistry` that holds the tag.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryImageTagRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryToImageTagRel(CartographyRelSchema):
    """Links the registry to a tag it holds."""

    target_node_label: str = "OCIRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OCIRegistryImageTagRelProperties = OCIRegistryImageTagRelProperties()


@dataclass(frozen=True)
class OCIRegistryRepositoryToImageTagRel(CartographyRelSchema):
    """Links a repository to one of its tags."""

    target_node_label: str = "OCIRegistryRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("repository_uri")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "REPO_IMAGE"
    properties: OCIRegistryImageTagRelProperties = OCIRegistryImageTagRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageTagToImageRel(CartographyRelSchema):
    """Links a tag to the image or manifest list it points to."""

    target_node_label: str = "OCIRegistryImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "digest": PropertyRef("digest"),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IMAGE"
    properties: OCIRegistryImageTagRelProperties = OCIRegistryImageTagRelProperties()


@dataclass(frozen=True)
class OCIRegistryImageTagSchema(CartographyNodeSchema):
    """
    A tag in an OCI registry repository. Cartography resolves each tag to the
    digest it points to, so a tag that moves links to its new image on the next
    sync.
    """

    label: str = "OCIRegistryImageTag"
    properties: OCIRegistryImageTagNodeProperties = OCIRegistryImageTagNodeProperties()
    sub_resource_relationship: OCIRegistryToImageTagRel = OCIRegistryToImageTagRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            OCIRegistryRepositoryToImageTagRel(),
            OCIRegistryImageTagToImageRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_TAG])
