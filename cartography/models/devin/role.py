from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.devin.relationships import DevinEnterpriseResourceRel


@dataclass(frozen=True)
class DevinRoleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    role_id: PropertyRef = PropertyRef(
        "role_id", extra_index=True, description="Devin role ID."
    )
    role_type: PropertyRef = PropertyRef(
        "role_type", description="Role scope: `enterprise` or `org`."
    )
    name: PropertyRef = PropertyRef("role_name", description="Role name.")
    is_default: PropertyRef = PropertyRef(
        "is_default",
        description="Whether this is the default member role of its type.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinRoleSchema(CartographyNodeSchema):
    """A catalog role, not an enumeration of its underlying permissions."""

    label: str = "DevinRole"
    properties: DevinRoleNodeProperties = DevinRoleNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
