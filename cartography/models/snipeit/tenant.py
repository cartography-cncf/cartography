from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class SnipeitTenantNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="The Snipe-IT server URL and the configured --snipeit-tenant-id, as {base_uri}/tenants/{tenant_id}.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SnipeitTenantSchema(CartographyNodeSchema):
    """A Snipe-IT tenant containing users and assets."""

    label: str = "SnipeitTenant"  # The label of the node
    properties: SnipeitTenantNodeProperties = (
        SnipeitTenantNodeProperties()
    )  # An object representing all properties
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
