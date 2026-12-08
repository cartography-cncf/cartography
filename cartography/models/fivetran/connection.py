from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import OtherRelationships
from cartography.models.fivetran.relationships import FivetranAccountResourceRel
from cartography.models.fivetran.relationships import FivetranConnectedByRel
from cartography.models.fivetran.relationships import FivetranGroupResourceRel


@dataclass(frozen=True)
class FivetranConnectionNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Account ID and provider ID joined with a slash."
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="ID within the Fivetran account."
    )
    group_id: PropertyRef = PropertyRef(
        "group_id", description="Provider ID of the group that contains the connection."
    )
    service: PropertyRef = PropertyRef("service", description="Connector service type.")
    schema: PropertyRef = PropertyRef("schema", description="Connection schema name.")
    networking_method: PropertyRef = PropertyRef(
        "networking_method",
        description="Fivetran networking method for the source connection, when reported.",
    )
    private_link_id: PropertyRef = PropertyRef(
        "private_link_id",
        description="ID of the private link used by this connection, when reported.",
    )
    proxy_agent_id: PropertyRef = PropertyRef(
        "proxy_agent_id",
        description="ID of the proxy agent used by this connection, when reported.",
    )
    hybrid_deployment_agent_id: PropertyRef = PropertyRef(
        "hybrid_deployment_agent_id",
        description="ID of the hybrid deployment agent used by this connection, when reported.",
    )
    paused: PropertyRef = PropertyRef(
        "paused", description="Whether the connection is paused."
    )
    sync_frequency: PropertyRef = PropertyRef(
        "sync_frequency", description="Sync frequency in minutes."
    )
    setup_state: PropertyRef = PropertyRef(
        "setup_state", description="Current setup state."
    )
    sync_state: PropertyRef = PropertyRef(
        "sync_state", description="Current sync state."
    )
    connected_by: PropertyRef = PropertyRef(
        "connected_by",
        description="Provider ID of the user who connected this connection.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at", description="Time the connection was created."
    )
    succeeded_at: PropertyRef = PropertyRef(
        "succeeded_at", description="Time of the most recent successful sync."
    )
    failed_at: PropertyRef = PropertyRef(
        "failed_at", description="Time of the most recent failed sync."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranConnectionSchema(CartographyNodeSchema):
    """Connection governance metadata, without any source configuration or sync payloads."""

    label: str = "FivetranConnection"
    properties: FivetranConnectionNodeProperties = FivetranConnectionNodeProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [FivetranGroupResourceRel(), FivetranConnectedByRel()]
    )
