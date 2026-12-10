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
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranAccountSchema(CartographyNodeSchema):
    """The verified Fivetran account that owns the synced governance records."""

    label: str = "FivetranAccount"
    properties: FivetranAccountNodeProperties = FivetranAccountNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
