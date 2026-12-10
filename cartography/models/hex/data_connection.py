from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.hex.workspace import HexResourceNodeProperties
from cartography.models.hex.workspace import HexResourceToWorkspaceRel


@dataclass(frozen=True)
class HexDataConnectionNodeProperties(HexResourceNodeProperties):
    type: PropertyRef = PropertyRef("type", description="Data connection type.")
    description: PropertyRef = PropertyRef(
        "description", description="Description of the data connection in Hex."
    )
    connect_via_ssh: PropertyRef = PropertyRef(
        "connect_via_ssh", description="Whether the connection uses an SSH tunnel."
    )
    allow_writeback_cells: PropertyRef = PropertyRef(
        "allow_writeback_cells", description="Whether writeback cells are allowed."
    )
    include_magic: PropertyRef = PropertyRef(
        "include_magic", description="Whether the connection is available to Hex Magic."
    )
    sensitivity_configured: PropertyRef = PropertyRef(
        "sensitivity_configured",
        description="Whether the connection is explicitly marked sensitive.",
    )
    sensitivity_effective: PropertyRef = PropertyRef(
        "sensitivity_effective",
        description="Whether Hex treats the connection as sensitive after applying overrides.",
    )
    sensitivity_override_reason: PropertyRef = PropertyRef(
        "sensitivity_override_reason",
        description="Reason Hex overrides the configured sensitivity, when reported.",
    )
    schema_refresh_access: PropertyRef = PropertyRef(
        "schema_refresh_access",
        description="Who can refresh the connection schema, when reported.",
    )
    public_access: PropertyRef = PropertyRef(
        "public_access", description="Access level for the public."
    )
    guests_access: PropertyRef = PropertyRef(
        "guests_access", description="Access level for workspace guests."
    )
    members_access: PropertyRef = PropertyRef(
        "members_access", description="Access level for workspace members."
    )
    group_access: PropertyRef = PropertyRef(
        "group_access",
        description="Group access metadata as `group ID:access level` entries.",
    )


@dataclass(frozen=True)
class HexDataConnectionSchema(CartographyNodeSchema):
    """Governance metadata for a Hex data connection, excluding credentials and connection details."""

    label: str = "HexDataConnection"
    properties: HexDataConnectionNodeProperties = HexDataConnectionNodeProperties()
    sub_resource_relationship: HexResourceToWorkspaceRel = HexResourceToWorkspaceRel()
