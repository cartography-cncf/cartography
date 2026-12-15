from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import VIRTUAL_NETWORK


@dataclass(frozen=True)
class VultrVPCNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr VPC ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    description: PropertyRef = PropertyRef(
        "description",
        description="User-supplied VPC description, which Vultr shows as its name.",
    )
    region: PropertyRef = PropertyRef(
        "region",
        description="Vultr region ID, for example `ewr`.",
    )
    v4_subnet: PropertyRef = PropertyRef(
        "v4_subnet",
        description="IPv4 network address of the VPC.",
    )
    v4_subnet_mask: PropertyRef = PropertyRef(
        "v4_subnet_mask",
        description="IPv4 prefix length of the VPC.",
    )
    cidr: PropertyRef = PropertyRef(
        "cidr",
        extra_index=True,
        description="IPv4 CIDR of the VPC, built from `v4_subnet` and `v4_subnet_mask`.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="VPC creation timestamp.",
    )


@dataclass(frozen=True)
class VultrVPCToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrVPCToAccountRel(CartographyRelSchema):
    """A Vultr account contains the VPC as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrVPCToAccountRelProperties = VultrVPCToAccountRelProperties()


@dataclass(frozen=True)
class VultrVPCSchema(CartographyNodeSchema):
    """A Vultr Virtual Private Cloud network."""

    label: str = "VultrVPC"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([VIRTUAL_NETWORK])
    properties: VultrVPCNodeProperties = VultrVPCNodeProperties()
    sub_resource_relationship: VultrVPCToAccountRel = VultrVPCToAccountRel()
