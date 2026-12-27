from dataclasses import dataclass

from cartography.models.bloodhound.common import AD_OBJECT
from cartography.models.bloodhound.common import ADObjectNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class ADDomainSchema(CartographyNodeSchema):
    """An Active Directory domain, keyed by domain SID.

    The domain is the tenant for every AD object imported from it.
    """

    label: str = "ADDomain"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT, AD_OBJECT])
    properties: ADObjectNodeProperties = ADObjectNodeProperties()
