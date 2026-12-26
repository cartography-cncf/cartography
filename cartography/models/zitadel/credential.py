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
class ZitadelCredentialNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and credential ID."
    )
    credential_id: PropertyRef = PropertyRef(
        "credential_id", extra_index=True, description="ZITADEL credential ID."
    )
    name: PropertyRef = PropertyRef(
        "name",
        description="Credential ID, kept as the name because ZITADEL credentials have no name.",
    )
    user_id: PropertyRef = PropertyRef(
        "user_id", description="ID of the service user that owns the credential."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id", description="ID of the organization of the owning user."
    )
    expiration_date: PropertyRef = PropertyRef(
        "expiration_date",
        description="RFC 3339 timestamp when the credential expires.",
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the credential was created.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date",
        description="RFC 3339 timestamp when the credential last changed.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelCredentialRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelPersonalAccessToken)
class ZitadelPersonalAccessTokenToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this personal access token."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelCredentialRelProperties = ZitadelCredentialRelProperties()


@dataclass(frozen=True)
# (:ZitadelPersonalAccessToken)-[:OWNED_BY]->(:ZitadelServiceUser)
class ZitadelPersonalAccessTokenToServiceUserRel(CartographyRelSchema):
    """The service user authenticates with this personal access token."""

    target_node_label: str = "ZitadelServiceUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("user_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "OWNED_BY"
    properties: ZitadelCredentialRelProperties = ZitadelCredentialRelProperties()


@dataclass(frozen=True)
class ZitadelPersonalAccessTokenSchema(CartographyNodeSchema):
    """A personal access token that a ZITADEL service user authenticates with.

    ZITADEL never returns the token value, so Cartography stores only its
    metadata.
    """

    label: str = "ZitadelPersonalAccessToken"
    properties: ZitadelCredentialNodeProperties = ZitadelCredentialNodeProperties()
    sub_resource_relationship: ZitadelPersonalAccessTokenToInstanceRel = (
        ZitadelPersonalAccessTokenToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelPersonalAccessTokenToServiceUserRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([API_KEY])


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelMachineKey)
class ZitadelMachineKeyToInstanceRel(ZitadelPersonalAccessTokenToInstanceRel):
    """The ZITADEL instance contains this machine key."""


@dataclass(frozen=True)
# (:ZitadelMachineKey)-[:OWNED_BY]->(:ZitadelServiceUser)
class ZitadelMachineKeyToServiceUserRel(ZitadelPersonalAccessTokenToServiceUserRel):
    """The service user signs JWT assertions with this machine key."""


@dataclass(frozen=True)
class ZitadelMachineKeySchema(CartographyNodeSchema):
    """A key pair that a ZITADEL service user signs JWT profile assertions with.

    ZITADEL never returns the private key, so Cartography stores only its
    metadata.
    """

    label: str = "ZitadelMachineKey"
    properties: ZitadelCredentialNodeProperties = ZitadelCredentialNodeProperties()
    sub_resource_relationship: ZitadelMachineKeyToInstanceRel = (
        ZitadelMachineKeyToInstanceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [ZitadelMachineKeyToServiceUserRel()],
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([API_KEY])
