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
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class VultrUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Vultr user ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef("name", description="User display name.")
    email: PropertyRef = PropertyRef(
        "email",
        extra_index=True,
        description="User email address.",
    )
    api_enabled: PropertyRef = PropertyRef(
        "api_enabled",
        description="Whether the user may call the Vultr API with an API key.",
    )
    service_user: PropertyRef = PropertyRef(
        "service_user",
        description="Whether the user is a service user meant for automation.",
    )
    acls: PropertyRef = PropertyRef(
        "acls",
        description="Access-control permissions granted to the user.",
    )


@dataclass(frozen=True)
class VultrUserToAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class VultrUserToAccountRel(CartographyRelSchema):
    """A Vultr account contains the user as a resource."""

    target_node_label: str = "VultrAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ACCOUNT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: VultrUserToAccountRelProperties = VultrUserToAccountRelProperties()


@dataclass(frozen=True)
class VultrUserSchema(CartographyNodeSchema):
    """
    A sub-user of a Vultr account.

    `GET /users` lists the sub-users only, not the account owner. The account
    owner is represented by the VultrAccount node.
    """

    label: str = "VultrUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])
    properties: VultrUserNodeProperties = VultrUserNodeProperties()
    sub_resource_relationship: VultrUserToAccountRel = VultrUserToAccountRel()
