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
