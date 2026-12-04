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
class AzureContainerRegistryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Full Azure resource ID of the container registry."
    )
    name: PropertyRef = PropertyRef("name", description="Name of the registry.")
    location: PropertyRef = PropertyRef(
        "location", description="Azure region where the registry is hosted."
    )
    login_server: PropertyRef = PropertyRef(
        "login_server",
        extra_index=True,
        description="Registry host name used to push and pull images, e.g. `myregistry.azurecr.io`.",
    )
    sku_name: PropertyRef = PropertyRef(
        "sku_name", description="Service tier: `Basic`, `Standard` or `Premium`."
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date", description="Timestamp when the registry was created."
    )
    provisioning_state: PropertyRef = PropertyRef(
        "provisioning_state", description="Provisioning state of the registry."
    )
    admin_user_enabled: PropertyRef = PropertyRef(
        "admin_user_enabled",
        description="Whether the shared admin user, whose password grants push and pull, is enabled.",
    )
    anonymous_pull_enabled: PropertyRef = PropertyRef(
        "anonymous_pull_enabled",
        description="Whether anyone can pull images from the registry without authenticating.",
    )
    public_network_access: PropertyRef = PropertyRef(
        "public_network_access",
        description="Whether the registry accepts traffic from public networks: `Enabled` or `Disabled`.",
    )
    network_rule_default_action: PropertyRef = PropertyRef(
        "network_rule_default_action",
        description="Action for traffic that matches no network rule: `Allow` or `Deny`.",
    )
    network_rule_bypass_options: PropertyRef = PropertyRef(
        "network_rule_bypass_options",
        description="Whether trusted Azure services bypass the network rules: `AzureServices` or `None`.",
    )
    data_endpoint_enabled: PropertyRef = PropertyRef(
        "data_endpoint_enabled",
        description="Whether the registry serves layers from dedicated regional data endpoints.",
    )
    zone_redundancy: PropertyRef = PropertyRef(
        "zone_redundancy", description="Zone redundancy: `Enabled` or `Disabled`."
    )
    encryption_status: PropertyRef = PropertyRef(
        "encryption_status",
        description="Whether customer-managed key encryption is `enabled` or `disabled`.",
    )
    export_policy_status: PropertyRef = PropertyRef(
        "export_policy_status",
        description="Whether artifacts can be exported out of the registry: `enabled` or `disabled`.",
    )
    arm_token_auth_status: PropertyRef = PropertyRef(
        "arm_token_auth_status",
        description="Whether the registry accepts Entra tokens issued for Azure Resource Manager: `enabled` or `disabled`. When disabled, only tokens for the registry audience can read its contents.",
    )
    role_assignment_mode: PropertyRef = PropertyRef(
        "role_assignment_mode",
        description="Permissions mode from `properties.roleAssignmentMode`: `LegacyRegistryPermissions` (RBAC Registry Permissions) or `AbacRepositoryPermissions` (RBAC Registry + ABAC Repository Permissions). In ABAC mode only the Container Registry Repository roles grant access to the registry's contents, and ABAC conditions can scope them to repositories.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryToSubscriptionRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerRegistryToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the container registry as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerRegistryToSubscriptionRelProperties = (
        AzureContainerRegistryToSubscriptionRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerRegistrySchema(CartographyNodeSchema):
    """An Azure Container Registry, which hosts repositories of container images."""

    label: str = "AzureContainerRegistry"
    properties: AzureContainerRegistryNodeProperties = (
        AzureContainerRegistryNodeProperties()
    )
    sub_resource_relationship: AzureContainerRegistryToSubscriptionRel = (
        AzureContainerRegistryToSubscriptionRel()
    )
