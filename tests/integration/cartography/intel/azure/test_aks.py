from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
from azure.core.exceptions import HttpResponseError

import cartography.intel.azure.aks as aks
from tests.data.azure.aks import MOCK_AGENT_POOLS
from tests.data.azure.aks import MOCK_CLUSTERS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789


@patch("cartography.intel.azure.aks.get_agent_pools")
@patch("cartography.intel.azure.aks.get_aks_clusters")
def test_sync_aks(mock_get_clusters, mock_get_pools, neo4j_session):
    """
    Test that we can correctly sync AKS cluster and agent pool data.
    """
    # Arrange
    mock_get_clusters.return_value = MOCK_CLUSTERS
    mock_get_pools.return_value = MOCK_AGENT_POOLS

    # Create the prerequisite AzureSubscription node
    neo4j_session.run(
        """
        MERGE (s:AzureSubscription{id: $sub_id})
        SET s.lastupdated = $update_tag
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
        update_tag=TEST_UPDATE_TAG,
    )

    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
    }

    # Act
    aks.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert Clusters
    public_cluster_id = MOCK_CLUSTERS[0]["id"]
    private_cluster_id = MOCK_CLUSTERS[1]["id"]
    vnet_cluster_id = MOCK_CLUSTERS[2]["id"]
    expected_nodes = {
        (public_cluster_id, "my-test-aks-cluster", True),
        (private_cluster_id, "my-private-aks-cluster", False),
        # publicNetworkAccess=Disabled closes the public path even when
        # enable_private_cluster is false (API Server VNet Integration).
        (vnet_cluster_id, "my-vnet-aks-cluster", False),
    }
    actual_nodes = check_nodes(
        neo4j_session,
        "AzureKubernetesCluster",
        ["id", "name", "api_server_public_access"],
    )
    assert actual_nodes == expected_nodes

    expected_rels = {
        (TEST_SUBSCRIPTION_ID, public_cluster_id),
        (TEST_SUBSCRIPTION_ID, private_cluster_id),
        (TEST_SUBSCRIPTION_ID, vnet_cluster_id),
    }
    actual_rels = check_rels(
        neo4j_session,
        "AzureSubscription",
        "id",
        "AzureKubernetesCluster",
        "id",
        "RESOURCE",
    )
    assert actual_rels == expected_rels

    # Assert Agent Pools (the same mocked pool is attached to every cluster in this fixture).
    pool_id = MOCK_AGENT_POOLS[0]["id"]

    expected_pool_nodes = {(pool_id, "agentpool")}
    actual_pool_nodes = check_nodes(
        neo4j_session, "AzureKubernetesAgentPool", ["id", "name"]
    )
    assert actual_pool_nodes == expected_pool_nodes

    expected_pool_rels = {
        (public_cluster_id, pool_id),
        (private_cluster_id, pool_id),
        (vnet_cluster_id, pool_id),
    }
    actual_pool_rels = check_rels(
        neo4j_session,
        "AzureKubernetesCluster",
        "id",
        "AzureKubernetesAgentPool",
        "id",
        "HAS_AGENT_POOL",
    )
    assert actual_pool_rels == expected_pool_rels


@patch("cartography.intel.azure.aks.ContainerServiceClient")
def test_sync_aks_preserves_clusters_and_pools_azure_did_not_list(
    mock_client, neo4j_session
):
    # Arrange: a sync that lists everything
    neo4j_session.run("MATCH (n:AzureKubernetesCluster) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AzureKubernetesAgentPool) DETACH DELETE n")
    neo4j_session.run(
        "MERGE (:AzureSubscription{id: $sub_id})", sub_id=TEST_SUBSCRIPTION_ID
    )
    clusters = [MagicMock(**{"as_dict.return_value": c}) for c in MOCK_CLUSTERS]
    pools = [MagicMock(**{"as_dict.return_value": p}) for p in MOCK_AGENT_POOLS]
    client = mock_client.return_value

    def found():
        return (
            check_nodes(neo4j_session, "AzureKubernetesCluster", ["id"]),
            check_nodes(neo4j_session, "AzureKubernetesAgentPool", ["id"]),
        )

    def sync(update_tag, cluster_list, pool_list):
        client.managed_clusters.list.side_effect = cluster_list
        client.agent_pools.list.side_effect = pool_list
        aks.sync(
            neo4j_session,
            MagicMock(),
            TEST_SUBSCRIPTION_ID,
            update_tag,
            {
                "UPDATE_TAG": update_tag,
                "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
            },
        )
        return found()

    listed = sync(TEST_UPDATE_TAG, lambda: iter(clusters), lambda *_args: iter(pools))
    outage = HttpResponseError("503")
    unavailable = HttpResponseError("AKS is not registered")
    unavailable.error = MagicMock(code="MissingSubscriptionRegistration")

    # Act and assert: no failure deletes what the first sync found
    assert listed == (
        {(c["id"],) for c in MOCK_CLUSTERS},
        {(p["id"],) for p in MOCK_AGENT_POOLS},
    )
    with pytest.raises(HttpResponseError):
        sync(TEST_UPDATE_TAG + 1, outage, outage)
    assert found() == listed
    assert sync(TEST_UPDATE_TAG + 2, unavailable, outage) == listed
    assert sync(TEST_UPDATE_TAG + 3, lambda: iter(clusters), outage) == listed


def test_load_aks_tags(neo4j_session):
    """
    Test that we can correctly sync Azure AKS tags.
    """
    # Arrange: Create the prerequisite AzureSubscription node
    neo4j_session.run(
        """
        MERGE (s:AzureSubscription{id: $sub_id})
        SET s.lastupdated = $update_tag
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
        update_tag=TEST_UPDATE_TAG,
    )
    # Load the cluster so it exists to be tagged
    aks.load_aks_clusters(
        neo4j_session,
        aks.transform_aks_clusters(MOCK_CLUSTERS),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
    )

    # Act: Load the tags
    aks.load_aks_tags(
        neo4j_session,
        TEST_SUBSCRIPTION_ID,
        MOCK_CLUSTERS,
        TEST_UPDATE_TAG,
    )

    # Assert: Check for the 2 unique tags
    expected_tags = {
        f"{TEST_SUBSCRIPTION_ID}|env:prod",
        f"{TEST_SUBSCRIPTION_ID}|service:aks",
    }
    tag_nodes = neo4j_session.run("MATCH (t:AzureTag) RETURN t.id")
    actual_tags = {n["t.id"] for n in tag_nodes}
    assert actual_tags == expected_tags

    # Assert: Check the relationships (every fixture cluster carries the same tags).
    expected_rels = {
        (cluster["id"], f"{TEST_SUBSCRIPTION_ID}|{key}:{value}")
        for cluster in MOCK_CLUSTERS
        for key, value in cluster["tags"].items()
    }
    actual_rels = check_rels(
        neo4j_session,
        "AzureKubernetesCluster",
        "id",
        "AzureTag",
        "id",
        "TAGGED",
    )
    assert actual_rels == expected_rels
