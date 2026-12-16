from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema


@dataclass(frozen=True)
class DevinEnterpriseNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Enterprise ID set with `--devin-enterprise-id`."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinEnterpriseSchema(CartographyNodeSchema):
    """A configured Devin enterprise; stale records are removed only after every read succeeds."""

    label: str = "DevinEnterprise"
    properties: DevinEnterpriseNodeProperties = DevinEnterpriseNodeProperties()
