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
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class OpenAIProjectNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="OpenAI project ID.")
    object: PropertyRef = PropertyRef(
        "object",
        description='Object type, always "organization.project".',
    )
    name: PropertyRef = PropertyRef(
        "name",
        description="Project name displayed in reporting.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Unix timestamp when the project was created.",
    )
    archived_at: PropertyRef = PropertyRef(
        "archived_at",
        description="Unix timestamp when the project was archived.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Project status: active or archived.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OpenAIProjectToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:OpenAIOrganization)-[:RESOURCE]->(:OpenAIProject)
class OpenAIProjectToOrganizationRel(CartographyRelSchema):
    """The organization contains the project."""

    target_node_label: str = "OpenAIOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: OpenAIProjectToOrganizationRelProperties = (
        OpenAIProjectToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class OpenAIProjectToUserRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:OpenAIUser)-[:MEMBER_OF]->(:OpenAIProject)
class OpenAIProjectToUserRel(CartographyRelSchema):
    """A user is a member of the project."""

    target_node_label: str = "OpenAIUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("users", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER_OF"
    properties: OpenAIProjectToUserRelProperties = OpenAIProjectToUserRelProperties()


@dataclass(frozen=True)
class OpenAIProjectToUserAdminRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:OpenAIUser)-[:ADMIN_OF]->(:OpenAIProject)
class OpenAIProjectToUserAdminRel(CartographyRelSchema):
    """A user administers the project."""

    target_node_label: str = "OpenAIUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("admins", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "ADMIN_OF"
    properties: OpenAIProjectToUserAdminRelProperties = (
        OpenAIProjectToUserAdminRelProperties()
    )


@dataclass(frozen=True)
class OpenAIProjectSchema(CartographyNodeSchema):
    """
    A project in an OpenAI organization.

    When a project leaves the organization, cleanup removes the project together
    with its API keys and service accounts.
    """

    label: str = "OpenAIProject"
    properties: OpenAIProjectNodeProperties = OpenAIProjectNodeProperties()
    sub_resource_relationship: OpenAIProjectToOrganizationRel = (
        OpenAIProjectToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [OpenAIProjectToUserRel(), OpenAIProjectToUserAdminRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])


@dataclass(frozen=True)
class OpenAIProjectDataRetentionProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="OpenAI project ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    data_retention: PropertyRef = PropertyRef(
        "data_retention",
        description=(
            "Project data retention control: `organization_default` (inherits "
            "the organization's `data_retention`), `none`, `zero_data_retention`, "
            "`modified_abuse_monitoring`, `enhanced_zero_data_retention`, or "
            "`enhanced_modified_abuse_monitoring`. Preserves the last successfully "
            "read value when access fails; null until the first successful read."
        ),
    )


@dataclass(frozen=True)
class OpenAIProjectDataRetentionSchema(CartographyNodeSchema):
    """Project retention properties loaded only after a successful read."""

    label: str = "OpenAIProject"
    properties: OpenAIProjectDataRetentionProperties = (
        OpenAIProjectDataRetentionProperties()
    )
