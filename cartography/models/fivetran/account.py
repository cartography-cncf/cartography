from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class FivetranAccountNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Fivetran account ID.")
    name: PropertyRef = PropertyRef("name", description="Display name of the account.")
    team_access_collected: PropertyRef = PropertyRef(
        "team_access_collected",
        description="Whether the latest sync collected teams and their memberships and grants.",
    )
    direct_connection_roles_collected: PropertyRef = PropertyRef(
        "direct_connection_roles_collected",
        description="Whether the latest sync collected direct user connection roles.",
    )
    group_log_forwarding_collected: PropertyRef = PropertyRef(
        "group_log_forwarding_collected",
        description="Whether the latest sync collected destination-level log forwarding.",
    )
    account_log_forwarding_collected: PropertyRef = PropertyRef(
        "account_log_forwarding_collected",
        description="Whether the latest sync collected account-level log forwarding.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranAccountSchema(CartographyNodeSchema):
    """The verified Fivetran account that owns the synced governance records."""

    label: str = "FivetranAccount"
    properties: FivetranAccountNodeProperties = FivetranAccountNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
