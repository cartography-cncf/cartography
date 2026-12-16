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
from cartography.models.ontology.labels import PERMISSION_ROLE


@dataclass(frozen=True)
class ZitadelProjectNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and project ID."
    )
    project_id: PropertyRef = PropertyRef(
        "project_id", extra_index=True, description="ZITADEL project ID."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id",
        description="ID of the organization that owns the project.",
    )
    name: PropertyRef = PropertyRef("name", description="Project name.")
    state: PropertyRef = PropertyRef(
        "state", description="Project state, such as PROJECT_STATE_ACTIVE."
    )
    project_role_assertion: PropertyRef = PropertyRef(
        "project_role_assertion",
        description="Whether ZITADEL adds the user's project roles to tokens.",
    )
    authorization_required: PropertyRef = PropertyRef(
        "authorization_required",
        description="Whether a user needs a role in the project to sign in to its applications.",
    )
    project_access_required: PropertyRef = PropertyRef(
        "project_access_required",
        description="Whether the user's organization needs access to the project to sign in.",
    )
    private_labeling_setting: PropertyRef = PropertyRef(
        "private_labeling_setting",
        description="Which organization's branding ZITADEL shows on the sign-in page.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the project was created.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the project last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelProjectToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelProject)
class ZitadelProjectToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this project."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelProjectToInstanceRelProperties = (
        ZitadelProjectToInstanceRelProperties()
    )


@dataclass(frozen=True)
class ZitadelProjectToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelOrganization)-[:CONTAINS]->(:ZitadelProject)
class ZitadelProjectToOrganizationRel(CartographyRelSchema):
    """The ZITADEL organization owns this project."""

    target_node_label: str = "ZitadelOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("organization_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: ZitadelProjectToOrganizationRelProperties = (
        ZitadelProjectToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class ZitadelProjectSchema(CartographyNodeSchema):
    """A ZITADEL project, which groups applications and defines the roles they check.

    Cartography loads the projects that organizations own. A project that one
    organization grants to another appears once, under its owner, with a
    `ZitadelProjectGrant` for each organization that it is granted to.
    """

    label: str = "ZitadelProject"
    properties: ZitadelProjectNodeProperties = ZitadelProjectNodeProperties()
    sub_resource_relationship: ZitadelProjectToInstanceRel = (
        ZitadelProjectToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelProjectToOrganizationRel()],
    )


@dataclass(frozen=True)
class ZitadelProjectRoleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Node ID, built from the instance ID, project ID, and role key.",
    )
    key: PropertyRef = PropertyRef(
        "key", extra_index=True, description="Role key that tokens carry."
    )
    name: PropertyRef = PropertyRef("name", description="Role display name.")
    group: PropertyRef = PropertyRef(
        "group", description="Group that the console uses to list related roles."
    )
    project_id: PropertyRef = PropertyRef(
        "project_id", description="ID of the project that defines the role."
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date", description="RFC 3339 timestamp when the role was created."
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the role last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectRole)
class ZitadelProjectRoleToInstanceRel(ZitadelProjectToInstanceRel):
    """The ZITADEL instance contains this project role."""


@dataclass(frozen=True)
class ZitadelProjectRoleToProjectRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelProject)-[:CONTAINS]->(:ZitadelProjectRole)
class ZitadelProjectRoleToProjectRel(CartographyRelSchema):
    """The ZITADEL project defines this role."""

    target_node_label: str = "ZitadelProject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("project_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: ZitadelProjectRoleToProjectRelProperties = (
        ZitadelProjectRoleToProjectRelProperties()
    )


@dataclass(frozen=True)
class ZitadelProjectRoleSchema(CartographyNodeSchema):
    """A role that a ZITADEL project defines and that authorizations give to users."""

    label: str = "ZitadelProjectRole"
    properties: ZitadelProjectRoleNodeProperties = ZitadelProjectRoleNodeProperties()
    sub_resource_relationship: ZitadelProjectRoleToInstanceRel = (
        ZitadelProjectRoleToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelProjectRoleToProjectRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([PERMISSION_ROLE])
