from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class JamfMobileDeviceGroupNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Jamf base URI and mobile device group ID, such as "
            "`https://example.jamfcloud.com/mobiledevicegroups/1`. Every Jamf Pro server "
            "numbers its mobile device groups from 1."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    group_id: PropertyRef = PropertyRef(
        "group_id",
        extra_index=True,
        description="Jamf mobile device group ID, unique within one Jamf Pro server.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        description="Friendly name of the group.",
    )
    description: PropertyRef = PropertyRef(
        "description",
        description="Group description.",
    )
    membership_count: PropertyRef = PropertyRef(
        "membership_count",
        description="Number of members reported by Jamf.",
    )
    is_smart: PropertyRef = PropertyRef(
        "is_smart",
        description="Whether this is a smart group.",
    )


@dataclass(frozen=True)
class JamfTenantToMobileDeviceGroupRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class JamfTenantToMobileDeviceGroupRel(CartographyRelSchema):
    """Links a Jamf tenant to one of its mobile device groups."""

    target_node_label: str = "JamfTenant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TENANT_ID", set_in_kwargs=True)}
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: JamfTenantToMobileDeviceGroupRelProperties = (
        JamfTenantToMobileDeviceGroupRelProperties()
    )


@dataclass(frozen=True)
class JamfMobileDeviceGroupSchema(CartographyNodeSchema):
    """A group of mobile devices managed by Jamf."""

    label: str = "JamfMobileDeviceGroup"
    properties: JamfMobileDeviceGroupNodeProperties = (
        JamfMobileDeviceGroupNodeProperties()
    )
    sub_resource_relationship: JamfTenantToMobileDeviceGroupRel = (
        JamfTenantToMobileDeviceGroupRel()
    )
