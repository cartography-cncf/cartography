from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.fivetran.relationships import FivetranAccountResourceRel


@dataclass(frozen=True)
class FivetranRoleNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Account ID and provider ID joined with a slash."
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="ID within the Fivetran account."
    )
    name: PropertyRef = PropertyRef("name", description="Fivetran role name.")
    description: PropertyRef = PropertyRef(
        "description", description="Provider description of the role."
    )
    scope: PropertyRef = PropertyRef(
        "scope", description="Types of resources the role manages."
    )
    is_custom: PropertyRef = PropertyRef(
        "is_custom", description="Whether this is a custom role."
    )
    is_deprecated: PropertyRef = PropertyRef(
        "is_deprecated", description="Whether the role is deprecated."
    )
    replacement_role_name: PropertyRef = PropertyRef(
        "replacement_role_name",
        description="Name of the replacement role, if supplied.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranRoleSchema(CartographyNodeSchema):
    """A predefined or custom role definition, keyed by its name within the account."""

    label: str = "FivetranRole"
    properties: FivetranRoleNodeProperties = FivetranRoleNodeProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()
