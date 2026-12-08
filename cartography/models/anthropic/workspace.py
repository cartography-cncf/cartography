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
class AnthropicWorkspaceNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Anthropic workspace ID.")
    name: PropertyRef = PropertyRef(
        "name",
        description="Workspace name displayed in reporting.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="RFC 3339 timestamp when the workspace was created.",
    )
    archived_at: PropertyRef = PropertyRef(
        "archived_at",
        description="RFC 3339 timestamp when the workspace was archived.",
    )
    display_color: PropertyRef = PropertyRef(
        "display_color",
        description="Hex color representing the workspace in the Anthropic Console.",
    )
    workspace_geo: PropertyRef = PropertyRef(
        "workspace_geo",
        description="Geographic region where the workspace stores data, such as `us`.",
    )
    default_inference_geo: PropertyRef = PropertyRef(
        "default_inference_geo",
        description="Inference geo used when a request names none: `global` or `us`.",
    )
    allowed_inference_geos: PropertyRef = PropertyRef(
        "allowed_inference_geos",
        description=(
            'Inference geos requests may use, such as `["us"]`. '
            '`["unrestricted"]` allows every geo.'
        ),
    )
    external_key_id: PropertyRef = PropertyRef(
        "external_key_id",
        description=(
            "ID of the customer-managed encryption key (CMEK) that encrypts the "
            "workspace's stored data. Null when the workspace has no CMEK."
        ),
    )
    user_profile_id: PropertyRef = PropertyRef(
        "user_profile_id",
        description=(
            "ID of the user profile every inference request through the workspace "
            "must name. Null when the workspace has none."
        ),
    )
    human_review: PropertyRef = PropertyRef(
        "human_review",
        description=(
            "Enterprise Frontier Safeguards (EFS) human review setting: `enabled` "
            "or `disabled`. Null when the organization isn't enabled for EFS."
        ),
    )
    safeguards_storage: PropertyRef = PropertyRef(
        "safeguards_storage",
        description=(
            "Where the data Anthropic's safeguards retain for the workspace goes: "
            "`external` (customer-owned External Storage) or `internal`. Null when "
            "the organization isn't enabled for EFS."
        ),
    )
    safeguards_external_storage_id: PropertyRef = PropertyRef(
        "safeguards_external_storage_id",
        description="External Storage ID that receives the workspace's safeguards data.",
    )
    transcripts_storage: PropertyRef = PropertyRef(
        "transcripts_storage",
        description=(
            "Where copies of the workspace's transcripts and safety cases go: "
            "`external` (customer-owned External Storage) or `internal` (no copies). "
            "Null when the organization isn't enabled for EFS."
        ),
    )
    transcripts_external_storage_id: PropertyRef = PropertyRef(
        "transcripts_external_storage_id",
        description="External Storage ID that receives the workspace's transcript copies.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AnthropicWorkspaceToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:AnthropicOrganization)-[:RESOURCE]->(:AnthropicWorkspace)
class AnthropicWorkspaceToOrganizationRel(CartographyRelSchema):
    """The organization contains the workspace."""

    target_node_label: str = "AnthropicOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AnthropicWorkspaceToOrganizationRelProperties = (
        AnthropicWorkspaceToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class AnthropicWorkspaceToUserRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:AnthropicUser)-[:MEMBER_OF]->(:AnthropicWorkspace)
class AnthropicWorkspaceToUserRel(CartographyRelSchema):
    """A user is a member of the workspace."""

    target_node_label: str = "AnthropicUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("users", one_to_many=True),
            "organization_id": PropertyRef("ORG_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER_OF"
    properties: AnthropicWorkspaceToUserRelProperties = (
        AnthropicWorkspaceToUserRelProperties()
    )


@dataclass(frozen=True)
class AnthropicWorkspaceToUserAdminRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:AnthropicUser)-[:ADMIN_OF]->(:AnthropicWorkspace)
class AnthropicWorkspaceToUserAdminRel(CartographyRelSchema):
    """A user administers the workspace."""

    target_node_label: str = "AnthropicUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("admins", one_to_many=True),
            "organization_id": PropertyRef("ORG_ID", set_in_kwargs=True),
        },
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "ADMIN_OF"
    properties: AnthropicWorkspaceToUserAdminRelProperties = (
        AnthropicWorkspaceToUserAdminRelProperties()
    )


@dataclass(frozen=True)
class AnthropicWorkspaceSchema(CartographyNodeSchema):
    """A workspace in an Anthropic organization."""

    label: str = "AnthropicWorkspace"
    properties: AnthropicWorkspaceNodeProperties = AnthropicWorkspaceNodeProperties()
    sub_resource_relationship: AnthropicWorkspaceToOrganizationRel = (
        AnthropicWorkspaceToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AnthropicWorkspaceToUserRel(), AnthropicWorkspaceToUserAdminRel()],
    )
