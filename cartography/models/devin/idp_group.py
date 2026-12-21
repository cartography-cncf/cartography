from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import OtherRelationships
from cartography.models.devin.relationships import DevinEnterpriseResourceRel
from cartography.models.devin.relationships import DevinHasRoleRel
from cartography.models.devin.relationships import DevinOrganizationResourceRel


@dataclass(frozen=True)
class DevinIdpGroupNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    name: PropertyRef = PropertyRef(
        "idp_group_name", description="IdP group name reported by Devin."
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization ID; absent for enterprise-level groups."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinIdpGroupSchema(CartographyNodeSchema):
    """An IdP group and its configured roles in one scope."""

    label: str = "DevinIdpGroup"
    properties: DevinIdpGroupNodeProperties = DevinIdpGroupNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [DevinOrganizationResourceRel(), DevinHasRoleRel()],
    )
