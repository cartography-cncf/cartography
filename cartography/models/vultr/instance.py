from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import COMPUTE_INSTANCE


@dataclass(frozen=True)
class VultrInstanceNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr instance ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    label: PropertyRef = PropertyRef(
        "label",
        description="User-supplied instance label, which Vultr shows as its name.",
    )
    hostname: PropertyRef = PropertyRef(
        "hostname",
        extra_index=True,
        description="Hostname set on the instance.",
    )
    region: PropertyRef = PropertyRef(
        "region",
        description="Vultr region ID, for example `ewr`.",
    )
    plan: PropertyRef = PropertyRef(
        "plan",
        description="Vultr plan ID, which sets the instance size.",
    )
    vcpu_count: PropertyRef = PropertyRef(
        "vcpu_count",
        description="Number of virtual CPUs.",
    )
    ram: PropertyRef = PropertyRef("ram", description="Memory in MB.")
    disk: PropertyRef = PropertyRef("disk", description="Disk size in GB.")
    allowed_bandwidth: PropertyRef = PropertyRef(
        "allowed_bandwidth",
        description="Monthly bandwidth allowance in GB.",
    )
    os: PropertyRef = PropertyRef("os", description="Operating system name.")
    os_id: PropertyRef = PropertyRef("os_id", description="Vultr operating system ID.")
    app_id: PropertyRef = PropertyRef(
        "app_id",
        description="Vultr Marketplace application ID, when deployed from an app.",
    )
    image_id: PropertyRef = PropertyRef(
        "image_id",
        description="Vultr Marketplace image ID, when deployed from an image.",
    )
    snapshot_id: PropertyRef = PropertyRef(
        "snapshot_id",
        description="ID of the snapshot the instance was deployed from.",
    )
    is_os_eol: PropertyRef = PropertyRef(
        "is_os_eol",
        description="Whether the operating system has reached end of life.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Subscription status: `active`, `pending`, `suspended` or `resizing`.",
    )
    power_status: PropertyRef = PropertyRef(
        "power_status",
        description="Power state: `running` or `stopped`.",
    )
    server_status: PropertyRef = PropertyRef(
        "server_status",
        description="Server health, for example `ok`, `locked` or `installingbooting`.",
    )
    main_ip: PropertyRef = PropertyRef(
        "main_ip",
        extra_index=True,
        description="Primary public IPv4 address.",
    )
    netmask_v4: PropertyRef = PropertyRef(
        "netmask_v4",
        description="Netmask of the primary IPv4 address.",
    )
    gateway_v4: PropertyRef = PropertyRef(
        "gateway_v4",
        description="IPv4 gateway of the instance.",
    )
    internal_ip: PropertyRef = PropertyRef(
        "internal_ip",
        description="Private IPv4 address on the instance's VPC.",
    )
    v6_main_ip: PropertyRef = PropertyRef(
        "v6_main_ip",
        description="Primary public IPv6 address.",
    )
    v6_network: PropertyRef = PropertyRef(
        "v6_network",
        description="IPv6 network assigned to the instance.",
    )
    v6_network_size: PropertyRef = PropertyRef(
        "v6_network_size",
        description="Prefix length of the IPv6 network.",
    )
    firewall_group_id: PropertyRef = PropertyRef(
        "firewall_group_id",
        description="ID of the firewall group attached to the instance.",
    )
    features: PropertyRef = PropertyRef(
        "features",
        description="Enabled features, for example `auto_backups` or `ipv6`.",
    )
    tags: PropertyRef = PropertyRef(
        "tags", description="Tags assigned to the instance."
    )
    user_scheme: PropertyRef = PropertyRef(
        "user_scheme",
        description="Default login user scheme on Linux: `root` or `limited`.",
    )
    vke_cluster_id: PropertyRef = PropertyRef(
        "vke_cluster_id",
        description="ID of the Vultr Kubernetes Engine cluster the instance is a node of.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="Instance creation timestamp.",
    )


@dataclass(frozen=True)
class VultrInstanceToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrInstanceToAccountRel(CartographyRelSchema):
    """A Vultr account contains the instance as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrInstanceToAccountRelProperties = (
        VultrInstanceToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrFirewallGroupToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrFirewallGroupToInstanceRel(CartographyRelSchema):
    """A firewall group filters inbound traffic to the instance."""

    target_node_label: str = "VultrFirewallGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("firewall_group_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "PROTECTS"
    properties: VultrFirewallGroupToInstanceRelProperties = (
        VultrFirewallGroupToInstanceRelProperties()
    )


@dataclass(frozen=True)
class VultrInstanceToVPCRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrInstanceToVPCRel(CartographyRelSchema):
    """The instance is attached to a VPC."""

    target_node_label: str = "VultrVPC"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("vpc_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF_VULTR_VPC"
    properties: VultrInstanceToVPCRelProperties = VultrInstanceToVPCRelProperties()


@dataclass(frozen=True)
class VultrInstanceSchema(CartographyNodeSchema):
    """
    A Vultr cloud compute instance.

    The API also returns the instance's initial root password and a console
    URL that embeds an access token. Cartography does not store either.
    """

    label: str = "VultrInstance"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([COMPUTE_INSTANCE])
    properties: VultrInstanceNodeProperties = VultrInstanceNodeProperties()
    sub_resource_relationship: VultrInstanceToAccountRel = VultrInstanceToAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            VultrFirewallGroupToInstanceRel(),
            VultrInstanceToVPCRel(),
        ],
    )
