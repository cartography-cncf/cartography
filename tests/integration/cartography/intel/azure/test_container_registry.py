from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.azure.container_instances as container_instances
import cartography.intel.azure.container_registry as container_registry
import cartography.intel.azure.functions as functions
from cartography.analysis.azure.analysis import AZURE_TAG_REFERENCED_IMAGES
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.util import run_typed_analysis_job
from tests.data.azure.container_instances import MOCK_CONTAINER_GROUP_WITH_CONTAINERS
from tests.data.azure.container_instances import TEST_CONTAINER_GROUP_ID
from tests.data.azure.container_registry import MOCK_REGISTRIES
from tests.data.azure.container_registry import MOCK_REPOSITORIES
from tests.data.azure.container_registry import MOCK_REPOSITORIES_LATEST_MOVED
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
}
REGISTRY_ID = "/subscriptions/00-00-00-00/resourceGroups/TestRG/providers/Microsoft.ContainerRegistry/registries/myregistry"
REGISTRY = "myregistry.azurecr.io"

AZURELINUX_LIST = (
    "sha256:d0364d7a968b9f88631fd0c84b007339d9598b5fcdb2e9bfda0a8c898f7ba742"
)
AZURELINUX_AMD64 = (
    "sha256:e90e757923d20c24e1ad482fba163840398be02048165a115bc8df3b0b9e82a4"
)
AZURELINUX_ARM64 = (
    "sha256:efbda78d15e30f3bf94daa87ef4c423fc8a9526a32dd208f482c1c5c74fa94df"
)
DISTROLESS_LIST = (
    "sha256:acf5853dc3651b91bdbf3aee1e5383e689452f6637bd9bf74c9537771cafa6c2"
)
DISTROLESS_AMD64 = (
    "sha256:a50e8b109e18d0be9437cfe5456ad37992a0468664bdee01c73cb84b45e1f8ee"
)
DISTROLESS_ARM64 = (
    "sha256:cb8c7d15556731b37a403f32b10f9aa6beae1556cccda4f8bc27e00e085b1e5a"
)
NANOSERVER_LIST = (
    "sha256:0b85b25c76e25efeb8e5f772d1d44bc24a54e0a8e4917385bc810a847952cdea"
)
NANOSERVER_WINDOWS = (
    "sha256:076562f66717cad7b814e9665a95d1d773fcb073de511aa1929601dab50e8b58"
)
HELM_CHART = "sha256:e0f406320061809411111048930c818ffd4887bd026a3f1dcf8ffa50ee452dab"
HELLOWORLD_INDEX = (
    "sha256:456a1150aa41340a14c7be1342deda2cde9e6e7df9fde6b8a69de0ae04f92fad"
)
HELLOWORLD_AMD64 = (
    "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3"
)
HELLOWORLD_ATTESTATION = (
    "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1"
)


def _sync_container_registry(
    neo4j_session,
    registries=MOCK_REGISTRIES,
    contents=(MOCK_REPOSITORIES, True),
    update_tag=TEST_UPDATE_TAG,
):
    neo4j_session.run(
        "MERGE (s:AzureSubscription {id: $id}) SET s.lastupdated = $tag",
        id=TEST_SUBSCRIPTION_ID,
        tag=update_tag,
    )
    with (
        patch.object(container_registry, "get_registries", return_value=registries),
        patch.object(
            container_registry, "get_repositories", return_value=contents
        ) as get_repositories,
    ):
        container_registry.sync(
            neo4j_session,
            MagicMock(),
            TEST_SUBSCRIPTION_ID,
            update_tag,
            {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": update_tag},
        )
    return get_repositories


def test_sync_container_registry(neo4j_session):
    get_repositories = _sync_container_registry(neo4j_session)

    # The recorded registry refuses Azure Resource Manager tokens.
    get_repositories.assert_called_once_with(
        get_repositories.call_args.args[0],
        REGISTRY,
        container_registry.REGISTRY_TOKEN_AUDIENCE,
    )
    assert check_nodes(
        neo4j_session,
        "AzureContainerRegistry",
        [
            "id",
            "login_server",
            "admin_user_enabled",
            "anonymous_pull_enabled",
            "arm_token_auth_status",
            "role_assignment_mode",
        ],
    ) == {
        (
            REGISTRY_ID,
            REGISTRY,
            False,
            False,
            "disabled",
            "LegacyRegistryPermissions",
        )
    }
    assert check_rels(
        neo4j_session,
        "AzureSubscription",
        "id",
        "AzureContainerRegistry",
        "id",
        "RESOURCE",
    ) == {(TEST_SUBSCRIPTION_ID, REGISTRY_ID)}
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistry",
        "id",
        "AzureTag",
        "id",
        "TAGGED",
    ) == {(REGISTRY_ID, f"{TEST_SUBSCRIPTION_ID}|env:prod")}
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistry",
        "id",
        "ContainerRegistry",
        "_ont_uri",
        "CONTAINS",
    ) == {
        (REGISTRY_ID, f"{REGISTRY}/{name}")
        for name in (
            "base/azurelinux",
            "team/api",
            "base/nanoserver",
            "charts/validation-chart",
            "aci-helloworld",
        )
    }

    assert check_nodes(
        neo4j_session,
        "AzureContainerRegistryImage",
        ["digest", "type", "architecture", "os", "variant", "attests_digest"],
    ) == {
        (AZURELINUX_LIST, "manifest_list", None, None, None, None),
        (AZURELINUX_AMD64, "image", "amd64", "linux", None, None),
        (AZURELINUX_ARM64, "image", "arm64", "linux", "v8", None),
        (DISTROLESS_LIST, "manifest_list", None, None, None, None),
        (DISTROLESS_AMD64, "image", "amd64", "linux", None, None),
        (DISTROLESS_ARM64, "image", "arm64", "linux", "v8", None),
        (NANOSERVER_LIST, "manifest_list", None, None, None, None),
        (NANOSERVER_WINDOWS, "image", "amd64", "windows", None, None),
        (HELM_CHART, "artifact", None, None, None, None),
        (HELLOWORLD_INDEX, "manifest_list", None, None, None, None),
        (HELLOWORLD_AMD64, "image", "amd64", "linux", None, None),
        (
            HELLOWORLD_ATTESTATION,
            "attestation",
            "unknown",
            "unknown",
            None,
            HELLOWORLD_AMD64,
        ),
    }
    assert check_nodes(neo4j_session, "ImageManifestList", ["id"]) == {
        (AZURELINUX_LIST,),
        (DISTROLESS_LIST,),
        (NANOSERVER_LIST,),
        (HELLOWORLD_INDEX,),
    }
    assert check_nodes(neo4j_session, "ImageAttestation", ["id"]) == {
        (HELLOWORLD_ATTESTATION,),
    }
    assert (HELM_CHART,) not in check_nodes(neo4j_session, "Image", ["id"])
    assert check_rels(
        neo4j_session,
        "ImageAttestation",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "ATTESTS",
    ) == {(HELLOWORLD_ATTESTATION, HELLOWORLD_AMD64)}
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryImage",
        "digest",
        "AzureContainerRegistryImage",
        "digest",
        "CONTAINS_IMAGE",
    ) == {
        (AZURELINUX_LIST, AZURELINUX_AMD64),
        (AZURELINUX_LIST, AZURELINUX_ARM64),
        (DISTROLESS_LIST, DISTROLESS_AMD64),
        (DISTROLESS_LIST, DISTROLESS_ARM64),
        (NANOSERVER_LIST, NANOSERVER_WINDOWS),
        (HELLOWORLD_INDEX, HELLOWORLD_AMD64),
    }

    # team/api still holds the Azure Linux list and its platform images, untagged,
    # after its v1 tag moved to the distroless list, so those image nodes belong
    # to both repositories.
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryRepository",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "CONTAINS",
    ) == {
        (f"{REGISTRY}/base/azurelinux", AZURELINUX_LIST),
        (f"{REGISTRY}/base/azurelinux", AZURELINUX_AMD64),
        (f"{REGISTRY}/base/azurelinux", AZURELINUX_ARM64),
        (f"{REGISTRY}/team/api", AZURELINUX_LIST),
        (f"{REGISTRY}/team/api", AZURELINUX_AMD64),
        (f"{REGISTRY}/team/api", AZURELINUX_ARM64),
        (f"{REGISTRY}/team/api", DISTROLESS_LIST),
        (f"{REGISTRY}/team/api", DISTROLESS_AMD64),
        (f"{REGISTRY}/team/api", DISTROLESS_ARM64),
        (f"{REGISTRY}/base/nanoserver", NANOSERVER_LIST),
        (f"{REGISTRY}/base/nanoserver", NANOSERVER_WINDOWS),
        (f"{REGISTRY}/charts/validation-chart", HELM_CHART),
        (f"{REGISTRY}/aci-helloworld", HELLOWORLD_INDEX),
        (f"{REGISTRY}/aci-helloworld", HELLOWORLD_AMD64),
        (f"{REGISTRY}/aci-helloworld", HELLOWORLD_ATTESTATION),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryImageTag",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{REGISTRY}/base/azurelinux:3.0", AZURELINUX_LIST),
        (f"{REGISTRY}/team/api:v1", DISTROLESS_LIST),
        (f"{REGISTRY}/base/nanoserver:ltsc2022", NANOSERVER_LIST),
        (f"{REGISTRY}/charts/validation-chart:0.1.0", HELM_CHART),
        (f"{REGISTRY}/aci-helloworld:latest", HELLOWORLD_INDEX),
    }
    assert check_rels(
        neo4j_session,
        "AzureContainerRegistryRepository",
        "id",
        "ImageTag",
        "id",
        "REPO_IMAGE",
    ) == {
        (f"{REGISTRY}/base/azurelinux", f"{REGISTRY}/base/azurelinux:3.0"),
        (f"{REGISTRY}/team/api", f"{REGISTRY}/team/api:v1"),
        (f"{REGISTRY}/base/nanoserver", f"{REGISTRY}/base/nanoserver:ltsc2022"),
        (
            f"{REGISTRY}/charts/validation-chart",
            f"{REGISTRY}/charts/validation-chart:0.1.0",
        ),
        (f"{REGISTRY}/aci-helloworld", f"{REGISTRY}/aci-helloworld:latest"),
    }


@pytest.mark.parametrize(
    "image",
    [
        f"{REGISTRY}/aci-helloworld@{HELLOWORLD_INDEX}",
        f"{REGISTRY}/aci-helloworld:latest",
        f"{REGISTRY}/aci-helloworld",
        f"  {REGISTRY}/aci-helloworld:latest ",
    ],
)
@patch.object(container_instances, "get_container_instances")
def test_container_instance_resolves_to_acr_platform_image(
    mock_get, neo4j_session, image
):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    group = MOCK_CONTAINER_GROUP_WITH_CONTAINERS[0]
    mock_get.return_value = (
        [
            {
                **group,
                "containers": [{**group["containers"][0], "image": image}],
            },
        ],
        True,
    )
    _sync_container_registry(neo4j_session)
    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )
    run_typed_analysis_job(
        AZURE_TAG_REFERENCED_IMAGES, neo4j_session, COMMON_JOB_PARAMETERS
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
    ) == {(container_id, HELLOWORLD_INDEX)}
    # The index also lists a build attestation; only the amd64 image resolves.
    assert check_rels(
        neo4j_session,
        "Container",
        "id",
        "Image",
        "id",
        "RESOLVED_IMAGE",
    ) == {(container_id, HELLOWORLD_AMD64)}


def _sync_aci_tag_links(neo4j_session, contents, update_tag):
    _sync_container_registry(neo4j_session, contents=contents, update_tag=update_tag)
    container_instances.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        update_tag,
        {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": update_tag},
    )
    run_typed_analysis_job(
        AZURE_TAG_REFERENCED_IMAGES,
        neo4j_session,
        {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": update_tag},
    )
    return {
        (record["container"], record["image"], record["match_method"])
        for record in neo4j_session.run(
            "MATCH (c:AzureContainerInstance)-[r:HAS_IMAGE]->"
            "(i:AzureContainerRegistryImage) "
            "RETURN c.id AS container, i.digest AS image, "
            "r.match_method AS match_method"
        )
    }


def _container_group_running(image):
    group = MOCK_CONTAINER_GROUP_WITH_CONTAINERS[0]
    return (
        [{**group, "containers": [{**group["containers"][0], "image": image}]}],
        True,
    )


@patch.object(container_instances, "get_container_instances")
def test_tag_links_survive_a_registry_that_could_not_be_read(mock_get, neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    mock_get.return_value = _container_group_running(f"{REGISTRY}/aci-helloworld")
    container_id = f"{TEST_CONTAINER_GROUP_ID}/my-container"

    assert _sync_aci_tag_links(neo4j_session, (MOCK_REPOSITORIES, True), 1) == {
        (container_id, HELLOWORLD_INDEX, "tag")
    }
    # The registry's data plane was unreachable, so its tags are kept from the
    # last sync and the container still links to the image its tag names.
    assert _sync_aci_tag_links(neo4j_session, None, 2) == {
        (container_id, HELLOWORLD_INDEX, "tag")
    }


@patch.object(container_instances, "get_container_instances")
def test_tag_link_follows_a_moved_tag(mock_get, neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    mock_get.return_value = _container_group_running(f"{REGISTRY}/aci-helloworld")
    container_id = f"{TEST_CONTAINER_GROUP_ID}/my-container"
    assert _sync_aci_tag_links(neo4j_session, (MOCK_REPOSITORIES, True), 1) == {
        (container_id, HELLOWORLD_INDEX, "tag")
    }

    # Only the registry syncs, as when it is the one requested sync, so the
    # container's own cleanup does not run.
    _sync_container_registry(
        neo4j_session, contents=(MOCK_REPOSITORIES_LATEST_MOVED, True), update_tag=2
    )
    run_typed_analysis_job(
        AZURE_TAG_REFERENCED_IMAGES,
        neo4j_session,
        {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": 2},
    )

    assert check_rels(
        neo4j_session,
        "AzureContainerInstance",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {(container_id, HELLOWORLD_AMD64)}


def test_container_function_app_links_to_its_tagged_image(neo4j_session):
    _sync_container_registry(neo4j_session)
    function_app_id = (
        f"/subscriptions/{TEST_SUBSCRIPTION_ID}/resourceGroups/TestRG"
        "/providers/Microsoft.Web/sites/tagged-func"
    )
    functions.load_function_apps(
        neo4j_session,
        [
            {
                "id": function_app_id,
                "name": "tagged-func",
                "kind": "functionapp,linux,container",
                "image_tag_uri": f"{REGISTRY}/aci-helloworld:latest",
            }
        ],
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
    )

    run_typed_analysis_job(
        AZURE_TAG_REFERENCED_IMAGES, neo4j_session, COMMON_JOB_PARAMETERS
    )

    assert check_rels(
        neo4j_session,
        "AzureFunctionApp",
        "id",
        "AzureContainerRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {(function_app_id, HELLOWORLD_INDEX)}


def test_failed_reads_keep_registry_contents_from_earlier_syncs(neo4j_session):
    _sync_container_registry(neo4j_session)
    without_helm_chart = [
        repository
        for repository in MOCK_REPOSITORIES
        if repository["name"] != "charts/validation-chart"
    ]

    def helm_chart_tags():
        return check_nodes(
            neo4j_session, "AzureContainerRegistryImageTag", ["digest"]
        ) & {(HELM_CHART,)}

    # Listing the registries failed: nothing is loaded or cleaned up.
    _sync_container_registry(neo4j_session, registries=None, update_tag=2)
    assert check_nodes(neo4j_session, "AzureContainerRegistry", ["id"]) == {
        (REGISTRY_ID,)
    }

    # A repository was refused: the chart might still be there, so keep it.
    _sync_container_registry(
        neo4j_session, contents=(without_helm_chart, False), update_tag=3
    )
    assert helm_chart_tags() == {(HELM_CHART,)}

    # The registry's data plane was unreachable: keep its contents too.
    _sync_container_registry(neo4j_session, contents=None, update_tag=4)
    assert helm_chart_tags() == {(HELM_CHART,)}

    # A manifest list that couldn't be read keeps its type and platform images
    # instead of being retyped from what's left.
    unread_list = [
        {
            **repository,
            "manifests": [
                (
                    {
                        "digest": manifest["digest"],
                        "tags": manifest.get("tags"),
                        "read_failed": True,
                    }
                    if manifest["digest"] == AZURELINUX_LIST
                    else manifest
                )
                for manifest in repository["manifests"]
            ],
        }
        for repository in MOCK_REPOSITORIES
    ]
    _sync_container_registry(neo4j_session, contents=(unread_list, False), update_tag=5)
    assert (AZURELINUX_LIST,) in check_nodes(neo4j_session, "ImageManifestList", ["id"])
    assert {
        (AZURELINUX_LIST, AZURELINUX_AMD64),
        (AZURELINUX_LIST, AZURELINUX_ARM64),
    } <= check_rels(
        neo4j_session,
        "AzureContainerRegistryImage",
        "digest",
        "AzureContainerRegistryImage",
        "digest",
        "CONTAINS_IMAGE",
    )

    # A complete read without the chart removes it.
    _sync_container_registry(
        neo4j_session, contents=(without_helm_chart, True), update_tag=6
    )
    assert helm_chart_tags() == set()
    assert (HELM_CHART,) not in check_nodes(
        neo4j_session, "AzureContainerRegistryImage", ["digest"]
    )
