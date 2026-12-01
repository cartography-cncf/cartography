from dataclasses import dataclass

from cartography.models.baseten.relationships import BasetenOrganizationResourceRel
from cartography.models.baseten.relationships import BasetenTeamResourceRel
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import OtherRelationships
from cartography.models.ontology.labels import SECRET


@dataclass(frozen=True)
class BasetenSecretNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Baseten secret ID. It stays the same when the secret is rotated.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Secret name.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="ISO 8601 timestamp when the secret was created.",
    )
    team_name: PropertyRef = PropertyRef(
        "team_name",
        description="Name of the team that owns the secret.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class BasetenSecretSchema(CartographyNodeSchema):
    """
    A Baseten secret that models, Chains, and training jobs read at runtime.

    Cartography ingests secret metadata only. The Management API never returns secret
    values, so none are stored in the graph.
    """

    label: str = "BasetenSecret"
    properties: BasetenSecretNodeProperties = BasetenSecretNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([SECRET])
    sub_resource_relationship: BasetenOrganizationResourceRel = (
        BasetenOrganizationResourceRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [BasetenTeamResourceRel()],
    )
