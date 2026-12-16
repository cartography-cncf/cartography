from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.devin.relationships import DevinEnterpriseResourceRel
from cartography.models.devin.relationships import DevinOrganizationResourceRel
from cartography.models.devin.relationships import DevinRelProperties
from cartography.models.devin.relationships import DevinUsesGitConnectionRel


@dataclass(frozen=True)
class DevinGitConnectionNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    git_connection_id: PropertyRef = PropertyRef(
        "git_connection_id", extra_index=True, description="Devin Git connection ID."
    )
    name: PropertyRef = PropertyRef("name", description="Connection display name.")
    host: PropertyRef = PropertyRef("host", description="Git provider host.")
    git_provider_type: PropertyRef = PropertyRef(
        "git_provider_type", description="Provider and connection type."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinGitConnectionSchema(CartographyNodeSchema):
    """A Git connection in the Devin enterprise."""

    label: str = "DevinGitConnection"
    properties: DevinGitConnectionNodeProperties = DevinGitConnectionNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()


@dataclass(frozen=True)
class DevinRepositoryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    provider_repository_id: PropertyRef = PropertyRef(
        "provider_repository_id",
        extra_index=True,
        description="Repository ID from the Git provider.",
    )
    connection_key: PropertyRef = PropertyRef(
        "connection_key", description="Enterprise-scoped Git connection graph ID."
    )
    repo_path: PropertyRef = PropertyRef(
        "repo_path", description="Repository path within the Git connection."
    )
    repo_full_name: PropertyRef = PropertyRef(
        "repo_full_name", description="Devin's full repository identifier."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinRepositorySchema(CartographyNodeSchema):
    """A repository visible through one Git connection, not proof of an organization grant."""

    label: str = "DevinRepository"
    properties: DevinRepositoryNodeProperties = DevinRepositoryNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [DevinUsesGitConnectionRel()]
    )


@dataclass(frozen=True)
class DevinRepositoryGrantNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    git_permission_id: PropertyRef = PropertyRef(
        "git_permission_id", extra_index=True, description="Devin Git permission ID."
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization receiving the grant."
    )
    git_connection_id: PropertyRef = PropertyRef(
        "git_connection_id", description="Devin Git connection ID named by the grant."
    )
    repo_path: PropertyRef = PropertyRef(
        "repo_path", description="Path for a repository-specific grant."
    )
    group_prefix: PropertyRef = PropertyRef(
        "group_prefix", description="Group prefix for a group grant."
    )
    prefix_path: PropertyRef = PropertyRef(
        "prefix_path", description="Path prefix reported by Devin."
    )
    depot_path: PropertyRef = PropertyRef(
        "depot_path", description="Depot path reported by Devin."
    )
    read_only: PropertyRef = PropertyRef(
        "read_only",
        description="True for read-only, false for write-enabled, and absent if unreported.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinGrantToRepositoryRel(CartographyRelSchema):
    """An exact repository grant, matched by connection and repository path."""

    target_node_label: str = "DevinRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "connection_key": PropertyRef("connection_key"),
            "repo_path": PropertyRef("repo_path"),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GRANTS_REPOSITORY"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinRepositoryGrantSchema(CartographyNodeSchema):
    """A configured organization grant; prefix and depot grants aren't expanded into effective access."""

    label: str = "DevinRepositoryGrant"
    properties: DevinRepositoryGrantNodeProperties = (
        DevinRepositoryGrantNodeProperties()
    )
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DevinOrganizationResourceRel(),
            DevinUsesGitConnectionRel(),
            DevinGrantToRepositoryRel(),
        ],
    )
