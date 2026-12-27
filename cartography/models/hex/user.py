from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.hex.workspace import HexResourceNodeProperties
from cartography.models.hex.workspace import HexResourceToWorkspaceRel
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class HexUserNodeProperties(HexResourceNodeProperties):
    email: PropertyRef = PropertyRef(
        "email", extra_index=True, description="User email address."
    )
    role: PropertyRef = PropertyRef("role", description="User role in the workspace.")
    last_login_date: PropertyRef = PropertyRef(
        "last_login_date", description="Timestamp of the last login, if reported."
    )


@dataclass(frozen=True)
class HexUserSchema(CartographyNodeSchema):
    """A user's account and role in one Hex workspace."""

    label: str = "HexUser"
    properties: HexUserNodeProperties = HexUserNodeProperties()
    sub_resource_relationship: HexResourceToWorkspaceRel = HexResourceToWorkspaceRel()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])
