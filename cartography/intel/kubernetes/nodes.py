import json
import logging
import re
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any
from typing import NamedTuple

import neo4j
from kubernetes.client.exceptions import ApiException
from kubernetes.client.models import V1Node

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.container_arch import normalize_architecture
from cartography.intel.container_arch import normalize_os
from cartography.intel.gcp.gke_utils import instance_id_from_provider_id
from cartography.intel.kubernetes.util import format_resource_quantities
from cartography.intel.kubernetes.util import get_gke_cluster_ref
from cartography.intel.kubernetes.util import get_gpu_quantity
from cartography.intel.kubernetes.util import k8s_paginate
from cartography.intel.kubernetes.util import k8s_paginate_pages
from cartography.intel.kubernetes.util import K8sClient
from cartography.models.kubernetes.nodes import KubernetesNodeSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


class NodePlatform(NamedTuple):
    architecture_normalized: str
    os_normalized: str | None


def get_nodes(client: K8sClient) -> Iterator[V1Node]:
    return k8s_paginate(client.core.list_node)


def _ec2_instance_id_from_provider_id(provider_id: str | None) -> str | None:
    """Extract the EC2 instance id from an EKS node's providerID.

    EKS sets ``spec.providerID`` to ``aws:///<availability-zone>/<instance-id>``.
    Other providers (GCE, Azure) use different formats and return None.
    """
    if not provider_id or not provider_id.startswith("aws://"):
        return None
    instance_id = provider_id.rsplit("/", 1)[-1]
    return instance_id if instance_id.startswith("i-") else None


# AKS sets `spec.providerID` to
# `azure:///subscriptions/<sub>/resourceGroups/<node resource group>/providers/...`.
_AZURE_PROVIDER_ID = re.compile(
    r"^azure:///subscriptions/([^/]+)/resourceGroups/([^/]+)/", re.IGNORECASE
)


def _azure_scope_from_provider_id(
    provider_id: str | None,
) -> tuple[str | None, str | None]:
    match = _AZURE_PROVIDER_ID.match(provider_id or "")
    if not match:
        return None, None
    return match.group(1).lower(), match.group(2).lower()


def get_azure_scope(client: K8sClient) -> tuple[str | None, str | None]:
    """Return an AKS cluster's subscription and node resource group, lowercased.

    The Kubernetes API reports them only in the nodes' providerIDs. One small page is
    enough, and it bounds the cost on clusters whose nodes have no providerID.
    """
    try:
        for node in next(k8s_paginate_pages(client.core.list_node, limit=10), []):
            provider_id = node.spec.provider_id if node.spec else None
            # Virtual nodes and nodes that are still joining have no providerID.
            if provider_id:
                return _azure_scope_from_provider_id(provider_id)
    except ApiException as err:
        if err.status not in (401, 403):
            raise
        logger.warning(
            "Cartography lacks permission to list nodes on cluster %s (status %s). "
            "Skipping the link to its AKS cluster.",
            client.name,
            err.status,
        )
    return None, None


def transform_nodes(
    nodes: Iterable[V1Node],
    cluster_name: str,
    gke_resource_name: str | None = None,
) -> list[dict[str, Any]]:
    transformed = []
    for node in nodes:
        ni = node.status.node_info if node.status else None
        provider_id = getattr(getattr(node, "spec", None), "provider_id", None)
        labels = node.metadata.labels or {}
        capacity = node.status.capacity if node.status else None
        allocatable = node.status.allocatable if node.status else None
        gke_node_pool = labels.get("cloud.google.com/gke-nodepool")
        azure_subscription_id, azure_resource_group = _azure_scope_from_provider_id(
            provider_id
        )
        aks_agent_pool = None
        if azure_subscription_id:
            aks_agent_pool = labels.get("kubernetes.azure.com/agentpool") or labels.get(
                "agentpool"
            )
        transformed.append(
            {
                "id": f"{cluster_name}/{node.metadata.name}",
                "name": node.metadata.name,
                "provider_id": provider_id,
                "instance_id": _ec2_instance_id_from_provider_id(provider_id),
                "gcp_instance_id": instance_id_from_provider_id(provider_id),
                "azure_subscription_id": azure_subscription_id,
                "azure_resource_group": azure_resource_group,
                "aks_agent_pool": aks_agent_pool,
                "gke_node_pool": gke_node_pool,
                "gke_node_pool_id": (
                    f"{gke_resource_name}/nodePools/{gke_node_pool}"
                    if gke_resource_name and gke_node_pool
                    else None
                ),
                "labels": json.dumps(labels, sort_keys=True),
                "capacity": format_resource_quantities(capacity),
                "allocatable": format_resource_quantities(allocatable),
                "gpu_capacity": get_gpu_quantity(capacity),
                "gpu_allocatable": get_gpu_quantity(allocatable),
                "gpu_product": labels.get("nvidia.com/gpu.product")
                or labels.get("cloud.google.com/gke-accelerator"),
                "architecture": getattr(ni, "architecture", None),
                "architecture_normalized": normalize_architecture(
                    getattr(ni, "architecture", None),
                ),
                "os": getattr(ni, "operating_system", None),
                "os_image": getattr(ni, "os_image", None),
                "kernel_version": getattr(ni, "kernel_version", None),
                "container_runtime_version": getattr(
                    ni,
                    "container_runtime_version",
                    None,
                ),
                "kubelet_version": getattr(ni, "kubelet_version", None),
            }
        )
    return transformed


def load_nodes(
    session: neo4j.Session,
    nodes: list[dict[str, Any]],
    update_tag: int,
    cluster_id: str,
    cluster_name: str,
) -> None:
    load(
        session,
        KubernetesNodeSchema(),
        nodes,
        lastupdated=update_tag,
        CLUSTER_ID=cluster_id,
        CLUSTER_NAME=cluster_name,
    )


def cleanup(session: neo4j.Session, common_job_parameters: dict[str, Any]) -> None:
    logger.debug("Running cleanup job for KubernetesNode")
    GraphJob.from_node_schema(KubernetesNodeSchema(), common_job_parameters).run(
        session
    )


@timeit
def sync_nodes(
    session: neo4j.Session,
    client: K8sClient,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> dict[str, NodePlatform]:
    gke_ref = get_gke_cluster_ref(client)
    try:
        transformed = transform_nodes(
            get_nodes(client), client.name, gke_ref.resource_name if gke_ref else None
        )
    except ApiException as err:
        if err.status in (401, 403):
            # A partial nodes snapshot cannot be told apart from an empty one, so skip
            # load + cleanup and keep the previous data, like `sync_secrets`.
            logger.warning(
                "Cartography lacks permission to list nodes on cluster %s (status %s). "
                "Skipping nodes sync and preserving previously synced data.",
                client.name,
                err.status,
            )
            return {}
        raise
    load_nodes(
        session,
        transformed,
        update_tag,
        common_job_parameters["CLUSTER_ID"],
        client.name,
    )
    cleanup(session, common_job_parameters)
    # Return a node-name → platform lookup so callers can stamp the runtime
    # architecture and OS onto pods and containers without a graph traversal.
    return {
        n["name"]: NodePlatform(n["architecture_normalized"], normalize_os(n["os"]))
        for n in transformed
        if n.get("architecture_normalized")
    }
