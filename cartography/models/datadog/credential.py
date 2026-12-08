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
from cartography.models.ontology.labels import API_KEY


@dataclass(frozen=True)
class DatadogCredentialRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogOrganization)-[:RESOURCE]->(:DatadogAPIKey|DatadogApplicationKey|DatadogAccessToken)
class DatadogCredentialToOrganizationRel(CartographyRelSchema):
    """The organization contains the credential."""

    target_node_label: str = "DatadogOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DatadogCredentialRelProperties = DatadogCredentialRelProperties()


@dataclass(frozen=True)
# (:DatadogApplicationKey|DatadogAccessToken)-[:OWNED_BY]->(:DatadogUser)
class DatadogCredentialOwnedByUserRel(CartographyRelSchema):
    """The user owns the credential, which acts with the user's permissions."""

    target_node_label: str = "DatadogUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("owner_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "OWNED_BY"
    properties: DatadogCredentialRelProperties = DatadogCredentialRelProperties()


@dataclass(frozen=True)
# (:DatadogApplicationKey|DatadogAccessToken)-[:OWNED_BY]->(:DatadogServiceAccount)
class DatadogCredentialOwnedByServiceAccountRel(CartographyRelSchema):
    """The service account owns the credential, which acts with its permissions."""

    target_node_label: str = "DatadogServiceAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("owner_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "OWNED_BY"
    properties: DatadogCredentialRelProperties = DatadogCredentialRelProperties()


@dataclass(frozen=True)
# (:DatadogUser)-[:CREATED]->(:DatadogAPIKey)
class DatadogUserCreatedAPIKeyRel(CartographyRelSchema):
    """The user created the API key."""

    target_node_label: str = "DatadogUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("created_by_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CREATED"
    properties: DatadogCredentialRelProperties = DatadogCredentialRelProperties()


@dataclass(frozen=True)
# (:DatadogServiceAccount)-[:CREATED]->(:DatadogAPIKey)
class DatadogServiceAccountCreatedAPIKeyRel(CartographyRelSchema):
    """The service account created the API key."""

    target_node_label: str = "DatadogServiceAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("created_by_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CREATED"
    properties: DatadogCredentialRelProperties = DatadogCredentialRelProperties()


@dataclass(frozen=True)
class DatadogAPIKeyNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Organization-scoped API key ID.")
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="API key ID returned by Datadog. This is not the key itself.",
    )
    name: PropertyRef = PropertyRef("name", description="API key name.")
    category: PropertyRef = PropertyRef(
        "category",
        description="API key category that Datadog reports.",
    )
    remote_config_read_enabled: PropertyRef = PropertyRef(
        "remote_config_read_enabled",
        description="Whether the key can read Remote Configuration for Datadog Agents.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that the key was created.",
    )
    modified_at: PropertyRef = PropertyRef(
        "modified_at",
        description="Time that the key was last modified.",
    )
    last_used_at: PropertyRef = PropertyRef(
        "last_used_at",
        description="Time that Datadog last saw the key used, from `date_last_used`.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogAPIKeySchema(CartographyNodeSchema):
    """A Datadog API key, read from `GET /api/v2/api_keys`.

    API keys belong to the organization and submit telemetry. Cartography
    keeps only metadata: never the key, its last four characters, or any
    included user details. The account that created the key links to it with
    `CREATED`. API keys have no owner.
    """

    label: str = "DatadogAPIKey"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([API_KEY])
    properties: DatadogAPIKeyNodeProperties = DatadogAPIKeyNodeProperties()
    sub_resource_relationship: DatadogCredentialToOrganizationRel = (
        DatadogCredentialToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [DatadogUserCreatedAPIKeyRel(), DatadogServiceAccountCreatedAPIKeyRel()],
    )


@dataclass(frozen=True)
class DatadogApplicationKeyNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped application key ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="Application key ID returned by Datadog. This is not the key itself.",
    )
    name: PropertyRef = PropertyRef("name", description="Application key name.")
    scopes: PropertyRef = PropertyRef(
        "scopes",
        description="Sorted authorization scopes of the key. Empty when the key is unscoped.",
    )
    unscoped: PropertyRef = PropertyRef(
        "unscoped",
        extra_index=True,
        description=(
            "Whether the key has no scopes, so it carries every permission of "
            "its owner."
        ),
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that the key was created.",
    )
    last_used_at: PropertyRef = PropertyRef(
        "last_used_at",
        description="Time that Datadog last saw the key used.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogApplicationKeySchema(CartographyNodeSchema):
    """A Datadog application key, read from `GET /api/v2/application_keys`.

    An application key acts with its owner's permissions, limited by its
    scopes when it has any. Cartography keeps only metadata and links the key
    to its owner with `OWNED_BY`, never the key or its last four characters.
    """

    label: str = "DatadogApplicationKey"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([API_KEY])
    properties: DatadogApplicationKeyNodeProperties = (
        DatadogApplicationKeyNodeProperties()
    )
    sub_resource_relationship: DatadogCredentialToOrganizationRel = (
        DatadogCredentialToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DatadogCredentialOwnedByUserRel(),
            DatadogCredentialOwnedByServiceAccountRel(),
        ],
    )


@dataclass(frozen=True)
class DatadogAccessTokenNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped access token ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="Access token ID returned by Datadog. This is not the token itself.",
    )
    token_type: PropertyRef = PropertyRef(
        "token_type",
        description=(
            "`personal` for a personal access token (`ddpat_`) or `service` for a "
            "service access token (`ddsat_`)."
        ),
    )
    name: PropertyRef = PropertyRef("name", description="Access token name.")
    scopes: PropertyRef = PropertyRef(
        "scopes",
        description="Sorted authorization scopes of the token.",
    )
    leaked: PropertyRef = PropertyRef(
        "leaked",
        extra_index=True,
        description="Whether Datadog has detected the token in a leak.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that the token was created.",
    )
    modified_at: PropertyRef = PropertyRef(
        "modified_at",
        description="Time that the token was last modified.",
    )
    expires_at: PropertyRef = PropertyRef(
        "expires_at",
        description="Time that the token expires. Empty when it never expires.",
    )
    last_used_at: PropertyRef = PropertyRef(
        "last_used_at",
        description="Time that Datadog last saw the token used.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogAccessTokenSchema(CartographyNodeSchema):
    """A Datadog personal or service access token, read from `GET /api/v2/personal_access_tokens`.

    The endpoint lists both personal access tokens, which a user owns, and
    service access tokens, which a service account owns. Cartography keeps
    only metadata and links the token to its owner with `OWNED_BY`. It never stores the token
    or its public portion.
    """

    label: str = "DatadogAccessToken"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([API_KEY])
    properties: DatadogAccessTokenNodeProperties = DatadogAccessTokenNodeProperties()
    sub_resource_relationship: DatadogCredentialToOrganizationRel = (
        DatadogCredentialToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DatadogCredentialOwnedByUserRel(),
            DatadogCredentialOwnedByServiceAccountRel(),
        ],
    )
