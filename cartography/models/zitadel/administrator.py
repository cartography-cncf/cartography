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
class ZitadelAdministratorNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Node ID, built from the instance ID, user ID, scope, and resource ID.",
    )
    user_id: PropertyRef = PropertyRef(
        "user_id", extra_index=True, description="ID of the administrator user."
    )
    scope: PropertyRef = PropertyRef(
        "scope",
        description="Resource type the roles apply to: instance, organization, project, or project_grant.",
    )
    resource_id: PropertyRef = PropertyRef(
        "resource_id",
        description="ID of the instance, organization, project, or project grant.",
    )
    roles: PropertyRef = PropertyRef(
        "roles",
        description="ZITADEL administrator roles, such as IAM_OWNER, ORG_OWNER, or PROJECT_OWNER.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the roles were first assigned.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the roles last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelAdministratorRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelAdministrator)
class ZitadelAdministratorToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this administrator assignment."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelUser)
class ZitadelAdministratorToUserRel(CartographyRelSchema):
    """The administrator roles belong to this human user."""

    target_node_label: str = "ZitadelUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("user_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ASSIGNED_TO"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelServiceUser)
class ZitadelAdministratorToServiceUserRel(ZitadelAdministratorToUserRel):
    """The administrator roles belong to this service user."""

    target_node_label: str = "ZitadelServiceUser"


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelInstance)
class ZitadelAdministratorAdministersInstanceRel(CartographyRelSchema):
    """The administrator roles apply to the whole instance."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("administered_instance_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ADMINISTERS"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelOrganization)
class ZitadelAdministratorAdministersOrganizationRel(CartographyRelSchema):
    """The administrator roles apply to this organization."""

    target_node_label: str = "ZitadelOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("administered_organization_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ADMINISTERS"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProject)
class ZitadelAdministratorAdministersProjectRel(CartographyRelSchema):
    """The administrator roles apply to this project."""

    target_node_label: str = "ZitadelProject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("administered_project_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ADMINISTERS"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
# (:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProjectGrant)
class ZitadelAdministratorAdministersProjectGrantRel(CartographyRelSchema):
    """The administrator roles apply to this project grant."""

    target_node_label: str = "ZitadelProjectGrant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("administered_project_grant_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ADMINISTERS"
    properties: ZitadelAdministratorRelProperties = ZitadelAdministratorRelProperties()


@dataclass(frozen=True)
class ZitadelAdministratorSchema(CartographyNodeSchema):
    """The ZITADEL administrator roles that one user holds on one resource.

    Administrator roles, such as IAM_OWNER or ORG_OWNER, control ZITADEL itself
    rather than the applications that ZITADEL signs users in to. Cartography
    loads one node for each user and resource pair, with every role the user
    holds there.
    """

    label: str = "ZitadelAdministrator"
    properties: ZitadelAdministratorNodeProperties = (
        ZitadelAdministratorNodeProperties()
    )
    sub_resource_relationship: ZitadelAdministratorToInstanceRel = (
        ZitadelAdministratorToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            ZitadelAdministratorToUserRel(),
            ZitadelAdministratorToServiceUserRel(),
            ZitadelAdministratorAdministersInstanceRel(),
            ZitadelAdministratorAdministersOrganizationRel(),
            ZitadelAdministratorAdministersProjectRel(),
            ZitadelAdministratorAdministersProjectGrantRel(),
        ],
    )
