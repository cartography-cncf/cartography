from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import OtherRelationships
from cartography.models.fivetran.relationships import FivetranAccountResourceRel
from cartography.models.fivetran.relationships import FivetranAccountRoleRel
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class FivetranUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Account ID and provider ID joined with a slash."
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="ID within the Fivetran account."
    )
    email: PropertyRef = PropertyRef(
        "email", description="Email address of the user.", extra_index=True
    )
    role: PropertyRef = PropertyRef(
        "role",
        description="Account role reported for the user, or null when Fivetran reports none.",
    )
    has_api_key: PropertyRef = PropertyRef(
        "has_api_key",
        description="Whether the user has an assigned API key, including expired keys. Unknown when omitted.",
    )
    active: PropertyRef = PropertyRef(
        "active", description="Whether the account user is active."
    )
    verified: PropertyRef = PropertyRef(
        "verified", description="Whether the user has been verified."
    )
    invited: PropertyRef = PropertyRef(
        "invited", description="Whether the user is invited, if supplied."
    )
    given_name: PropertyRef = PropertyRef(
        "given_name", description="Given name of the user."
    )
    family_name: PropertyRef = PropertyRef(
        "family_name", description="Family name of the user."
    )
    created_at: PropertyRef = PropertyRef(
        "created_at", description="Time the user was created."
    )
    logged_in_at: PropertyRef = PropertyRef(
        "logged_in_at", description="Time the user most recently signed in."
    )
    user_type: PropertyRef = PropertyRef(
        "user_type", description="Kind of Fivetran user."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranUserSchema(CartographyNodeSchema):
    """A user or service account in the Fivetran account."""

    label: str = "FivetranUser"
    properties: FivetranUserNodeProperties = FivetranUserNodeProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])
    other_relationships: OtherRelationships = OtherRelationships(
        [FivetranAccountRoleRel()]
    )
