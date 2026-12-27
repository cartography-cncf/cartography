from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.devin.relationships import DevinEnterpriseResourceRel


@dataclass(frozen=True)
class DevinOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    org_id: PropertyRef = PropertyRef(
        "org_id", extra_index=True, description="Devin organization ID."
    )
    name: PropertyRef = PropertyRef("name", description="Organization name.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinOrganizationSchema(CartographyNodeSchema):
    """A Devin organization in the enterprise."""

    label: str = "DevinOrganization"
    properties: DevinOrganizationNodeProperties = DevinOrganizationNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
