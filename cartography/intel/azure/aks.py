import logging
from typing import Any

import neo4j
from azure.core.exceptions import ClientAuthenticationError
from azure.core.exceptions import HttpResponseError
from azure.mgmt.containerservice import ContainerServiceClient

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.azure.util.tag import transform_tags
from cartography.models.azure.aks_cluster import AzureKubernetesClusterSchema
from cartography.models.azure.aks_nodepool import AzureKubernetesNodePoolSchema
from cartography.models.azure.tags.aks_tag import AKSTagsSchema
from cartography.util import timeit

from .util.credentials import Credentials

logger = logging.getLogger(__name__)

# AKS is blocked by policy or not registered in the subscription. Any
# other error means the listing is incomplete, so it must not reach cleanup.
_PROVIDER_UNAVAILABLE_CODES = frozenset(
    {"DisallowedProvider", "MissingSubscriptionRegistration"},
)


def _get_resource_group_from_id(resource_id: str) -> str:
    """
    Helper function to parse the resource group name from a full resource ID string.
    """
    # CORRECTED: Convert to lowercase to handle case inconsistencies from the API.
    parts = resource_id.lower().split("/")
    try:
        # The resource group name is always the string after 'resourcegroups'
        rg_index = parts.index("resourcegroups")
        return parts[rg_index + 1]
    except (ValueError, IndexError):
        logger.warning(
            f"Could not parse resource group name from resource ID: {resource_id}"
        )
        return ""


@timeit
def get_aks_clusters(
    client: ContainerServiceClient, subscription_id: str
) -> list[dict] | None:
    """Return the subscription's clusters, or None if AKS is unavailable in it."""
    try:
        return [cluster.as_dict() for cluster in client.managed_clusters.list()]
    except HttpResponseError as error:
        if error.error is None or error.error.code not in _PROVIDER_UNAVAILABLE_CODES:
            raise
        logger.warning(
            "Skipping AKS for subscription %s: %s",
            subscription_id,
            error,
        )
        return None


@timeit
def get_agent_pools(
    client: ContainerServiceClient,
    cluster_name: str,
    resource_group_name: str,
) -> list[dict] | None:
    """Return the cluster's agent pools, or None if Azure did not list them."""
    try:
        return [
            pool.as_dict()
            for pool in client.agent_pools.list(resource_group_name, cluster_name)
        ]
    except (ClientAuthenticationError, HttpResponseError) as e:
        logger.warning(
            f"Failed to get agent pools for cluster {cluster_name}: {str(e)}"
        )
        return None


@timeit
def transform_aks_clusters(clusters: list[dict]) -> list[dict]:
    transformed_clusters: list[dict[str, Any]] = []
    for cluster in clusters:
        properties = cluster.get("properties", {}) or {}
        api_server_access_profile = properties.get("apiServerAccessProfile") or {}
        # AKS exposes two independent knobs that gate public API server reachability:
        # apiServerAccessProfile.enablePrivateCluster (classic private cluster) and
        # publicNetworkAccess=Disabled (API Server VNet Integration). Either one closes
        # the public network path.
        is_private_cluster = api_server_access_profile.get(
            "enablePrivateCluster", False
        )
        public_network_access = properties.get("publicNetworkAccess")
        public_network_disabled = public_network_access == "Disabled"
        # Azure omits aadProfile when Microsoft Entra integration is off.
        aad_profile = properties.get("aadProfile")
        transformed_cluster = {
            "id": cluster.get("id"),
            "name": cluster.get("name"),
            "location": cluster.get("location"),
            "provisioning_state": properties.get("provisioningState"),
            "kubernetes_version": properties.get("kubernetesVersion"),
            "fqdn": properties.get("fqdn"),
            "private_fqdn": properties.get("privateFQDN"),
            "node_resource_group": properties.get("nodeResourceGroup"),
            "oidc_issuer_url": (properties.get("oidcIssuerProfile") or {}).get(
                "issuerURL"
            ),
            "entra_integration_enabled": aad_profile is not None,
            "azure_rbac_enabled": bool((aad_profile or {}).get("enableAzureRBAC")),
            "local_accounts_disabled": bool(properties.get("disableLocalAccounts")),
            "power_state": (properties.get("powerState") or {}).get("code"),
            "authorized_ip_ranges": api_server_access_profile.get("authorizedIPRanges"),
            "api_server_public_access": not is_private_cluster
            and not public_network_disabled,
        }
        transformed_clusters.append(transformed_cluster)
    return transformed_clusters


@timeit
def transform_agent_pools(agent_pools: list[dict]) -> list[dict]:
    transformed_pools: list[dict[str, Any]] = []
    for pool in agent_pools:
        properties = pool.get("properties", {}) or {}
        transformed_pool = {
            "id": pool.get("id"),
            "name": pool.get("name"),
            "provisioning_state": properties.get("provisioningState"),
            "vm_size": properties.get("vmSize"),
            "os_type": properties.get("osType"),
            "count": properties.get("count"),
        }
        transformed_pools.append(transformed_pool)
    return transformed_pools


@timeit
def load_aks_clusters(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureKubernetesClusterSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_agent_pools(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    cluster_id: str,
    node_resource_group: str | None,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureKubernetesNodePoolSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
        CLUSTER_ID=cluster_id,
        NODE_RESOURCE_GROUP=node_resource_group,
    )


@timeit
def load_aks_tags(
    neo4j_session: neo4j.Session,
    subscription_id: str,
    clusters: list[dict],
    update_tag: int,
) -> None:
    """
    Sync tags for AKS clusters.
    """
    tags = transform_tags(clusters, subscription_id)
    load(
        neo4j_session,
        AKSTagsSchema(),
        tags,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup_clusters(neo4j_session: neo4j.Session, common_job_parameters: dict) -> None:
    GraphJob.from_node_schema(
        AzureKubernetesClusterSchema(), common_job_parameters
    ).run(neo4j_session)


@timeit
def cleanup_aks_tags(neo4j_session: neo4j.Session, common_job_parameters: dict) -> None:
    GraphJob.from_node_schema(AKSTagsSchema(), common_job_parameters).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    logger.info(f"Syncing Azure Kubernetes Service for subscription {subscription_id}.")
    client = ContainerServiceClient(credentials.credential, subscription_id)

    clusters = get_aks_clusters(client, subscription_id)
    if clusters is None:
        return
    transformed_clusters = transform_aks_clusters(clusters)
    load_aks_clusters(neo4j_session, transformed_clusters, subscription_id, update_tag)
    load_aks_tags(neo4j_session, subscription_id, clusters, update_tag)

    for cluster in clusters:
        cluster_id = cluster.get("id")
        if not cluster_id:
            continue

        resource_group_name = _get_resource_group_from_id(cluster_id)
        if resource_group_name:
            agent_pools = get_agent_pools(client, cluster["name"], resource_group_name)
            if agent_pools is None:
                continue
            transformed_pools = transform_agent_pools(agent_pools)
            load_agent_pools(
                neo4j_session,
                transformed_pools,
                subscription_id,
                cluster_id,
                (cluster.get("properties") or {}).get("nodeResourceGroup"),
                update_tag,
            )

            pool_cleanup_params = common_job_parameters.copy()
            pool_cleanup_params["CLUSTER_ID"] = cluster_id
            GraphJob.from_node_schema(
                AzureKubernetesNodePoolSchema(), pool_cleanup_params
            ).run(neo4j_session)

    cleanup_clusters(neo4j_session, common_job_parameters)
    cleanup_aks_tags(neo4j_session, common_job_parameters)
