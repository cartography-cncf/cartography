from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class VultrReservedIPNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr reserved IP ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    label: PropertyRef = PropertyRef("label", description="User-supplied label.")
    region: PropertyRef = PropertyRef(
        "region",
        description="Vultr region ID, for example `ewr`.",
    )
    ip_type: PropertyRef = PropertyRef(
        "ip_type",
        description="IP version: `v4` or `v6`.",
    )
    subnet: PropertyRef = PropertyRef(
        "subnet",
        extra_index=True,
        description="Reserved IP address, or the network address of a reserved IPv6 subnet.",
    )
    subnet_size: PropertyRef = PropertyRef(
        "subnet_size",
        description="Prefix length of the reservation: 32 for one IPv4 address.",
    )
    ip_address: PropertyRef = PropertyRef(
        "ip_address",
        extra_index=True,
        description=(
            "The reserved address when the reservation is a single address "
            "(IPv4 /32 or IPv6 /128); null for a subnet."
        ),
    )
    instance_id: PropertyRef = PropertyRef(
        "instance_id",
        description="ID of the instance the reserved IP is attached to, if any.",
    )


@dataclass(frozen=True)
class VultrReservedIPToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrReservedIPToAccountRel(CartographyRelSchema):
    """A Vultr account contains the reserved IP as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrReservedIPToAccountRelProperties = (
        VultrReservedIPToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrReservedIPToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrReservedIPToInstanceRel(CartographyRelSchema):
    """The reserved IP is attached to an instance."""

    target_node_label: str = "VultrInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("instance_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ATTACHED_TO"
    properties: VultrReservedIPToInstanceRelProperties = (
        VultrReservedIPToInstanceRelProperties()
    )


@dataclass(frozen=True)
class VultrReservedIPSchema(CartographyNodeSchema):
    """A Vultr reserved IP: a static IP address or IPv6 subnet held by the account."""

    label: str = "VultrReservedIP"
    properties: VultrReservedIPNodeProperties = VultrReservedIPNodeProperties()
    sub_resource_relationship: VultrReservedIPToAccountRel = (
        VultrReservedIPToAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [VultrReservedIPToInstanceRel()],
    )
