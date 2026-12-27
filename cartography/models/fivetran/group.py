from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.fivetran.relationships import FivetranAccountResourceRel


@dataclass(frozen=True)
class FivetranGroupNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Account ID and provider ID joined with a slash."
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="ID within the Fivetran account."
    )
    name: PropertyRef = PropertyRef("name", description="Group display name.")
    created_at: PropertyRef = PropertyRef(
        "created_at", description="Time the group was created."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranGroupSchema(CartographyNodeSchema):
    """A Fivetran group. Its destination, once set up, has the same provider ID."""

    label: str = "FivetranGroup"
    properties: FivetranGroupNodeProperties = FivetranGroupNodeProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()
