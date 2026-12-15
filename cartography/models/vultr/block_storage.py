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
from cartography.models.ontology.labels import BLOCK_STORAGE


@dataclass(frozen=True)
class VultrBlockStorageNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr block storage ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    label: PropertyRef = PropertyRef("label", description="User-supplied label.")
    region: PropertyRef = PropertyRef(
        "region",
        description="Vultr region ID, for example `ewr`.",
    )
    size_gb: PropertyRef = PropertyRef("size_gb", description="Volume size in GB.")
    status: PropertyRef = PropertyRef(
        "status",
        description="Volume status, for example `active` or `pending`.",
    )
    block_type: PropertyRef = PropertyRef(
        "block_type",
        description="Storage tier: `high_perf` (NVMe) or `storage_opt` (HDD).",
    )
    mount_id: PropertyRef = PropertyRef(
        "mount_id",
        description="Identifier the volume is exposed under inside the instance.",
    )
    attached_to_instance: PropertyRef = PropertyRef(
        "attached_to_instance",
        description="ID of the instance the volume is attached to, if any.",
    )
    bootable: PropertyRef = PropertyRef(
        "bootable",
        description="Whether the volume can boot an instance.",
    )
    os_id: PropertyRef = PropertyRef(
        "os_id",
        description="Vultr operating system ID installed on a bootable volume.",
    )
    snapshot_id: PropertyRef = PropertyRef(
        "snapshot_id",
        description="ID of the snapshot the volume was created from.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="Volume creation timestamp.",
    )


@dataclass(frozen=True)
class VultrBlockStorageToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrBlockStorageToAccountRel(CartographyRelSchema):
    """A Vultr account contains the block storage volume as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrBlockStorageToAccountRelProperties = (
        VultrBlockStorageToAccountRelProperties()
    )


@dataclass(frozen=True)
class VultrBlockStorageToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrBlockStorageToInstanceRel(CartographyRelSchema):
    """The block storage volume is attached to an instance."""

    target_node_label: str = "VultrInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("attached_to_instance")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ATTACHED_TO"
    properties: VultrBlockStorageToInstanceRelProperties = (
        VultrBlockStorageToInstanceRelProperties()
    )


@dataclass(frozen=True)
class VultrBlockStorageSchema(CartographyNodeSchema):
    """A Vultr block storage volume."""

    label: str = "VultrBlockStorage"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([BLOCK_STORAGE])
    properties: VultrBlockStorageNodeProperties = VultrBlockStorageNodeProperties()
    sub_resource_relationship: VultrBlockStorageToAccountRel = (
        VultrBlockStorageToAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [VultrBlockStorageToInstanceRel()],
    )
