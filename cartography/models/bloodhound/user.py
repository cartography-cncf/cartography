from dataclasses import dataclass

from cartography.models.bloodhound.common import AD_OBJECT
from cartography.models.bloodhound.common import ADDomainToObjectRel
from cartography.models.bloodhound.common import ADObjectNodeProperties
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class ADUserNodeProperties(ADObjectNodeProperties):
    samaccountname: PropertyRef = PropertyRef(
        "samaccountname",
        extra_index=True,
        description="Pre-Windows 2000 logon name.",
    )
    displayname: PropertyRef = PropertyRef(
        "displayname",
        description="Display name.",
    )
    email: PropertyRef = PropertyRef(
        "email",
        extra_index=True,
        description="Email address from the `mail` attribute.",
    )
    enabled: PropertyRef = PropertyRef(
        "enabled",
        description="Whether the account is enabled.",
    )


@dataclass(frozen=True)
class ADUserSchema(CartographyNodeSchema):
    """An Active Directory user account, keyed by SID."""

    label: str = "ADUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT, AD_OBJECT])
    properties: ADUserNodeProperties = ADUserNodeProperties()
    sub_resource_relationship: ADDomainToObjectRel = ADDomainToObjectRel()
