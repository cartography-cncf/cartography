import logging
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
from cartography.models.ontology.labels import COMPUTE_CLUSTER

logger = logging.getLogger(__name__)


# --- Node Definitions ---
@dataclass(frozen=True)
class AzureKubernetesClusterProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Full Azure resource ID of the AKS cluster."
    )
    name: PropertyRef = PropertyRef("name", description="Name of the AKS cluster.")
    subscription_id: PropertyRef = PropertyRef(
        "AZURE_SUBSCRIPTION_ID",
        set_in_kwargs=True,
        description="ID of the Azure subscription that contains the cluster.",
    )
    location: PropertyRef = PropertyRef(
        "location", description="Azure region where the cluster is deployed."
    )
    provisioning_state: PropertyRef = PropertyRef(
        "provisioning_state",
        description="Current provisioning state of the cluster.",
    )
    kubernetes_version: PropertyRef = PropertyRef(
        "kubernetes_version",
        description="Kubernetes version running on the cluster.",
    )
    fqdn: PropertyRef = PropertyRef(
        "fqdn", description="Fully qualified domain name of the API server."
    )
    private_fqdn: PropertyRef = PropertyRef(
        "private_fqdn",
        description="Fully qualified domain name of the API server's private endpoint; null when the cluster isn't a private cluster.",
    )
    node_resource_group: PropertyRef = PropertyRef(
        "node_resource_group",
        description="Name of the resource group that holds the cluster's nodes and load balancers. Azure requires a separate one for each cluster, so the name and the subscription identify the cluster.",
    )
    oidc_issuer_url: PropertyRef = PropertyRef(
        "oidc_issuer_url",
        description="Issuer URL of the cluster's ServiceAccount tokens; null when the cluster's OIDC issuer is disabled.",
    )
    entra_integration_enabled: PropertyRef = PropertyRef(
        "entra_integration_enabled",
        description="Whether the API server accepts Microsoft Entra ID tokens.",
    )
    azure_rbac_enabled: PropertyRef = PropertyRef(
        "azure_rbac_enabled",
        description="Whether Azure role assignments authorize requests to the Kubernetes API, in addition to Kubernetes RBAC.",
    )
    local_accounts_disabled: PropertyRef = PropertyRef(
        "local_accounts_disabled",
        description="Whether the cluster's static, non-Entra credentials are disabled.",
    )
    power_state: PropertyRef = PropertyRef(
        "power_state",
        description="Whether the cluster is running (`Running` or `Stopped`).",
    )
    authorized_ip_ranges: PropertyRef = PropertyRef(
        "authorized_ip_ranges",
        description="CIDR ranges that can reach the public API server; null or empty when any address can.",
    )
    api_server_public_access: PropertyRef = PropertyRef(
        "api_server_public_access",
        description="Whether the Kubernetes API server is reachable from public networks.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


# --- Relationship Definitions ---
@dataclass(frozen=True)
class AzureKubernetesClusterToSubscriptionRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureKubernetesClusterToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the AKS cluster as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureKubernetesClusterToSubscriptionRelProperties = (
        AzureKubernetesClusterToSubscriptionRelProperties()
    )


# --- Main Schema ---
@dataclass(frozen=True)
class AzureKubernetesClusterSchema(CartographyNodeSchema):
    """An Azure Kubernetes Service cluster."""

    label: str = "AzureKubernetesCluster"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([COMPUTE_CLUSTER])
    properties: AzureKubernetesClusterProperties = AzureKubernetesClusterProperties()
    sub_resource_relationship: AzureKubernetesClusterToSubscriptionRel = (
        AzureKubernetesClusterToSubscriptionRel()
    )
