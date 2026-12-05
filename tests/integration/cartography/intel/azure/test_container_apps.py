from unittest.mock import MagicMock
from unittest.mock import patch

import responses

import cartography.intel.azure.container_apps as container_apps
import cartography.intel.azure.container_registry as container_registry
from cartography.analysis.azure.analysis import (
    AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP,
)
from cartography.util import run_typed_analysis_job
from tests.data.azure.container_apps import MOCK_CONTAINER_APPS
from tests.data.azure.container_apps import MOCK_MANAGED_ENVIRONMENTS
from tests.data.azure.container_apps import REST_CONTAINER_APPS_LIST
from tests.data.azure.container_apps import REST_MANAGED_ENVIRONMENTS_LIST
from tests.data.azure.container_apps import TEST_APP_ID
from tests.data.azure.container_apps import TEST_ENVIRONMENT_ID
from tests.data.azure.container_apps import TEST_IMAGE_DIGEST
from tests.data.azure.container_apps import TEST_SUBSCRIPTION_ID
from tests.data.azure.container_apps import TEST_WORKER_APP_ID
from tests.integration.cartography.intel.azure.common import ARM
from tests.integration.cartography.intel.azure.common import (
    create_test_azure_subscription,
)
from tests.integration.cartography.intel.azure.common import recorded_api_credentials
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
TEST_TENANT_ID = "00000000-0000-0000-0000-000000000000"
WORKER_IMAGE_DIGEST = (
    "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
)


@patch.object(container_apps, "ContainerAppsAPIClient")
@patch.object(
    container_apps, "get_managed_environments", return_value=MOCK_MANAGED_ENVIRONMENTS
)
@patch.object(container_apps, "get_container_apps", return_value=MOCK_CONTAINER_APPS)
def test_sync_container_apps(mock_get_apps, mock_get_envs, mock_client, neo4j_session):
    # Arrange
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    neo4j_session.run(
        "UNWIND $digests AS digest "
        "MERGE (img:AzureContainerRegistryImage:Image {id: digest}) "
        "SET img.digest = digest, img.lastupdated = $tag",
        digests=[TEST_IMAGE_DIGEST, WORKER_IMAGE_DIGEST],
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
    neo4j_session.run(
        "MERGE (t:AzureTenant {id: $tenant}) "
        "WITH t MATCH (s:AzureSubscription {id: $sub}) MERGE (t)-[:RESOURCE]->(s) "
        "MERGE (tag:AzureContainerRegistryImageTag {id: $uri}) "
        "SET tag.uri = $uri, tag.digest = $digest",
        tenant=TEST_TENANT_ID,
        sub=TEST_SUBSCRIPTION_ID,
        uri="testregistry.azurecr.io/worker:2.0",
        digest=WORKER_IMAGE_DIGEST,
    )
    container_registry.sync_tag_referenced_images(
        neo4j_session, TEST_TENANT_ID, TEST_UPDATE_TAG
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
        ["id", "init_container", "image_digest", "memory"],
    ) == {
        (API_CONTAINER_ID, False, TEST_IMAGE_DIGEST, "1Gi"),
        (MIGRATE_CONTAINER_ID, True, None, "0.5Gi"),
        (WORKER_CONTAINER_ID, False, None, "2Gi"),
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
    ) == {
        (API_CONTAINER_ID, TEST_IMAGE_DIGEST),
        (WORKER_CONTAINER_ID, WORKER_IMAGE_DIGEST),
    }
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


# The Container Apps API returns app IDs with a lowercase `containerapps` segment.
RECORDED_APPS_PREFIX = "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.App/containerapps"
RECORDED_AMD64_DIGEST = (
    "sha256:62223d644fa234c3a1cc785ee14242ec47a77364226f1c811d2f669f96dc2ac8"
)
RECORDED_INDEX_DIGEST = (
    "sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10"
)


@responses.activate
def test_sync_reads_the_recorded_container_apps_api(neo4j_session):
    # Arrange: serve recorded REST responses to the real SDK client.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    responses.get(
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}/providers/Microsoft.App/containerApps",
        json=REST_CONTAINER_APPS_LIST,
    )
    responses.get(
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}"
        "/providers/Microsoft.App/managedEnvironments",
        json=REST_MANAGED_ENVIRONMENTS_LIST,
    )
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    # The registry's tags, as its sync would leave them in the graph.
    neo4j_session.run(
        "MERGE (t:AzureTenant {id: $tenant}) "
        "WITH t MATCH (s:AzureSubscription {id: $sub}) MERGE (t)-[:RESOURCE]->(s) "
        "WITH 1 AS one UNWIND $tags AS tag "
        "MERGE (img:AzureContainerRegistryImage {id: tag.digest}) "
        "SET img.digest = tag.digest "
        "MERGE (t:AzureContainerRegistryImageTag {id: tag.uri}) "
        "SET t.uri = tag.uri, t.digest = tag.digest",
        tenant=TEST_TENANT_ID,
        sub=TEST_SUBSCRIPTION_ID,
        tags=[
            {
                "uri": "testregistry.azurecr.io/web:1.27-alpine",
                "digest": RECORDED_INDEX_DIGEST,
            },
            {
                "uri": "testregistry.azurecr.io/web-amd64:1",
                "digest": RECORDED_AMD64_DIGEST,
            },
        ],
    )

    # Act
    container_apps.sync(
        neo4j_session,
        recorded_api_credentials(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )
    container_registry.sync_tag_referenced_images(
        neo4j_session, TEST_TENANT_ID, TEST_UPDATE_TAG
    )
    run_typed_analysis_job(
        AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP,
        neo4j_session,
        COMMON_JOB_PARAMETERS,
    )

    # Assert: apps in a VNet-internal environment with internal ingress.
    assert check_nodes(
        neo4j_session,
        "AzureContainerApp",
        [
            "name",
            "environment_internal",
            "ingress_external",
            "ingress_transport",
            "exposed_internet",
        ],
    ) == {
        ("app-tag-multi", True, False, "Auto", False),
        ("app-digest-index", True, False, "Auto", False),
        ("app-external-registry", True, False, "Auto", False),
    }
    assert {
        record["count"]
        for record in neo4j_session.run(
            "MATCH (a:AzureContainerApp) RETURN size(a.identity_principal_ids) AS count"
        )
    } == {2}
    assert check_nodes(
        neo4j_session,
        "AzureContainerAppContainer",
        ["id", "init_container", "image_digest"],
    ) == {
        (f"{RECORDED_APPS_PREFIX}/app-tag-multi/web", False, None),
        (f"{RECORDED_APPS_PREFIX}/app-tag-multi/init", True, None),
        (
            f"{RECORDED_APPS_PREFIX}/app-digest-index/web",
            False,
            RECORDED_INDEX_DIGEST,
        ),
        (f"{RECORDED_APPS_PREFIX}/app-external-registry/quickstart", False, None),
    }
    # The pinned app links by digest; the tag references link through the tag,
    # and the image from another registry links to nothing.
    assert {
        (record["container"], record["digest"], record["method"])
        for record in neo4j_session.run(
            "MATCH (c:AzureContainerAppContainer)-[r:HAS_IMAGE]->"
            "(i:AzureContainerRegistryImage) "
            "RETURN c.id AS container, i.digest AS digest, r.match_method AS method"
        )
    } == {
        (f"{RECORDED_APPS_PREFIX}/app-digest-index/web", RECORDED_INDEX_DIGEST, None),
        (f"{RECORDED_APPS_PREFIX}/app-tag-multi/web", RECORDED_INDEX_DIGEST, "tag"),
        (f"{RECORDED_APPS_PREFIX}/app-tag-multi/init", RECORDED_AMD64_DIGEST, "tag"),
    }
