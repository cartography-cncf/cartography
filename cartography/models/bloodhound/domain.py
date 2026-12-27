from dataclasses import dataclass

from cartography.models.bloodhound.common import AD_OBJECT
from cartography.models.bloodhound.common import ADObjectNodeProperties
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class ADDomainNodeProperties(ADObjectNodeProperties):
    functionallevel: PropertyRef = PropertyRef(
        "functionallevel",
        description="Domain functional level, such as `2016`.",
    )
    forest_root_id: PropertyRef = PropertyRef(
        "forest_root_id",
        description="SID of the forest root domain.",
    )
    collected: PropertyRef = PropertyRef(
        "collected",
        description="True when SharpHound collected the domain.",
    )


@dataclass(frozen=True)
class ADDomainSchema(CartographyNodeSchema):
    """An Active Directory domain, keyed by domain SID.

    The domain is the tenant for every AD object imported from it.
    Cartography cleans up users for domains represented in the user data.
    A single-domain collection with an empty user file clears that domain's
    users. An empty multi-domain file leaves existing users in place.
    """

    label: str = "ADDomain"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT, AD_OBJECT])
    properties: ADDomainNodeProperties = ADDomainNodeProperties()
