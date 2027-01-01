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
class HarborImageTagNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "uri",
        description="Tag reference, such as `harbor.example.com/library/nginx:1.27`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Tag name, such as `1.27`.",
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
        description="Digest of the image that the tag pointed to when Cartography synced it.",
    )
    immutable: PropertyRef = PropertyRef(
        "immutable",
        description="Whether a tag immutability rule prevents the tag from being overwritten or deleted.",
    )
    image_pushed_at: PropertyRef = PropertyRef(
        "push_time",
        description="When the tag was pushed.",
    )
    last_pulled_at: PropertyRef = PropertyRef(
        "pull_time",
        description="When the tag was last pulled. Not set when it was never pulled.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` that holds the tag.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborImageTagRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToImageTagRel(CartographyRelSchema):
    """Links the Harbor registry to a tag it holds."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborImageTagRelProperties = HarborImageTagRelProperties()


@dataclass(frozen=True)
class HarborRepositoryToImageTagRel(CartographyRelSchema):
    """Links a repository to one of its tags."""

    target_node_label: str = "HarborRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("repository_uri")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "REPO_IMAGE"
    properties: HarborImageTagRelProperties = HarborImageTagRelProperties()


@dataclass(frozen=True)
class HarborImageTagToImageRel(CartographyRelSchema):
    """Links a tag to the image or manifest list it points to."""

    target_node_label: str = "HarborImage"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "digest": PropertyRef("digest"),
            "registry_id": PropertyRef("REGISTRY_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IMAGE"
    properties: HarborImageTagRelProperties = HarborImageTagRelProperties()


@dataclass(frozen=True)
class HarborImageTagSchema(CartographyNodeSchema):
    """
    A tag in a Harbor repository. Tags on artifacts that are not images, such as Helm
    charts, are not recorded.
    """

    label: str = "HarborImageTag"
    properties: HarborImageTagNodeProperties = HarborImageTagNodeProperties()
    sub_resource_relationship: HarborRegistryToImageTagRel = (
        HarborRegistryToImageTagRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborRepositoryToImageTagRel(),
            HarborImageTagToImageRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([IMAGE_TAG])
