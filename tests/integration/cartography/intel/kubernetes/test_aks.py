from kubernetes.client.models import V1Node
from kubernetes.client.models import V1NodeSpec
from kubernetes.client.models import V1ObjectMeta

import cartography.intel.azure.aks as aks
from cartography.analysis.kubernetes.analysis import K8S_AKS_CLUSTER
from cartography.intel.kubernetes.clusters import load_kubernetes_cluster
from cartography.intel.kubernetes.nodes import cleanup
from cartography.intel.kubernetes.nodes import load_nodes
from cartography.intel.kubernetes.nodes import transform_nodes
from cartography.util import run_typed_analysis_job

SUBSCRIPTION_ID = "00000000-0000-0000-0000-0000000000AA"
OTHER_SUBSCRIPTION_ID = "00000000-0000-0000-0000-0000000000BB"
NODE_RG = "MC_rg-prod_shared-name_eastus"
OTHER_NODE_RG = "MC_rg-dev_shared-name_eastus"
CLUSTER_ID = "aks-links-kube-system-uid"
OTHER_CLUSTER_ID = "aks-links-other-kube-system-uid"
TAG = 1700000000


def _aks_cluster(subscription_id: str, resource_group: str, node_rg: str) -> dict:
    return {
        "id": (
            f"/subscriptions/{subscription_id}/resourceGroups/{resource_group}"
            "/providers/Microsoft.ContainerService/managedClusters/shared-name"
        ),
        "name": "shared-name",
        "location": "eastus",
        "properties": {"nodeResourceGroup": node_rg},
    }


PROD = _aks_cluster(SUBSCRIPTION_ID, "rg-prod", NODE_RG)
DEV = _aks_cluster(SUBSCRIPTION_ID, "rg-dev", OTHER_NODE_RG)
# The node resource group name is only unique within a subscription.
OTHER_SUBSCRIPTION = _aks_cluster(OTHER_SUBSCRIPTION_ID, "rg-prod", NODE_RG)


def _load_azure(neo4j_session) -> None:
    for subscription_id, clusters in (
        (SUBSCRIPTION_ID, [PROD, DEV]),
        (OTHER_SUBSCRIPTION_ID, [OTHER_SUBSCRIPTION]),
    ):
        neo4j_session.run("MERGE (:AzureSubscription{id: $id})", id=subscription_id)
        aks.load_aks_clusters(
            neo4j_session, aks.transform_aks_clusters(clusters), subscription_id, TAG
        )
        for cluster in clusters:
            pools = [
                {"id": f"{cluster['id']}/agentPools/{name}", "name": name}
                for name in ("system", "user")
            ]
            aks.load_agent_pools(
                neo4j_session,
                aks.transform_agent_pools(pools),
                subscription_id,
                cluster["id"],
                TAG,
            )


def _sync_cluster(neo4j_session, cluster_id: str, node_rg: str, tag: int) -> None:
    # The kubelet reports the node resource group in lowercase.
    provider_id = (
        f"azure:///subscriptions/{SUBSCRIPTION_ID.lower()}/resourceGroups"
        f"/{node_rg.lower()}/providers/Microsoft.Compute/virtualMachineScaleSets"
        "/aks-vmss/virtualMachines/0"
    )
    nodes = [
        V1Node(
            metadata=V1ObjectMeta(name=f"aks-{pool}-0", labels={label: pool}),
            spec=V1NodeSpec(provider_id=provider_id),
        )
        for label, pool in (
            ("kubernetes.azure.com/agentpool", "system"),
            ("agentpool", "user"),
        )
    ]
    load_kubernetes_cluster(
        neo4j_session, [{"id": cluster_id, "name": cluster_id}], tag
    )
    load_nodes(
        neo4j_session, transform_nodes(nodes, cluster_id), tag, cluster_id, cluster_id
    )
    params = {"UPDATE_TAG": tag, "CLUSTER_ID": cluster_id}
    cleanup(neo4j_session, params)
    run_typed_analysis_job(K8S_AKS_CLUSTER, neo4j_session, params)


def _mapped(neo4j_session) -> set[tuple[str, str]]:
    result = neo4j_session.run(
        "MATCH (a:AzureKubernetesCluster)-[:MAPS_TO]->(k:KubernetesCluster) "
        "WHERE k.id IN $ids RETURN a.id AS aks, k.id AS k",
        ids=[CLUSTER_ID, OTHER_CLUSTER_ID],
    )
    return {(r["aks"], r["k"]) for r in result}


def _pools(neo4j_session, cluster_name: str) -> set[tuple[str, str]]:
    result = neo4j_session.run(
        "MATCH (n:KubernetesNode{cluster_name: $name})-[:MEMBER_OF]->"
        "(p:AzureKubernetesAgentPool) RETURN n.name AS node, p.id AS pool",
        name=cluster_name,
    )
    return {(r["node"], r["pool"]) for r in result}


def test_aks_cluster_and_agent_pools_link(neo4j_session):
    _load_azure(neo4j_session)
    _sync_cluster(neo4j_session, CLUSTER_ID, NODE_RG, TAG)
    _sync_cluster(neo4j_session, OTHER_CLUSTER_ID, OTHER_NODE_RG, TAG)

    assert _mapped(neo4j_session) == {
        (PROD["id"], CLUSTER_ID),
        (DEV["id"], OTHER_CLUSTER_ID),
    }
    assert _pools(neo4j_session, CLUSTER_ID) == {
        ("aks-system-0", f"{PROD['id']}/agentPools/system"),
        ("aks-user-0", f"{PROD['id']}/agentPools/user"),
    }


def test_stale_aks_links_are_removed_only_for_the_synced_cluster(neo4j_session):
    _load_azure(neo4j_session)
    _sync_cluster(neo4j_session, CLUSTER_ID, NODE_RG, TAG)
    _sync_cluster(neo4j_session, OTHER_CLUSTER_ID, OTHER_NODE_RG, TAG)

    _sync_cluster(neo4j_session, CLUSTER_ID, "MC_not-in-azure_eastus", TAG + 1)

    assert _mapped(neo4j_session) == {(DEV["id"], OTHER_CLUSTER_ID)}
    assert _pools(neo4j_session, CLUSTER_ID) == set()
    assert len(_pools(neo4j_session, OTHER_CLUSTER_ID)) == 2
