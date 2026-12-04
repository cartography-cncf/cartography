from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.azure.container_instances as container_instances
import cartography.intel.azure.container_registry as container_registry
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.util import run_typed_analysis_job
from tests.data.azure.container_instances import MOCK_CONTAINER_GROUP_WITH_CONTAINERS
from tests.data.azure.container_instances import TEST_CONTAINER_GROUP_ID
from tests.data.azure.container_registry import MOCK_REGISTRIES
from tests.data.azure.container_registry import MOCK_REPOSITORIES
from tests.data.azure.container_registry import TEST_AMD64_DIGEST
from tests.data.azure.container_registry import TEST_ARM64_DIGEST
from tests.data.azure.container_registry import TEST_BASE_DIGEST
from tests.data.azure.container_registry import TEST_LOGIN_SERVER
from tests.data.azure.container_registry import TEST_MANIFEST_LIST_DIGEST
from tests.data.azure.container_registry import TEST_REGISTRY_ID
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
}
APP_REPOSITORY = f"{TEST_LOGIN_SERVER}/myimage"
BASE_REPOSITORY = f"{TEST_LOGIN_SERVER}/tools/base"


def _sync_container_registry(neo4j_session):
    neo4j_session.run(
        "MERGE (s:AzureSubscription {id: $id}) SET s.lastupdated = $tag",
        id=TEST_SUBSCRIPTION_ID,
        tag=TEST_UPDATE_TAG,
    )
    with (
        patch.object(
            container_registry, "get_registries", return_value=MOCK_REGISTRIES
        ),
        patch.object(
            container_registry, "get_repositories", return_value=MOCK_REPOSITORIES
        ),
    ):
        container_registry.sync(
            neo4j_session,
            MagicMock(),
            TEST_SUBSCRIPTION_ID,
            TEST_UPDATE_TAG,
            COMMON_JOB_PARAMETERS,
        )


def test_sync_container_registry(neo4j_session):
    _sync_container_registry(neo4j_session)

    assert check_nodes(
        neo4j_session,
        "AzureContainerRegistry",
        ["id", "login_server", "admin_user_enabled", "export_policy_status"],
    ) == {(TEST_REGISTRY_ID, TEST_LOGIN_SERVER, True, "enabled")}
    assert check_rels(
        neo4j_session,
        "AzureSubscription",
        "id",
        "AzureContainerRegistry",
        "id",
        "RESOURCE",
    ) == {(TEST_SUBSCRIPTION_ID, TEST_REGISTRY_ID)}
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistry",
        "id",
        "AzureTag",
        "id",
        "TAGGED",
    ) == {(TEST_REGISTRY_ID, f"{TEST_SUBSCRIPTION_ID}|env:prod")}

    assert check_rels(
        neo4j_session,
        "AzureContainerRegistry",
        "id",
        "ContainerRegistry",
        "_ont_uri",
        "CONTAINS",
    ) == {
        (TEST_REGISTRY_ID, APP_REPOSITORY),
        (TEST_REGISTRY_ID, BASE_REPOSITORY),
    }

    assert check_nodes(
        neo4j_session,
        "AzureContainerRegistryImage",
        ["digest", "type", "architecture", "uri"],
    ) == {
        (
            TEST_MANIFEST_LIST_DIGEST,
            "manifest_list",
            None,
            f"{APP_REPOSITORY}@{TEST_MANIFEST_LIST_DIGEST}",
        ),
        (
            TEST_AMD64_DIGEST,
            "image",
            "amd64",
            f"{APP_REPOSITORY}@{TEST_AMD64_DIGEST}",
        ),
        (
            TEST_ARM64_DIGEST,
            "image",
            "arm64",
            f"{APP_REPOSITORY}@{TEST_ARM64_DIGEST}",
        ),
        (
            TEST_BASE_DIGEST,
            "image",
            "amd64",
            f"{BASE_REPOSITORY}@{TEST_BASE_DIGEST}",
        ),
    }
    assert check_nodes(neo4j_session, "ImageManifestList", ["id"]) == {
        (TEST_MANIFEST_LIST_DIGEST,),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryImage",
        "digest",
        "Image",
        "_ont_architecture",
        "CONTAINS_IMAGE",
    ) == {
        (TEST_MANIFEST_LIST_DIGEST, "amd64"),
        (TEST_MANIFEST_LIST_DIGEST, "arm64"),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryRepository",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "CONTAINS",
    ) == {
        (APP_REPOSITORY, TEST_MANIFEST_LIST_DIGEST),
        (APP_REPOSITORY, TEST_AMD64_DIGEST),
        (APP_REPOSITORY, TEST_ARM64_DIGEST),
        (BASE_REPOSITORY, TEST_BASE_DIGEST),
    }

    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryRepository",
        "id",
        "ImageTag",
        "id",
        "REPO_IMAGE",
    ) == {
        (APP_REPOSITORY, f"{APP_REPOSITORY}:latest"),
        (APP_REPOSITORY, f"{APP_REPOSITORY}:v1"),
        (BASE_REPOSITORY, f"{BASE_REPOSITORY}:1.0"),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryImageTag",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{APP_REPOSITORY}:latest", TEST_MANIFEST_LIST_DIGEST),
        (f"{APP_REPOSITORY}:v1", TEST_MANIFEST_LIST_DIGEST),
        (f"{BASE_REPOSITORY}:1.0", TEST_BASE_DIGEST),
    }


@patch.object(
    container_instances,
    "get_container_instances",
    return_value=MOCK_CONTAINER_GROUP_WITH_CONTAINERS,
)
def test_container_instance_resolves_to_acr_platform_image(mock_get, neo4j_session):
    _sync_container_registry(neo4j_session)
    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )
    run_typed_analysis_job(
        CONTAINER_RESOLVED_IMAGE, neo4j_session, {"UPDATE_TAG": TEST_UPDATE_TAG}
    )

    container_id = f"{TEST_CONTAINER_GROUP_ID}/my-container"
    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {(container_id, TEST_MANIFEST_LIST_DIGEST)}
    assert check_rels(
        neo4j_session,
        "Container",
        "id",
        "Image",
        "id",
        "RESOLVED_IMAGE",
    ) == {(container_id, TEST_AMD64_DIGEST)}
