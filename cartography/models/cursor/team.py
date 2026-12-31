from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class CursorTeamNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Numeric Cursor team ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CursorTeamSchema(CartographyNodeSchema):
    """A Cursor team. The Admin API returns no team name."""

    label: str = "CursorTeam"
    properties: CursorTeamNodeProperties = CursorTeamNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
