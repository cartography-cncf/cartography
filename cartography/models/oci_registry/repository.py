from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import CONTAINER_REGISTRY


@dataclass(frozen=True)
class OCIRegistryRepositoryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "uri",
        description="Pull location of the repository: the registry host and the repository name, such as `registry.example.com/team/app`.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Repository name within the registry, such as `team/app`.",
    )
    uri: PropertyRef = PropertyRef(
        "uri",
        extra_index=True,
        description="Pull location of the repository, without a tag or digest.",
    )
    registry_id: PropertyRef = PropertyRef(
        "REGISTRY_ID",
        set_in_kwargs=True,
        description="ID of the `OCIRegistry` that holds the repository.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryToRepositoryRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistryToRepositoryRel(CartographyRelSchema):
    """Links the registry to a repository it holds."""

    target_node_label: str = "OCIRegistry"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REGISTRY_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OCIRegistryToRepositoryRelProperties = (
        OCIRegistryToRepositoryRelProperties()
    )


@dataclass(frozen=True)
class OCIRegistryRepositorySchema(CartographyNodeSchema):
    """
    A repository in an OCI registry. Cartography lists repositories with the
    registry's `/v2/_catalog` endpoint. When a list of repositories is
    configured, Cartography syncs that list instead and does not call the catalog.
    """

    label: str = "OCIRegistryRepository"
    properties: OCIRegistryRepositoryNodeProperties = (
        OCIRegistryRepositoryNodeProperties()
    )
    sub_resource_relationship: OCIRegistryToRepositoryRel = OCIRegistryToRepositoryRel()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([CONTAINER_REGISTRY])
