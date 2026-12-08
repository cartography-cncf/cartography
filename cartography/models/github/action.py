"""
GitHub Action schema definition.

Represents third-party GitHub Actions used in workflows.
"""

from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class GitHubActionNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Organization URL and the raw `uses` reference, joined by a colon. A "
            "repository-local action uses the repository URL instead, because "
            "the action belongs to one repository."
        ),
    )
    uses: PropertyRef = PropertyRef(
        "uses",
        extra_index=True,
        description="Raw `uses` reference from the workflow, such as `actions/checkout@v4`.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    owner: PropertyRef = PropertyRef(
        "owner",
        extra_index=True,
        description="Owner of the referenced action repository, when applicable.",
    )
    name: PropertyRef = PropertyRef(
        "name", extra_index=True, description="Action name or local action path."
    )
    version: PropertyRef = PropertyRef(
        "version", description="Tag, branch, or commit reference used by the workflow."
    )
    is_pinned: PropertyRef = PropertyRef(
        "is_pinned",
        extra_index=True,
        description="Whether the action is pinned to a full commit SHA.",
    )
    is_local: PropertyRef = PropertyRef(
        "is_local",
        extra_index=True,
        description="Whether the workflow references a repository-local action.",
    )
    full_name: PropertyRef = PropertyRef(
        "full_name", description="Action repository name in `owner/name` form."
    )


@dataclass(frozen=True)
class GitHubActionToOrgRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitHubActionToOrgRel(CartographyRelSchema):
    """
    Sub-resource relationship from action to organization.

    This uses org as the sub-resource so that cleanup is scoped to the organization.
    """

    target_node_label: str = "GitHubOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("org_url", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: GitHubActionToOrgRelProperties = GitHubActionToOrgRelProperties()


@dataclass(frozen=True)
class GitHubActionToWorkflowRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class GitHubActionToWorkflowRel(CartographyRelSchema):
    """Relationship from action to the workflow that uses it."""

    target_node_label: str = "GitHubWorkflow"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("workflow_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "USES_ACTION"
    properties: GitHubActionToWorkflowRelProperties = (
        GitHubActionToWorkflowRelProperties()
    )


@dataclass(frozen=True)
class GitHubActionSchema(CartographyNodeSchema):
    """
    Schema for GitHub Actions used in workflows.

    Uses GitHubOrganization as the sub-resource for cleanup scoping.
    The relationship to GitHubWorkflow is in other_relationships. Every workflow in
    an organization that references the same action shares one node, and the node
    ID starts with the organization URL so that organizations on different GitHub
    hosts keep their own nodes.
    """

    label: str = "GitHubAction"
    properties: GitHubActionNodeProperties = GitHubActionNodeProperties()
    sub_resource_relationship: GitHubActionToOrgRel = GitHubActionToOrgRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [GitHubActionToWorkflowRel()],
    )
