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
from cartography.models.ontology.labels import THIRD_PARTY_APP


@dataclass(frozen=True)
class ZitadelApplicationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and application ID."
    )
    application_id: PropertyRef = PropertyRef(
        "application_id", extra_index=True, description="ZITADEL application ID."
    )
    client_id: PropertyRef = PropertyRef(
        "client_id", extra_index=True, description="OAuth client ID."
    )
    name: PropertyRef = PropertyRef("name", description="Application name.")
    state: PropertyRef = PropertyRef(
        "state", description="Application state, such as APPLICATION_STATE_ACTIVE."
    )
    enabled: PropertyRef = PropertyRef(
        "enabled", description="Whether the application state is active."
    )
    protocol: PropertyRef = PropertyRef(
        "protocol", description="Application protocol: oidc, api, or saml."
    )
    project_id: PropertyRef = PropertyRef(
        "project_id", description="ID of the project that contains the application."
    )
    app_type: PropertyRef = PropertyRef(
        "app_type",
        description="OIDC application type, such as OIDC_APP_TYPE_WEB or OIDC_APP_TYPE_USER_AGENT.",
    )
    auth_method_type: PropertyRef = PropertyRef(
        "auth_method_type",
        description="How the client authenticates to ZITADEL, such as OIDC_AUTH_METHOD_TYPE_BASIC or API_AUTH_METHOD_TYPE_PRIVATE_KEY_JWT.",
    )
    grant_types: PropertyRef = PropertyRef(
        "grant_types", description="OAuth grant types that the client can use."
    )
    response_types: PropertyRef = PropertyRef(
        "response_types", description="OAuth response types that the client can use."
    )
    redirect_uris: PropertyRef = PropertyRef(
        "redirect_uris", description="Allowed redirect URIs."
    )
    post_logout_redirect_uris: PropertyRef = PropertyRef(
        "post_logout_redirect_uris", description="Allowed post-logout redirect URIs."
    )
    dev_mode: PropertyRef = PropertyRef(
        "dev_mode",
        description="Whether development mode relaxes redirect URI checks for the client.",
    )
    access_token_type: PropertyRef = PropertyRef(
        "access_token_type",
        description="Type of access token issued to the client, bearer or JWT.",
    )
    non_compliant: PropertyRef = PropertyRef(
        "non_compliant",
        description="Whether ZITADEL reports that the OIDC configuration breaks the OIDC specification.",
    )
    metadata_url: PropertyRef = PropertyRef(
        "metadata_url",
        description="URL that ZITADEL reads the SAML service provider metadata from.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the application was created.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date",
        description="RFC 3339 timestamp when the application last changed.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelApplicationToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelApplication)
class ZitadelApplicationToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this application."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelApplicationToInstanceRelProperties = (
        ZitadelApplicationToInstanceRelProperties()
    )


@dataclass(frozen=True)
class ZitadelApplicationToProjectRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelProject)-[:CONTAINS]->(:ZitadelApplication)
class ZitadelApplicationToProjectRel(CartographyRelSchema):
    """The ZITADEL project contains this application."""

    target_node_label: str = "ZitadelProject"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("project_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: ZitadelApplicationToProjectRelProperties = (
        ZitadelApplicationToProjectRelProperties()
    )


@dataclass(frozen=True)
class ZitadelApplicationSchema(CartographyNodeSchema):
    """A ZITADEL application, the OIDC, API, or SAML client that signs users in through ZITADEL."""

    label: str = "ZitadelApplication"
    properties: ZitadelApplicationNodeProperties = ZitadelApplicationNodeProperties()
    sub_resource_relationship: ZitadelApplicationToInstanceRel = (
        ZitadelApplicationToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelApplicationToProjectRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([THIRD_PARTY_APP])
