from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.azure.container_apps as container_apps
from tests.data.azure.container_apps import MOCK_CONTAINER_APPS
from tests.data.azure.container_apps import MOCK_MANAGED_ENVIRONMENTS
from tests.data.azure.container_apps import TEST_APP_ID
from tests.data.azure.container_apps import TEST_ENVIRONMENT_ID
from tests.data.azure.container_apps import TEST_IMAGE_DIGEST
from tests.data.azure.container_apps import TEST_SUBSCRIPTION_ID
from tests.data.azure.container_apps import TEST_WORKER_APP_ID
from tests.integration.cartography.intel.azure.common import (
    create_test_azure_subscription,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
}
API_CONTAINER_ID = f"{TEST_APP_ID}/api"
MIGRATE_CONTAINER_ID = f"{TEST_APP_ID}/migrate"
WORKER_CONTAINER_ID = f"{TEST_WORKER_APP_ID}/worker"


@patch.object(container_apps, "ContainerAppsAPIClient")
@patch.object(
    container_apps, "get_managed_environments", return_value=MOCK_MANAGED_ENVIRONMENTS
)
@patch.object(container_apps, "get_container_apps", return_value=MOCK_CONTAINER_APPS)
def test_sync_container_apps(mock_get_apps, mock_get_envs, mock_client, neo4j_session):
    # Arrange
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    neo4j_session.run(
        "MERGE (img:AzureContainerRegistryImage:Image {id: $digest}) "
        "SET img.digest = $digest, img.lastupdated = $tag",
        digest=TEST_IMAGE_DIGEST,
        tag=TEST_UPDATE_TAG,
    )

    # Act
    container_apps.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "AzureContainerApp",
        [
            "id",
            "environment_id",
            "environment_internal",
            "ingress_external",
            "ingress_fqdn",
        ],
    ) == {
        (
            TEST_APP_ID,
            TEST_ENVIRONMENT_ID.upper(),
            False,
            True,
            "test-api.example-123.eastus.azurecontainerapps.io",
        ),
        (TEST_WORKER_APP_ID, TEST_ENVIRONMENT_ID, False, None, None),
    }
    assert neo4j_session.run(
        "MATCH (app:AzureContainerApp {id: $id}) RETURN app.custom_domains AS domains",
        id=TEST_APP_ID,
    ).single()["domains"] == ["api.example.com"]
    assert check_nodes(
        neo4j_session,
        "AzureContainerAppContainer",
        ["id", "init_container", "image_digest", "memory", "os_normalized"],
    ) == {
        (API_CONTAINER_ID, False, TEST_IMAGE_DIGEST, "1Gi", "linux"),
        (MIGRATE_CONTAINER_ID, True, None, "0.5Gi", "linux"),
        (WORKER_CONTAINER_ID, False, None, "2Gi", "linux"),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerAppContainer",
        "id",
        "AzureContainerApp",
        "id",
        "WORKLOAD_PARENT",
        rel_direction_right=True,
    ) == {
        (API_CONTAINER_ID, TEST_APP_ID),
        (MIGRATE_CONTAINER_ID, TEST_APP_ID),
        (WORKER_CONTAINER_ID, TEST_WORKER_APP_ID),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerAppContainer",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "HAS_IMAGE",
        rel_direction_right=True,
    ) == {(API_CONTAINER_ID, TEST_IMAGE_DIGEST)}
    assert check_rels(
        neo4j_session,
        "AzureContainerApp",
        "id",
        "AzureTag",
        "id",
        "TAGGED",
        rel_direction_right=True,
    ) == {(TEST_APP_ID, f"{TEST_SUBSCRIPTION_ID}|env:uat")}


@patch.object(container_apps, "ContainerAppsAPIClient")
@patch.object(
    container_apps, "get_managed_environments", return_value=MOCK_MANAGED_ENVIRONMENTS
)
@patch.object(container_apps, "get_container_apps", return_value=MOCK_CONTAINER_APPS)
def test_container_apps_ontology_labels(
    mock_get_apps, mock_get_envs, mock_client, neo4j_session
):
    # Arrange
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)

    # Act
    container_apps.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "ComputeService",
        ["id", "_ont_name", "_ont_region", "_ont_status"],
    ) == {
        (TEST_APP_ID, "test-api", "eastus", "active"),
        (TEST_WORKER_APP_ID, "test-worker", "eastus", "active"),
    }
    assert check_nodes(
        neo4j_session,
        "AzureContainerAppContainer",
        ["id", "_ont_image", "_ont_state"],
    ) == {
        (
            API_CONTAINER_ID,
            f"testregistry.azurecr.io/api@{TEST_IMAGE_DIGEST}",
            "running",
        ),
        (MIGRATE_CONTAINER_ID, "testregistry.azurecr.io/migrate:1.4", "running"),
        (WORKER_CONTAINER_ID, "testregistry.azurecr.io/worker:2.0", "running"),
    }


@patch.object(container_apps, "ContainerAppsAPIClient")
@patch.object(
    container_apps, "get_managed_environments", return_value=MOCK_MANAGED_ENVIRONMENTS
)
@patch.object(container_apps, "get_container_apps", return_value=MOCK_CONTAINER_APPS)
def test_sync_keeps_apps_when_provider_unavailable(
    mock_get_apps, mock_get_envs, mock_client, neo4j_session
):
    # Arrange
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    container_apps.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )
    mock_get_apps.return_value = None
    next_update_tag = TEST_UPDATE_TAG + 1

    # Act
    container_apps.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        next_update_tag,
        {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": next_update_tag},
    )

    # Assert
    assert check_nodes(neo4j_session, "AzureContainerApp", ["id"]) == {
        (TEST_APP_ID,),
        (TEST_WORKER_APP_ID,),
    }
    assert check_nodes(neo4j_session, "AzureContainerAppContainer", ["id"]) == {
        (API_CONTAINER_ID,),
        (MIGRATE_CONTAINER_ID,),
        (WORKER_CONTAINER_ID,),
    }
