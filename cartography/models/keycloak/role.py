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
class KeycloakRoleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="The realm ID and the Keycloak role ID, joined by a slash"
    )
    keycloak_id: PropertyRef = PropertyRef(
        "keycloak_id", extra_index=True, description="The Keycloak role ID"
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="The name of the role (indexed for queries)",
    )
    description: PropertyRef = PropertyRef(
        "description", description="The description of the role"
    )
    scope_param_required: PropertyRef = PropertyRef(
        "scopeParamRequired", description="Whether scope parameter is required"
    )
    composite: PropertyRef = PropertyRef(
        "composite", description="Whether this is a composite role"
    )
    client_role: PropertyRef = PropertyRef(
        "clientRole", description="Whether this is a client-specific role"
    )
    container_id: PropertyRef = PropertyRef(
        "containerId", description="The container ID (realm or client)"
    )
    realm: PropertyRef = PropertyRef(
        "REALM",
        set_in_kwargs=True,
        extra_index=True,
        description="The realm name",
    )
    # Groups reference roles by name, which is unique only within a realm.
    realm_id: PropertyRef = PropertyRef(
        "REALM_ID",
        set_in_kwargs=True,
        extra_index=True,
        description="The ID of the realm, used with the name to find the role",
    )
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
class KeycloakRoleToRealmRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# (:KeycloakRole)<-[:RESOURCE]-(:KeycloakRealm)
class KeycloakRoleToRealmRel(CartographyRelSchema):
    """The realm contains the role."""

    target_node_label: str = "KeycloakRealm"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("REALM_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: KeycloakRoleToRealmRelProperties = KeycloakRoleToRealmRelProperties()


@dataclass(frozen=True)
class KeycloakRoleToClientRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# (:KeycloakRole)<-[:DEFINES]->(:KeycloakClient)
class KeycloakRoleToClientRel(CartographyRelSchema):
    """The client defines the role."""

    target_node_label: str = "KeycloakClient"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_client_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "DEFINES"
    properties: KeycloakRoleToClientRelProperties = KeycloakRoleToClientRelProperties()


@dataclass(frozen=True)
class KeycloakRoleToRoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# (:KeycloakRole)-[:INCLUDES]->(:KeycloakRole)
class KeycloakRoleToRoleRel(CartographyRelSchema):
    """The composite role includes another role."""

    target_node_label: str = "KeycloakRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_composite_roles", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "INCLUDES"
    properties: KeycloakRoleToRoleRelProperties = KeycloakRoleToRoleRelProperties()


@dataclass(frozen=True)
class KeycloakRoleToScopeRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# (:KeycloakRole)-[:GRANTS]->(:KeycloakScope)
class KeycloakRoleToScopeRel(CartographyRelSchema):
    """The role grants a client scope."""

    target_node_label: str = "KeycloakScope"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_scope_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GRANTS"
    properties: KeycloakRoleToScopeRelProperties = KeycloakRoleToScopeRelProperties()


@dataclass(frozen=True)
class KeycloakRoleToUserRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# DEPRECATED: replaced by the canonical (:UserAccount)-[:HAS_ROLE]->(:PermissionRole)
# edge (KeycloakRoleToUserHasRoleRel). Kept for backward compatibility, will be
# removed in v1.0.0.
# (:KeycloakRole)<-[:ASSUME_ROLE]-(:KeycloakUser)
class KeycloakRoleToUserRel(CartographyRelSchema):
    """Deprecated compatibility edge for a role assumed by a user."""

    target_node_label: str = "KeycloakUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_direct_members", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "ASSUME_ROLE"
    properties: KeycloakRoleToUserRelProperties = KeycloakRoleToUserRelProperties()


@dataclass(frozen=True)
class KeycloakRoleToUserHasRoleRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("LASTUPDATED", set_in_kwargs=True)


@dataclass(frozen=True)
# Canonical ontology edge: (:UserAccount)-[:HAS_ROLE]->(:PermissionRole)
# i.e. (:KeycloakRole)<-[:HAS_ROLE]-(:KeycloakUser)
class KeycloakRoleToUserHasRoleRel(CartographyRelSchema):
    """A user has the role directly or through group membership."""

    target_node_label: str = "KeycloakUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_direct_members", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_ROLE"
    properties: KeycloakRoleToUserHasRoleRelProperties = (
        KeycloakRoleToUserHasRoleRelProperties()
    )


@dataclass(frozen=True)
class KeycloakRoleSchema(CartographyNodeSchema):
    """Represents a role in Keycloak that defines permissions and can be assigned to users or groups."""

    label: str = "KeycloakRole"
    properties: KeycloakRoleNodeProperties = KeycloakRoleNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([PERMISSION_ROLE])
    sub_resource_relationship: KeycloakRoleToRealmRel = KeycloakRoleToRealmRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            KeycloakRoleToClientRel(),
            KeycloakRoleToRoleRel(),
            KeycloakRoleToScopeRel(),
            KeycloakRoleToUserRel(),
            KeycloakRoleToUserHasRoleRel(),
        ],
    )
