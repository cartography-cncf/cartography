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
class HarborRepositoryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "uri",
        description="Pull location of the repository, such as `harbor.example.com/library/nginx`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Repository name, including the project, such as `library/nginx`.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Pull location of the repository, without a tag or digest.",
    )
    description: PropertyRef = PropertyRef(
        "description",
        description="Repository description.",
    )
    project_name: PropertyRef = PropertyRef(
        "project_name",
        description="Name of the project that holds the repository.",
    )
    artifact_count: PropertyRef = PropertyRef(
        "artifact_count",
        description="Number of artifacts in the repository, including ones that are not images.",
    )
    pull_count: PropertyRef = PropertyRef(
        "pull_count",
        description="Number of times that artifacts in the repository were pulled.",
    )
    created_at: PropertyRef = PropertyRef(
        "creation_time",
        description="When the repository was created.",
    )
    updated_at: PropertyRef = PropertyRef(
        "update_time",
        description="When the repository was last changed.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="ID of the `HarborRegistry` that holds the repository.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRepositoryRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class HarborRegistryToRepositoryRel(CartographyRelSchema):
    """Links the Harbor registry to a repository it holds."""

    target_node_label: str = "HarborRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: HarborRepositoryRelProperties = HarborRepositoryRelProperties()


@dataclass(frozen=True)
class HarborProjectToRepositoryRel(CartographyRelSchema):
    """Links a project to one of its repositories."""

    target_node_label: str = "HarborProject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("project_uri")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: HarborRepositoryRelProperties = HarborRepositoryRelProperties()


@dataclass(frozen=True)
class HarborRepositorySchema(CartographyNodeSchema):
    """
    A repository in a Harbor project.
    """

    label: str = "HarborRepository"
    properties: HarborRepositoryNodeProperties = HarborRepositoryNodeProperties()
    sub_resource_relationship: HarborRegistryToRepositoryRel = (
        HarborRegistryToRepositoryRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            HarborProjectToRepositoryRel(),
        ],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([CONTAINER_REGISTRY])
