from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import responses
from azure.core.exceptions import HttpResponseError

import cartography.intel.azure.container_instances as container_instances
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.intel.harbor import sync as sync_harbor
from cartography.intel.harbor.client import HarborClient
from cartography.util import run_typed_analysis_job
from tests.data.azure.container_instances import MOCK_CONTAINER_GROUP_WITH_CONTAINERS
from tests.data.azure.container_instances import REST_CONTAINER_GROUP_GET
from tests.data.azure.container_instances import REST_CONTAINER_GROUP_ID
from tests.data.azure.container_instances import REST_CONTAINER_GROUPS_LIST
from tests.data.azure.container_instances import TEST_CONTAINER_GROUP_ID
from tests.data.azure.container_instances import TEST_GROUP_CONTAINER_DIGEST
from tests.data.harbor.registry import AMD64
from tests.data.harbor.registry import INDEX
from tests.integration.cartography.intel.azure.common import ARM
from tests.integration.cartography.intel.azure.common import (
    create_test_azure_subscription,
)
from tests.integration.cartography.intel.azure.common import recorded_api_credentials
from tests.integration.cartography.intel.harbor.fake_harbor import FakeHarbor
from tests.integration.cartography.intel.harbor.fake_harbor import PASSWORD
from tests.integration.cartography.intel.harbor.fake_harbor import USERNAME
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
TEST_CONTAINER_ID = f"{TEST_CONTAINER_GROUP_ID}/my-container"


@patch("cartography.intel.azure.container_instances.get_container_instances")
def test_has_image_rel(mock_get, neo4j_session):
    mock_get.return_value = (MOCK_CONTAINER_GROUP_WITH_CONTAINERS, True)

    neo4j_session.run(
        "MERGE (s:AzureSubscription {id: $id}) SET s.lastupdated = $tag",
        id=TEST_SUBSCRIPTION_ID,
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MERGE (g:AzureGroupContainer {id: $id}) SET g.lastupdated = $tag",
        id=TEST_CONTAINER_GROUP_ID,
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MERGE (img:AWSECRImage {id: $digest, digest: $digest}) SET img.lastupdated = $tag",
        digest=TEST_GROUP_CONTAINER_DIGEST,
        tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MERGE (img:GCPArtifactRegistryImage:Image {id: $digest, digest: $digest}) SET img.type = 'image', img.lastupdated = $tag",
        digest=TEST_GROUP_CONTAINER_DIGEST,
        tag=TEST_UPDATE_TAG,
    )
    # The same image in an OCI registry, and an unrelated one that no container runs.
    neo4j_session.run(
        "UNWIND $digests AS digest "
        "MERGE (img:OCIRegistryImage {id: 'registry.example.com@' + digest}) "
        "SET img.digest = digest, img.lastupdated = $tag",
        digests=[TEST_GROUP_CONTAINER_DIGEST, "sha256:" + "1" * 64],
        tag=TEST_UPDATE_TAG,
    )
    # The same image in a Harbor registry, and an unrelated one that no container runs.
    neo4j_session.run(
        "UNWIND $digests AS digest "
        "MERGE (img:HarborImage {id: 'harbor.example.com@' + digest}) "
        "SET img.digest = digest, img.lastupdated = $tag",
        digests=[TEST_GROUP_CONTAINER_DIGEST, "sha256:" + "1" * 64],
        tag=TEST_UPDATE_TAG,
    )

    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
    }

    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "AWSECRImage",
        "digest",
        "HAS_IMAGE",
    ) == {(TEST_CONTAINER_ID, TEST_GROUP_CONTAINER_DIGEST)}

    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "GCPArtifactRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {(TEST_CONTAINER_ID, TEST_GROUP_CONTAINER_DIGEST)}

    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "OCIRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {(TEST_CONTAINER_ID, TEST_GROUP_CONTAINER_DIGEST)}
    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "HarborImage",
        "digest",
        "HAS_IMAGE",
    ) == {(TEST_CONTAINER_ID, TEST_GROUP_CONTAINER_DIGEST)}


@pytest.mark.parametrize("pull_digest", [AMD64, INDEX])
@patch.object(container_instances, "get_container_instances")
def test_container_instance_resolves_harbor_platform_image(
    mock_get,
    neo4j_session,
    pull_digest,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    with FakeHarbor() as harbor:
        client = HarborClient(harbor.url, USERNAME, PASSWORD)
        sync_harbor(
            neo4j_session,
            client,
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG, "REGISTRY_ID": harbor.registry_id},
        )
    group = MOCK_CONTAINER_GROUP_WITH_CONTAINERS[0]
    container = {
        **group["containers"][0],
        "image": f"{harbor.registry_id}/library/nginx@{pull_digest}",
    }
    mock_get.return_value = ([{**group, "containers": [container]}], True)

    # Act
    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID},
    )
    run_typed_analysis_job(
        CONTAINER_RESOLVED_IMAGE,
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    # Assert: HAS_IMAGE follows the declared digest and RESOLVED_IMAGE selects amd64.
    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "HarborImage",
        "digest",
        "HAS_IMAGE",
    ) == {(TEST_CONTAINER_ID, pull_digest)}
    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "HarborImage",
        "digest",
        "RESOLVED_IMAGE",
    ) == {(TEST_CONTAINER_ID, AMD64)}


@patch("cartography.intel.azure.container_instances.get_container_instances")
def test_container_ontology_mapping(mock_get, neo4j_session):
    mock_get.return_value = (MOCK_CONTAINER_GROUP_WITH_CONTAINERS, True)

    neo4j_session.run(
        "MERGE (s:AzureSubscription {id: $id}) SET s.lastupdated = $tag",
        id=TEST_SUBSCRIPTION_ID,
        tag=TEST_UPDATE_TAG,
    )

    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
    }

    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    assert check_nodes(neo4j_session, "Container", ["id"]) == {(TEST_CONTAINER_ID,)}
    assert check_nodes(
        neo4j_session, "AzureContainerInstance", ["id", "os_normalized"]
    ) == {(TEST_CONTAINER_ID, "linux")}

    result = neo4j_session.run(
        """
        MATCH (c:AzureContainerInstance {id: $id})
        RETURN c._ont_name AS name,
               c._ont_image AS image,
               c._ont_image_digest AS image_digest,
               c._ont_state AS state,
               c._ont_source AS source
        """,
        id=TEST_CONTAINER_ID,
    )
    ont_data = [dict(r) for r in result][0]
    assert ont_data == {
        "name": "my-container",
        "image": f"myregistry.azurecr.io/myimage@{TEST_GROUP_CONTAINER_DIGEST}",
        "image_digest": TEST_GROUP_CONTAINER_DIGEST,
        "state": "running",
        "source": "azure",
    }


@responses.activate
def test_sync_reads_each_container_groups_runtime_state(neo4j_session):
    # Arrange: the subscription-wide list has no instance view; reading the
    # group does, so a running container must come from the second call.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    responses.get(
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}"
        "/providers/Microsoft.ContainerInstance/containerGroups",
        json=REST_CONTAINER_GROUPS_LIST,
    )
    responses.get(f"{ARM}{REST_CONTAINER_GROUP_ID}", json=REST_CONTAINER_GROUP_GET)
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)

    # Act
    container_instances.sync(
        neo4j_session,
        recorded_api_credentials(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID},
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "AzureContainerInstance",
        ["id", "image_tag_uri", "state", "_ont_state"],
    ) == {
        (
            f"{REST_CONTAINER_GROUP_ID}/aci-tag",
            "testregistry.azurecr.io/hello:latest",
            "Running",
            "running",
        )
    }


@responses.activate
def test_sync_keeps_containers_when_the_listing_fails(neo4j_session):
    # Arrange: a container from an earlier sync, then a listing the API refuses.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    responses.get(
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}"
        "/providers/Microsoft.ContainerInstance/containerGroups",
        json=REST_CONTAINER_GROUPS_LIST,
    )
    responses.get(f"{ARM}{REST_CONTAINER_GROUP_ID}", json=REST_CONTAINER_GROUP_GET)
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    container_instances.sync(
        neo4j_session,
        recorded_api_credentials(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID},
    )
    responses.replace(
        responses.GET,
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}"
        "/providers/Microsoft.ContainerInstance/containerGroups",
        status=403,
        json={"error": {"code": "AuthorizationFailed", "message": "denied"}},
    )

    # Act: the failure surfaces instead of cleaning up an empty subscription.
    with pytest.raises(HttpResponseError):
        container_instances.sync(
            neo4j_session,
            recorded_api_credentials(),
            TEST_SUBSCRIPTION_ID,
            TEST_UPDATE_TAG + 1,
            {
                "UPDATE_TAG": TEST_UPDATE_TAG + 1,
                "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
            },
        )

    # Assert
    assert check_nodes(neo4j_session, "AzureContainerInstance", ["id"]) == {
        (f"{REST_CONTAINER_GROUP_ID}/aci-tag",)
    }


@responses.activate
def test_sync_keeps_a_container_whose_group_could_not_be_read(neo4j_session):
    # Arrange: a running container from an earlier sync, then a group read the
    # API refuses.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    list_url = (
        f"{ARM}/subscriptions/{TEST_SUBSCRIPTION_ID}"
        "/providers/Microsoft.ContainerInstance/containerGroups"
    )
    responses.get(list_url, json=REST_CONTAINER_GROUPS_LIST)
    responses.get(f"{ARM}{REST_CONTAINER_GROUP_ID}", json=REST_CONTAINER_GROUP_GET)
    create_test_azure_subscription(neo4j_session, TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    container_instances.sync(
        neo4j_session,
        recorded_api_credentials(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID},
    )
    responses.replace(
        responses.GET,
        f"{ARM}{REST_CONTAINER_GROUP_ID}",
        status=403,
        json={"error": {"code": "AuthorizationFailed", "message": "denied"}},
    )

    # Act
    container_instances.sync(
        neo4j_session,
        recorded_api_credentials(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG + 1,
        {
            "UPDATE_TAG": TEST_UPDATE_TAG + 1,
            "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
        },
    )

    # Assert: the container and its last known state survive.
    assert check_nodes(
        neo4j_session, "AzureContainerInstance", ["id", "state", "_ont_state"]
    ) == {(f"{REST_CONTAINER_GROUP_ID}/aci-tag", "Running", "running")}
