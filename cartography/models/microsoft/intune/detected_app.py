from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import MatchLinkSubResource
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class IntuneDetectedAppNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Microsoft tenant ID and `application_key`, joined by a slash. An app "
            "that several tenants report has one node per tenant."
        ),
    )
    application_key: PropertyRef = PropertyRef(
        "application_key",
        extra_index=True,
        description=(
            "`ApplicationKey` from the Intune discovered apps reports. Every tenant "
            "that reports the same app can report the same key."
        ),
    )
    application_id: PropertyRef = PropertyRef(
        "application_id",
        description="Application ID reported by Intune when available.",
    )
    display_name: PropertyRef = PropertyRef(
        "display_name", description="Display name of the detected application."
    )
    version: PropertyRef = PropertyRef(
        "version", description="Detected application version."
    )
    device_count: PropertyRef = PropertyRef(
        "device_count", description="Number of devices with the application detected."
    )
    publisher: PropertyRef = PropertyRef(
        "publisher", description="Publisher of the detected application."
    )
    platform: PropertyRef = PropertyRef(
        "platform", description="Platform on which the application was detected."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class IntuneDetectedAppRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class IntuneManagedDeviceHasAppRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label",
        set_in_kwargs=True,
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)


# (:IntuneDetectedApp)<-[:RESOURCE]-(:AzureTenant)
@dataclass(frozen=True)
class IntuneDetectedAppToTenantRel(CartographyRelSchema):
    """Links a Microsoft tenant to a detected Intune application."""

    target_node_label: str = "AzureTenant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TENANT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: IntuneDetectedAppRelProperties = IntuneDetectedAppRelProperties()


# (:IntuneManagedDevice)-[:HAS_APP]->(:IntuneDetectedApp)
@dataclass(frozen=True)
class IntuneManagedDeviceToDetectedAppMatchLink(CartographyRelSchema):
    """Links an Intune managed device to an application detected on it."""

    target_node_label: str = "IntuneManagedDevice"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("device_id")},
    )
    source_node_label: str = "IntuneDetectedApp"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("app_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_APP"
    properties: IntuneManagedDeviceHasAppRelProperties = (
        IntuneManagedDeviceHasAppRelProperties()
    )
    source_node_sub_resource: MatchLinkSubResource = MatchLinkSubResource(
        target_node_label="AzureTenant",
        target_node_matcher=make_target_node_matcher(
            {"id": PropertyRef("_sub_resource_id", set_in_kwargs=True)},
        ),
        direction=LinkDirection.INWARD,
        rel_label="RESOURCE",
    )
    target_node_sub_resource: MatchLinkSubResource = MatchLinkSubResource(
        target_node_label="AzureTenant",
        target_node_matcher=make_target_node_matcher(
            {"id": PropertyRef("_sub_resource_id", set_in_kwargs=True)},
        ),
        direction=LinkDirection.INWARD,
        rel_label="RESOURCE",
    )


@dataclass(frozen=True)
class IntuneDetectedAppSchema(CartographyNodeSchema):
    """
    An application detected on devices managed by Microsoft Intune.

    The node belongs to one Microsoft tenant, so its ID starts with the tenant ID,
    and `application_key` holds the key from the Intune reports.
    """

    label: str = "IntuneDetectedApp"
    properties: IntuneDetectedAppNodeProperties = IntuneDetectedAppNodeProperties()
    sub_resource_relationship: IntuneDetectedAppToTenantRel = (
        IntuneDetectedAppToTenantRel()
    )
    other_relationships: OtherRelationships = OtherRelationships([])
