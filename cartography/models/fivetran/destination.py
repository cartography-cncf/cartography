from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import OtherRelationships
from cartography.models.fivetran.relationships import FivetranAccountResourceRel
from cartography.models.fivetran.relationships import FivetranGroupResourceRel


@dataclass(frozen=True)
class FivetranDestinationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Account ID and provider ID joined with a slash."
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="ID within the Fivetran account."
    )
    group_id: PropertyRef = PropertyRef(
        "group_id",
        description="Provider ID of the group, identical to the destination provider ID.",
    )
    service: PropertyRef = PropertyRef(
        "service", description="Destination service type."
    )
    region: PropertyRef = PropertyRef("region", description="Destination region.")
    time_zone_offset: PropertyRef = PropertyRef(
        "time_zone_offset", description="Destination time zone offset."
    )
    setup_status: PropertyRef = PropertyRef(
        "setup_status", description="Destination setup status."
    )
    networking_method: PropertyRef = PropertyRef(
        "networking_method", description="Configured networking method."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranDestinationSchema(CartographyNodeSchema):
    """Destination governance metadata, without any destination configuration."""

    label: str = "FivetranDestination"
    properties: FivetranDestinationNodeProperties = FivetranDestinationNodeProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [FivetranGroupResourceRel()]
    )
