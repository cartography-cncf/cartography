from dataclasses import dataclass

from cartography.models.baseten.relationships import BasetenOrganizationResourceRel
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class BasetenTeamNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Baseten team ID.")
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Team name, unique in the organization.",
    )
    default: PropertyRef = PropertyRef(
        "default",
        description="Whether this is the organization's default team.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="ISO 8601 timestamp when the team was created.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class BasetenTeamSchema(CartographyNodeSchema):
    """
    A team in a Baseten organization.

    Teams isolate models, Chains, secrets, team API keys, and restricted environments.
    Every organization has a default team; organizations on the Enterprise plan can
    create more. Cartography ingests the teams that the API key can access.
    """

    label: str = "BasetenTeam"
    properties: BasetenTeamNodeProperties = BasetenTeamNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
    sub_resource_relationship: BasetenOrganizationResourceRel = (
        BasetenOrganizationResourceRel()
    )
