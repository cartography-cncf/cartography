from copy import deepcopy

import pytest
from requests import HTTPError

import cartography.intel.oci_registry
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.intel.kubernetes.clusters import load_kubernetes_cluster
from cartography.intel.kubernetes.namespaces import load_namespaces
from cartography.intel.kubernetes.pods import load_containers
from cartography.intel.kubernetes.pods import load_pods
from cartography.intel.oci_registry.client import OCIRegistryAuthenticationError
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.util import run_typed_analysis_job
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_DATA
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_IDS
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_NAMES
from tests.data.kubernetes.namespaces import KUBERNETES_CLUSTER_1_NAMESPACES_DATA
from tests.data.kubernetes.pods import KUBERNETES_CONTAINER_DATA
from tests.data.kubernetes.pods import KUBERNETES_PODS_DATA
from tests.data.oci_registry.registry import ALPINE
from tests.data.oci_registry.registry import API_AMD64
from tests.data.oci_registry.registry import API_ARM64
from tests.data.oci_registry.registry import API_INDEX
from tests.data.oci_registry.registry import APP_AMD64_DIFF_ID
from tests.data.oci_registry.registry import APP_ARM64_DIFF_ID
from tests.data.oci_registry.registry import BASE_DIFF_ID
from tests.data.oci_registry.registry import BLOBS
from tests.data.oci_registry.registry import MANIFESTS
from tests.data.oci_registry.registry import REPOSITORIES
from tests.integration.cartography.intel.oci_registry.fake_registry import FakeRegistry
from tests.integration.cartography.intel.oci_registry.fake_registry import PASSWORD
from tests.integration.cartography.intel.oci_registry.fake_registry import (
    RegistryBehavior,
)
from tests.integration.cartography.intel.oci_registry.fake_registry import (
    RegistryContent,
)
from tests.integration.cartography.intel.oci_registry.fake_registry import USERNAME
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789


def _sync(
    neo4j_session,
    registry: FakeRegistry,
    update_tag: int = TEST_UPDATE_TAG,
    configured_repositories: list[str] | None = None,
    *,
    allow_partial: bool = False,
    password: str = PASSWORD,
) -> None:
    client = OCIRegistryClient(registry.url, USERNAME, password)
    cartography.intel.oci_registry.sync(
        neo4j_session,
        client,
        configured_repositories,
        update_tag,
        {"UPDATE_TAG": update_tag, "REGISTRY_ID": client.registry_id},
        allow_partial=allow_partial,
    )


@pytest.mark.parametrize("auth", ["bearer", "basic", "anonymous"])
def test_sync_records_images_tags_and_layers(neo4j_session, auth):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    content = RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)
    # One item per page, so the catalog and every tag list paginate through Link.
    behavior = RegistryBehavior(auth=auth, page_size=1)

    # Act
    with FakeRegistry(content, behavior) as registry:
        _sync(neo4j_session, registry)
    host = registry.registry_id

    # Assert
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == {
        (f"{host}/team/api",),
        (f"{host}/base/alpine",),
        (f"{host}/charts/api",),
    }
    # The Helm chart, the attestation, and the cosign signature are not images.
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImage",
        ["digest", "type", "uri", "architecture"],
    ) == {
        (API_INDEX, "manifest_list", f"{host}/team/api", None),
        (API_AMD64, "image", f"{host}/team/api", "amd64"),
        (API_ARM64, "image", f"{host}/team/api", "arm64"),
        (ALPINE, "image", f"{host}/base/alpine", "amd64"),
    }
    assert check_nodes(neo4j_session, "Image", ["digest"]) == {
        (API_AMD64,),
        (API_ARM64,),
        (ALPINE,),
    }
    assert check_nodes(neo4j_session, "ImageManifestList", ["digest"]) == {
        (API_INDEX,),
    }
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImage",
        ["digest", "source_uri", "source_revision"],
    ) == {
        (API_INDEX, None, None),
        (API_AMD64, "https://github.com/example/api", "4f2c1d0"),
        (API_ARM64, "https://github.com/example/api", "9b1e7a3"),
        (ALPINE, None, None),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryImageTag",
        "id",
        "OCIRegistryImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{host}/team/api:v1.0.0", API_INDEX),
        (f"{host}/team/api:latest", API_INDEX),
        (f"{host}/base/alpine:3.20", ALPINE),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryRepository",
        "id",
        "OCIRegistryImageTag",
        "id",
        "REPO_IMAGE",
    ) == {
        (f"{host}/team/api", f"{host}/team/api:v1.0.0"),
        (f"{host}/team/api", f"{host}/team/api:latest"),
        (f"{host}/base/alpine", f"{host}/base/alpine:3.20"),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryImage",
        "digest",
        "OCIRegistryImage",
        "digest",
        "CONTAINS_IMAGE",
    ) == {(API_INDEX, API_AMD64), (API_INDEX, API_ARM64)}
    assert check_rels(
        neo4j_session,
        "OCIRegistryImage",
        "digest",
        "OCIRegistryImageLayer",
        "diff_id",
        "HAS_LAYER",
    ) == {
        (API_AMD64, BASE_DIFF_ID),
        (API_AMD64, APP_AMD64_DIFF_ID),
        (API_ARM64, BASE_DIFF_ID),
        (API_ARM64, APP_ARM64_DIFF_ID),
        (ALPINE, BASE_DIFF_ID),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryImageLayer",
        "diff_id",
        "OCIRegistryImageLayer",
        "diff_id",
        "NEXT",
    ) == {(BASE_DIFF_ID, APP_AMD64_DIFF_ID), (BASE_DIFF_ID, APP_ARM64_DIFF_ID)}
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImageLayer",
        ["diff_id", "history"],
    ) == {
        (BASE_DIFF_ID, "ADD alpine-minirootfs.tar.gz /"),
        (APP_AMD64_DIFF_ID, "COPY app /app"),
        (APP_ARM64_DIFF_ID, "COPY app /app"),
    }


def test_kubernetes_container_on_manifest_list_resolves_to_its_platform_image(
    neo4j_session,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    with FakeRegistry(RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)) as registry:
        _sync(neo4j_session, registry)
    host = registry.registry_id
    # The kubelet reports the digest it pulled, which for a multi-platform tag is
    # the manifest list's digest; RESOLVED_IMAGE then picks the node's platform.
    containers = deepcopy(KUBERNETES_CONTAINER_DATA)[:1]
    containers[0]["image"] = f"{host}/team/api:v1.0.0"
    containers[0]["status_image_id"] = f"{host}/team/api@{API_INDEX}"
    containers[0]["status_image_sha"] = API_INDEX
    containers[0]["architecture_normalized"] = "arm64"
    pods = deepcopy(KUBERNETES_PODS_DATA)[:1]
    pods[0]["containers"] = containers
    load_kubernetes_cluster(neo4j_session, KUBERNETES_CLUSTER_DATA, TEST_UPDATE_TAG)
    load_namespaces(
        neo4j_session,
        KUBERNETES_CLUSTER_1_NAMESPACES_DATA,
        TEST_UPDATE_TAG,
        KUBERNETES_CLUSTER_NAMES[0],
        KUBERNETES_CLUSTER_IDS[0],
    )
    load_pods(
        neo4j_session,
        pods,
        update_tag=TEST_UPDATE_TAG,
        cluster_id=KUBERNETES_CLUSTER_IDS[0],
        cluster_name=KUBERNETES_CLUSTER_NAMES[0],
    )
    load_containers(
        neo4j_session,
        containers,
        update_tag=TEST_UPDATE_TAG,
        cluster_id=KUBERNETES_CLUSTER_IDS[0],
        cluster_name=KUBERNETES_CLUSTER_NAMES[0],
    )

    # Act
    run_typed_analysis_job(
        CONTAINER_RESOLVED_IMAGE,
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    # Assert
    assert check_rels(
        neo4j_session,
        "KubernetesContainer",
        "name",
        "OCIRegistryImage",
        "digest",
        "HAS_IMAGE",
    ) == {("my-pod-container", API_INDEX)}
    assert check_rels(
        neo4j_session,
        "Container",
        "name",
        "Image",
        "digest",
        "RESOLVED_IMAGE",
    ) == {("my-pod-container", API_ARM64)}


@pytest.mark.parametrize(
    ("status", "at_token_server"),
    [(401, False), (403, False), (404, False), (403, True)],
)
def test_partial_repository_inventory_preserves_existing_data(
    neo4j_session, status, at_token_server, caplog
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    content = RegistryContent(
        {
            "first/alpine": {"3.20": ALPINE},
            "team/api": REPOSITORIES["team/api"],
            "mirror/api": {"latest": API_INDEX},
        },
        MANIFESTS,
        BLOBS,
    )
    with FakeRegistry(content) as registry:
        _sync(neo4j_session, registry, configured_repositories=["team/api"])
        if at_token_server:
            registry.behavior.denied_token_scopes.add("repository:team/api:pull")
        else:
            registry.behavior.denied_repositories["team/api"] = status

        # Act
        _sync(
            neo4j_session,
            registry,
            TEST_UPDATE_TAG + 1,
            configured_repositories=[
                "first/alpine",
                "team/api",
                "Foo/Bar",
                "missing/repo",
                "mirror/api",
            ],
            allow_partial=True,
        )

    # Assert
    host = registry.registry_id
    assert check_rels(
        neo4j_session,
        "OCIRegistryImageTag",
        "id",
        "OCIRegistryImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{host}/team/api:v1.0.0", API_INDEX),
        (f"{host}/team/api:latest", API_INDEX),
        (f"{host}/first/alpine:3.20", ALPINE),
        (f"{host}/mirror/api:latest", API_INDEX),
    }
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == {
        (f"{host}/team/api",),
        (f"{host}/first/alpine",),
        (f"{host}/mirror/api",),
    }
    assert f"HTTP {status}" in caplog.text
    assert "Skipping invalid OCI repository name 'Foo/Bar'" in caplog.text
    assert "Skipping cleanup" in caplog.text


@pytest.mark.parametrize(
    ("allow_partial", "repository", "status"),
    [(False, "team/api", 403), (True, "team/api", 400), (False, "Foo/Bar", 404)],
)
def test_repository_errors_that_abort_the_sync(
    neo4j_session, allow_partial, repository, status
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    content = RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)
    behavior = RegistryBehavior(denied_repositories={"team/api": status})

    # Act and assert
    with FakeRegistry(content, behavior) as registry:
        with pytest.raises(HTTPError) as error:
            _sync(
                neo4j_session,
                registry,
                configured_repositories=["base/alpine", repository],
                allow_partial=allow_partial,
            )
    assert error.value.response.status_code == status
    assert check_nodes(neo4j_session, "OCIRegistryImage", ["digest"]) == set()


def test_partial_sync_propagates_token_server_rejection_of_credentials(
    neo4j_session, caplog
):
    # Arrange
    content = RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)

    # Act and assert
    with FakeRegistry(content) as registry:
        with pytest.raises(
            OCIRegistryAuthenticationError, match="rejected the configured credentials"
        ) as error:
            _sync(
                neo4j_session,
                registry,
                configured_repositories=["team/api", "base/alpine"],
                allow_partial=True,
                password="invalid-test-password",
            )
    assert error.value.response.status_code == 401
    assert "Skipping unreadable OCI repository" not in caplog.text


def test_partial_sync_with_no_readable_repositories_fails_and_preserves_inventory(
    neo4j_session,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    content = RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)
    with FakeRegistry(content) as registry:
        _sync(neo4j_session, registry, configured_repositories=["team/api"])
        registry.behavior.denied_token_scopes.add("repository:team/api:pull")

        # Act and assert
        with pytest.raises(RuntimeError, match="No repositories could be synced"):
            _sync(
                neo4j_session,
                registry,
                TEST_UPDATE_TAG + 1,
                configured_repositories=["team/api", "missing/repo"],
                allow_partial=True,
            )
    assert check_nodes(neo4j_session, "OCIRegistryImage", ["digest"]) == {
        (API_INDEX,),
        (API_AMD64,),
        (API_ARM64,),
    }


@pytest.mark.parametrize("limit", [None, 255])
def test_partial_sync_honors_the_registrys_repository_name_limit(
    neo4j_session, limit, caplog
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    long_name = "team/" + "a" * 251
    content = RegistryContent(
        {
            long_name: REPOSITORIES["team/api"],
            "base/alpine": REPOSITORIES["base/alpine"],
        },
        MANIFESTS,
        BLOBS,
    )
    behavior = RegistryBehavior(max_repository_name_length=limit)

    # Act
    with FakeRegistry(content, behavior) as registry:
        _sync(
            neo4j_session,
            registry,
            configured_repositories=[long_name, "base/alpine"],
            allow_partial=True,
        )

    # Assert
    expected = {(f"{registry.registry_id}/base/alpine",)}
    if limit is None:
        expected.add((f"{registry.registry_id}/{long_name}",))
    else:
        assert "HTTP 400" in caplog.text and "Skipping cleanup" in caplog.text
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == expected


@pytest.mark.parametrize("allow_partial", [False, True])
def test_each_registry_keeps_its_own_image(neo4j_session, allow_partial):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    alpine_only = {"base/alpine": {"3.20": ALPINE}}
    with (
        FakeRegistry(RegistryContent(alpine_only, MANIFESTS, BLOBS)) as registry,
        FakeRegistry(RegistryContent(alpine_only, MANIFESTS, BLOBS)) as mirror,
    ):
        _sync(neo4j_session, registry)
        _sync(neo4j_session, mirror)
        second_tag = TEST_UPDATE_TAG + 1
        mirror.content.repositories = {"team/api": REPOSITORIES["team/api"]}

        # Act
        _sync(neo4j_session, mirror, second_tag, allow_partial=allow_partial)
        _sync(neo4j_session, registry, second_tag, allow_partial=allow_partial)
    host, mirror_host = registry.registry_id, mirror.registry_id

    # Assert
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImage",
        ["id", "registry_id", "lastupdated"],
    ) == {
        (f"{host}@{ALPINE}", host, second_tag),
        (f"{mirror_host}@{API_INDEX}", mirror_host, second_tag),
        (f"{mirror_host}@{API_AMD64}", mirror_host, second_tag),
        (f"{mirror_host}@{API_ARM64}", mirror_host, second_tag),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryImage",
        "id",
        "OCIRegistryImageLayer",
        "id",
        "HAS_LAYER",
    ) == {
        (f"{host}@{ALPINE}", f"{host}@{BASE_DIFF_ID}"),
        (f"{mirror_host}@{API_AMD64}", f"{mirror_host}@{BASE_DIFF_ID}"),
        (f"{mirror_host}@{API_AMD64}", f"{mirror_host}@{APP_AMD64_DIFF_ID}"),
        (f"{mirror_host}@{API_ARM64}", f"{mirror_host}@{BASE_DIFF_ID}"),
        (f"{mirror_host}@{API_ARM64}", f"{mirror_host}@{APP_ARM64_DIFF_ID}"),
    }
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImageTag",
        ["id", "lastupdated"],
    ) == {
        (f"{host}/base/alpine:3.20", second_tag),
        (f"{mirror_host}/team/api:v1.0.0", second_tag),
        (f"{mirror_host}/team/api:latest", second_tag),
    }


def test_configured_repositories_replace_a_catalog_the_account_cannot_read(
    neo4j_session,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    content = RegistryContent(REPOSITORIES, MANIFESTS, BLOBS)
    behavior = RegistryBehavior(catalog_allowed=False)

    # Act
    with FakeRegistry(content, behavior) as registry:
        _sync(neo4j_session, registry, configured_repositories=["base/alpine"])
    host = registry.registry_id

    # Assert
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == {
        (f"{host}/base/alpine",),
    }
    assert check_nodes(neo4j_session, "OCIRegistryImage", ["digest"]) == {(ALPINE,)}
