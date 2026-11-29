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
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class OpenAIUserNodeProperties(CartographyNodeProperties):
    object: PropertyRef = PropertyRef(
        "object",
        description='Object type, always "organization.user".',
    )
    id: PropertyRef = PropertyRef("id", description="OpenAI user ID.")
    name: PropertyRef = PropertyRef("name", description="User name.")
    email: PropertyRef = PropertyRef(
        "email",
        extra_index=True,
        description="User email address.",
    )
    role: PropertyRef = PropertyRef(
        "role",
        set_by_analysis=True,
        description="Highest-privilege role across the user's organizations: owner outranks reader. Each organization's role is on its RESOURCE relationship.",
    )
    added_at: PropertyRef = PropertyRef(
        "added_at",
        set_by_analysis=True,
        description="Earliest Unix timestamp, in seconds, at which the user joined one of their organizations. Each organization's timestamp is on its RESOURCE relationship.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OpenAIUserToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    role: PropertyRef = PropertyRef("role", description="Organization role.")
    added_at: PropertyRef = PropertyRef(
        "added_at",
        description="Unix timestamp in seconds when the user joined the organization.",
    )


@dataclass(frozen=True)
# (:OpenAIOrganization)-[:RESOURCE]->(:OpenAIUser)
class OpenAIUserToOrganizationRel(CartographyRelSchema):
    """The organization contains the user."""

    target_node_label: str = "OpenAIOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OpenAIUserToOrganizationRelProperties = (
        OpenAIUserToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class OpenAIUserSchema(CartographyNodeSchema):
    """A user account, held by each OpenAI organization the user belongs to."""

    label: str = "OpenAIUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [USER_ACCOUNT]
    )  # UserAccount label is used for ontology mapping
    properties: OpenAIUserNodeProperties = OpenAIUserNodeProperties()
    sub_resource_relationship: OpenAIUserToOrganizationRel = (
        OpenAIUserToOrganizationRel()
    )
    shared_across_sub_resources: bool = True
