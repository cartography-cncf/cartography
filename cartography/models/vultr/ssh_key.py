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
class VultrSSHKeyNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr SSH key ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef("name", description="User-supplied key name.")
    ssh_key: PropertyRef = PropertyRef(
        "ssh_key",
        description="Public half of the key in OpenSSH format.",
    )
    fingerprint: PropertyRef = PropertyRef(
        "fingerprint",
        extra_index=True,
        description="SHA256 fingerprint of the public key, as `ssh-keygen -l` prints it.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="Key creation timestamp.",
    )


@dataclass(frozen=True)
class VultrSSHKeyToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrSSHKeyToAccountRel(CartographyRelSchema):
    """A Vultr account contains the SSH key as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrSSHKeyToAccountRelProperties = VultrSSHKeyToAccountRelProperties()


@dataclass(frozen=True)
class VultrSSHKeySchema(CartographyNodeSchema):
    """
    A public SSH key stored in a Vultr account.

    Vultr installs these keys on instances at deploy time but does not report
    which keys an instance received, so the key links to the account only.
    """

    label: str = "VultrSSHKey"
    properties: VultrSSHKeyNodeProperties = VultrSSHKeyNodeProperties()
    sub_resource_relationship: VultrSSHKeyToAccountRel = VultrSSHKeyToAccountRel()
