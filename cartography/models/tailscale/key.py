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
class TailscaleOAuthClientNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="The ID of the OAuth client.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    description: PropertyRef = PropertyRef(
        "description", description="The description of the OAuth client."
    )
    created: PropertyRef = PropertyRef(
        "created", description="When the OAuth client was created."
    )
    updated: PropertyRef = PropertyRef(
        "updated", description="When the OAuth client was last updated."
    )
    user_id: PropertyRef = PropertyRef(
        "userId", description="The ID of the user who created the OAuth client."
    )
    scopes: PropertyRef = PropertyRef(
        "scopes", description="The scopes granted to the OAuth client."
    )
    tags: PropertyRef = PropertyRef(
        "tags",
        description="The tags the OAuth client can assign to the devices and auth keys it creates.",
    )


@dataclass(frozen=True)
class TailscaleFederatedIdentityNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="The ID of the federated identity.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    description: PropertyRef = PropertyRef(
        "description", description="The description of the federated identity."
    )
    created: PropertyRef = PropertyRef(
        "created", description="When the federated identity was created."
    )
    updated: PropertyRef = PropertyRef(
        "updated", description="When the federated identity was last updated."
    )
    user_id: PropertyRef = PropertyRef(
        "userId",
        description="The ID of the user who created the federated identity.",
    )
    scopes: PropertyRef = PropertyRef(
        "scopes", description="The scopes granted to the federated identity."
    )
    tags: PropertyRef = PropertyRef(
        "tags",
        description="The tags the federated identity can assign to the devices and auth keys it creates.",
    )
    issuer: PropertyRef = PropertyRef(
        "issuer",
        extra_index=True,
        description="The issuer of the OIDC identity tokens that the federated identity accepts.",
    )
    subject: PropertyRef = PropertyRef(
        "subject",
        description="The pattern that an OIDC identity token's `sub` claim must match. `*` matches any characters.",
    )
    audience: PropertyRef = PropertyRef(
        "audience",
        description="The value that an OIDC identity token's `aud` claim must match.",
    )
    custom_claim_rules: PropertyRef = PropertyRef(
        "custom_claim_rules",
        description=(
            "JSON-serialized dict that maps other OIDC claim names to the "
            "patterns their values must match."
        ),
    )


@dataclass(frozen=True)
class TailscaleAuthKeyNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="The ID of the auth key.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    description: PropertyRef = PropertyRef(
        "description", description="The description of the auth key."
    )
    created: PropertyRef = PropertyRef(
        "created", description="When the auth key was created."
    )
    updated: PropertyRef = PropertyRef(
        "updated", description="When the auth key was last updated."
    )
    expires: PropertyRef = PropertyRef(
        "expires", description="When the auth key expires."
    )
    expiry_seconds: PropertyRef = PropertyRef(
        "expirySeconds", description="The lifetime of the auth key, in seconds."
    )
    user_id: PropertyRef = PropertyRef(
        "userId",
        description="The ID of the user who created the auth key. Empty when an OAuth client or a federated identity created it.",
    )
    reusable: PropertyRef = PropertyRef(
        "reusable",
        description="'true' if the auth key can register more than one device.",
    )
    ephemeral: PropertyRef = PropertyRef(
        "ephemeral",
        description="'true' if the devices that the auth key registers are ephemeral.",
    )
    preauthorized: PropertyRef = PropertyRef(
        "preauthorized",
        description="'true' if the devices that the auth key registers join without approval from a tailnet admin.",
    )
    tags: PropertyRef = PropertyRef(
        "tags",
        description="The tags that the auth key sets on the devices it registers.",
    )


@dataclass(frozen=True)
class TailscaleKeyToTailnetRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:TailscaleTailnet)-[:RESOURCE]->(:TailscaleOAuthClient|TailscaleFederatedIdentity|TailscaleAuthKey)
class TailscaleKeyToTailnetRel(CartographyRelSchema):
    """Connects a Tailscale key or trust credential to the tailnet that holds it."""

    target_node_label: str = "TailscaleTailnet"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("org", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: TailscaleKeyToTailnetRelProperties = (
        TailscaleKeyToTailnetRelProperties()
    )


@dataclass(frozen=True)
class TailscaleKeyToUserRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:TailscaleUser)-[:CREATED]->(:TailscaleOAuthClient|TailscaleFederatedIdentity|TailscaleAuthKey)
class TailscaleKeyToUserRel(CartographyRelSchema):
    """Connects a Tailscale key or trust credential to the user who created it."""

    target_node_label: str = "TailscaleUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("userId")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CREATED"
    properties: TailscaleKeyToUserRelProperties = TailscaleKeyToUserRelProperties()


@dataclass(frozen=True)
class TailscaleKeyToTagRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:TailscaleOAuthClient|TailscaleFederatedIdentity|TailscaleAuthKey)-[:CAN_ASSIGN]->(:TailscaleTag)
class TailscaleKeyToTagRel(CartographyRelSchema):
    """
    Connects a Tailscale key or trust credential to a tag it can set on the
    devices it registers. Tailscale does not report which key registered a
    device, so follow this edge to the devices that carry the tag to find the
    devices the key could have registered.
    """

    target_node_label: str = "TailscaleTag"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("tag_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CAN_ASSIGN"
    properties: TailscaleKeyToTagRelProperties = TailscaleKeyToTagRelProperties()


@dataclass(frozen=True)
class TailscaleOAuthClientSchema(CartographyNodeSchema):
    """
    A Tailscale OAuth client: a trust credential that authenticates with a
    long-lived client secret.
    """

    label: str = "TailscaleOAuthClient"
    properties: TailscaleOAuthClientNodeProperties = (
        TailscaleOAuthClientNodeProperties()
    )
    sub_resource_relationship: TailscaleKeyToTailnetRel = TailscaleKeyToTailnetRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [TailscaleKeyToUserRel(), TailscaleKeyToTagRel()],
    )


@dataclass(frozen=True)
class TailscaleFederatedIdentitySchema(CartographyNodeSchema):
    """
    A Tailscale federated identity: a trust credential that authenticates with
    an OIDC identity token from an external identity provider instead of a
    stored secret.
    """

    label: str = "TailscaleFederatedIdentity"
    properties: TailscaleFederatedIdentityNodeProperties = (
        TailscaleFederatedIdentityNodeProperties()
    )
    sub_resource_relationship: TailscaleKeyToTailnetRel = TailscaleKeyToTailnetRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [TailscaleKeyToUserRel(), TailscaleKeyToTagRel()],
    )


@dataclass(frozen=True)
class TailscaleAuthKeySchema(CartographyNodeSchema):
    """A Tailscale auth key, which registers devices to the tailnet."""

    label: str = "TailscaleAuthKey"
    properties: TailscaleAuthKeyNodeProperties = TailscaleAuthKeyNodeProperties()
    sub_resource_relationship: TailscaleKeyToTailnetRel = TailscaleKeyToTailnetRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [TailscaleKeyToUserRel(), TailscaleKeyToTagRel()],
    )
