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
from cartography.models.ontology.labels import SERVICE_ACCOUNT
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class ZitadelUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and user ID."
    )
    user_id: PropertyRef = PropertyRef(
        "user_id", extra_index=True, description="ZITADEL user ID."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id", description="ID of the organization that owns the user."
    )
    username: PropertyRef = PropertyRef(
        "username", extra_index=True, description="Username."
    )
    preferred_login_name: PropertyRef = PropertyRef(
        "preferred_login_name", description="Login name that ZITADEL shows first."
    )
    login_names: PropertyRef = PropertyRef(
        "login_names", description="Every login name the user can sign in with."
    )
    state: PropertyRef = PropertyRef(
        "state", description="User state, such as USER_STATE_ACTIVE."
    )
    email: PropertyRef = PropertyRef(
        "email", extra_index=True, description="Email address."
    )
    email_verified: PropertyRef = PropertyRef(
        "email_verified", description="Whether the email address is verified."
    )
    phone: PropertyRef = PropertyRef("phone", description="Phone number.")
    phone_verified: PropertyRef = PropertyRef(
        "phone_verified", description="Whether the phone number is verified."
    )
    display_name: PropertyRef = PropertyRef("display_name", description="Display name.")
    first_name: PropertyRef = PropertyRef("first_name", description="Given name.")
    last_name: PropertyRef = PropertyRef("last_name", description="Family name.")
    password_change_required: PropertyRef = PropertyRef(
        "password_change_required",
        description="Whether the user must change the password at the next sign-in.",
    )
    password_changed: PropertyRef = PropertyRef(
        "password_changed",
        description="RFC 3339 timestamp when the password last changed.",
    )
    mfa_init_skipped: PropertyRef = PropertyRef(
        "mfa_init_skipped",
        description="RFC 3339 timestamp when the user last skipped MFA setup.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date", description="RFC 3339 timestamp when the user was created."
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the user last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelServiceUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and user ID."
    )
    user_id: PropertyRef = PropertyRef(
        "user_id", extra_index=True, description="ZITADEL user ID."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id", description="ID of the organization that owns the user."
    )
    username: PropertyRef = PropertyRef(
        "username", extra_index=True, description="Username."
    )
    preferred_login_name: PropertyRef = PropertyRef(
        "preferred_login_name", description="Login name that ZITADEL shows first."
    )
    login_names: PropertyRef = PropertyRef(
        "login_names", description="Every login name of the service user."
    )
    state: PropertyRef = PropertyRef(
        "state", description="User state, such as USER_STATE_ACTIVE."
    )
    name: PropertyRef = PropertyRef("name", description="Service user name.")
    description: PropertyRef = PropertyRef(
        "description", description="Service user description."
    )
    access_token_type: PropertyRef = PropertyRef(
        "access_token_type",
        description="Type of access token ZITADEL issues to the service user, bearer or JWT.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date", description="RFC 3339 timestamp when the user was created."
    )
    change_date: PropertyRef = PropertyRef(
        "change_date", description="RFC 3339 timestamp when the user last changed."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelUserToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelUser)
class ZitadelUserToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this user."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelUserToInstanceRelProperties = (
        ZitadelUserToInstanceRelProperties()
    )


@dataclass(frozen=True)
class ZitadelUserToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelOrganization)-[:CONTAINS]->(:ZitadelUser)
class ZitadelUserToOrganizationRel(CartographyRelSchema):
    """The ZITADEL organization owns this user."""

    target_node_label: str = "ZitadelOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("organization_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: ZitadelUserToOrganizationRelProperties = (
        ZitadelUserToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class ZitadelUserSchema(CartographyNodeSchema):
    """A ZITADEL human user, a person who signs in interactively."""

    label: str = "ZitadelUser"
    properties: ZitadelUserNodeProperties = ZitadelUserNodeProperties()
    sub_resource_relationship: ZitadelUserToInstanceRel = ZitadelUserToInstanceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelUserToOrganizationRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelServiceUser)
class ZitadelServiceUserToInstanceRel(ZitadelUserToInstanceRel):
    """The ZITADEL instance contains this service user."""


@dataclass(frozen=True)
# (:ZitadelOrganization)-[:CONTAINS]->(:ZitadelServiceUser)
class ZitadelServiceUserToOrganizationRel(ZitadelUserToOrganizationRel):
    """The ZITADEL organization owns this service user."""


@dataclass(frozen=True)
class ZitadelServiceUserSchema(CartographyNodeSchema):
    """A ZITADEL machine user, a non-human identity that services authenticate as.

    Machine users sign in with personal access tokens, machine keys, or client
    credentials, and receive project roles through authorizations like human
    users.
    """

    label: str = "ZitadelServiceUser"
    properties: ZitadelServiceUserNodeProperties = ZitadelServiceUserNodeProperties()
    sub_resource_relationship: ZitadelServiceUserToInstanceRel = (
        ZitadelServiceUserToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelServiceUserToOrganizationRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([SERVICE_ACCOUNT])
