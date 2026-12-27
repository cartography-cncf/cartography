from dataclasses import dataclass

from cartography.models.bloodhound.common import AD_OBJECT
from cartography.models.bloodhound.common import ADDomainToObjectRel
from cartography.models.bloodhound.common import ADObjectNodeProperties
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels


@dataclass(frozen=True)
class ADComputerNodeProperties(ADObjectNodeProperties):
    samaccountname: PropertyRef = PropertyRef(
        "samaccountname",
        extra_index=True,
        description="Machine account name, ending in `$`.",
    )
    enabled: PropertyRef = PropertyRef(
        "enabled",
        description="Whether the machine account is enabled.",
    )


@dataclass(frozen=True)
class ADComputerSchema(CartographyNodeSchema):
    """An Active Directory computer account, keyed by SID."""

    label: str = "ADComputer"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([AD_OBJECT])
    properties: ADComputerNodeProperties = ADComputerNodeProperties()
    sub_resource_relationship: ADDomainToObjectRel = ADDomainToObjectRel()
