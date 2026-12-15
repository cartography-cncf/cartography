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
class ZitadelProjectGrantNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Node ID, built from the instance ID, project ID, and granted organization ID.",
    )
    project_id: PropertyRef = PropertyRef(
        "project_id", extra_index=True, description="ID of the granted project."
    )
    project_name: PropertyRef = PropertyRef(
        "project_name", description="Name of the granted project."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id",
        description="ID of the organization that owns the project.",
    )
    granted_organization_id: PropertyRef = PropertyRef(
        "granted_organization_id",
        extra_index=True,
        description="ID of the organization that receives the grant.",
    )
    granted_organization_name: PropertyRef = PropertyRef(
        "granted_organization_name",
        description="Name of the organization that receives the grant.",
    )
    granted_role_keys: PropertyRef = PropertyRef(
        "granted_role_keys",
        description="Keys of the project roles that the granted organization can assign.",
    )
    state: PropertyRef = PropertyRef(
        "state", description="Grant state, such as PROJECT_GRANT_STATE_ACTIVE."
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date", description="RFC 3339 timestamp when the grant was created."
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the grant last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelProjectGrantRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectGrant)
class ZitadelProjectGrantToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this project grant."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelProjectGrantRelProperties = ZitadelProjectGrantRelProperties()


@dataclass(frozen=True)
# (:ZitadelProject)-[:HAS_GRANT]->(:ZitadelProjectGrant)
class ZitadelProjectGrantToProjectRel(CartographyRelSchema):
    """The ZITADEL project is shared with another organization through this grant."""

    target_node_label: str = "ZitadelProject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("project_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_GRANT"
    properties: ZitadelProjectGrantRelProperties = ZitadelProjectGrantRelProperties()


@dataclass(frozen=True)
# (:ZitadelProjectGrant)-[:GRANTED_TO]->(:ZitadelOrganization)
class ZitadelProjectGrantToOrganizationRel(CartographyRelSchema):
    """The project grant gives this organization access to the project."""

    target_node_label: str = "ZitadelOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("granted_organization_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GRANTED_TO"
    properties: ZitadelProjectGrantRelProperties = ZitadelProjectGrantRelProperties()


@dataclass(frozen=True)
# (:ZitadelProjectGrant)-[:GRANTS_ROLE]->(:ZitadelProjectRole)
class ZitadelProjectGrantToRoleRel(CartographyRelSchema):
    """The granted organization can assign this project role to its own users."""

    target_node_label: str = "ZitadelProjectRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_node_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GRANTS_ROLE"
    properties: ZitadelProjectGrantRelProperties = ZitadelProjectGrantRelProperties()


@dataclass(frozen=True)
class ZitadelProjectGrantSchema(CartographyNodeSchema):
    """A grant that shares a ZITADEL project with another organization.

    The granted organization can assign the listed project roles to its own
    users, which lets users from outside the owning organization sign in to the
    project's applications.
    """

    label: str = "ZitadelProjectGrant"
    properties: ZitadelProjectGrantNodeProperties = ZitadelProjectGrantNodeProperties()
    sub_resource_relationship: ZitadelProjectGrantToInstanceRel = (
        ZitadelProjectGrantToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            ZitadelProjectGrantToProjectRel(),
            ZitadelProjectGrantToOrganizationRel(),
            ZitadelProjectGrantToRoleRel(),
        ],
    )
