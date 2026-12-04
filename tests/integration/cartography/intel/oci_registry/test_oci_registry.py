from collections.abc import Iterator
from copy import deepcopy
from typing import Any

import pytest

import cartography.intel.oci_registry
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.intel.kubernetes.clusters import load_kubernetes_cluster
from cartography.intel.kubernetes.namespaces import load_namespaces
from cartography.intel.kubernetes.pods import load_containers
from cartography.intel.kubernetes.pods import load_pods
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
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
REGISTRY = "registry.example.com:5000"
OTHER_REGISTRY = "mirror.example.com"


class FakeRegistry:
    """Serves the distribution API calls the client makes, from fixture data."""

    def __init__(self, repositories: dict[str, dict[str, str]]) -> None:
        self.repositories = repositories

    def list_repositories(self) -> Iterator[list[str]]:
        yield sorted(self.repositories)

    def list_tags(self, repository: str) -> Iterator[list[str]]:
        yield sorted(self.repositories[repository])

    def get_manifest_digest(self, repository: str, reference: str) -> str | None:
        return self.repositories[repository].get(reference)

    def get_manifest(self, repository: str, reference: str) -> dict[str, Any] | None:
        manifest = MANIFESTS.get(reference)
        return {**deepcopy(manifest), "_digest": reference} if manifest else None

    def get_blob(self, repository: str, digest: str) -> dict[str, Any]:
        return deepcopy(BLOBS[digest])


def _client(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
    repositories: dict[str, dict[str, str]],
) -> OCIRegistryClient:
    client = OCIRegistryClient(url)
    fake = FakeRegistry(repositories)
    for method in (
        "list_repositories",
        "list_tags",
        "get_manifest_digest",
        "get_manifest",
        "get_blob",
    ):
        monkeypatch.setattr(client, method, getattr(fake, method))
    return client


def _sync(
    neo4j_session,
    client: OCIRegistryClient,
    update_tag: int = TEST_UPDATE_TAG,
    configured_repositories: list[str] | None = None,
) -> None:
    cartography.intel.oci_registry.sync(
        neo4j_session,
        client,
        configured_repositories,
        update_tag,
        {"UPDATE_TAG": update_tag, "REGISTRY_ID": client.registry_id},
    )


def test_sync_records_images_tags_and_layers(neo4j_session, monkeypatch):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    client = _client(monkeypatch, f"https://{REGISTRY}", REPOSITORIES)

    # Act
    _sync(neo4j_session, client)

    # Assert
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == {
        (f"{REGISTRY}/team/api",),
        (f"{REGISTRY}/base/alpine",),
        (f"{REGISTRY}/charts/api",),
    }
    # The Helm chart, the attestation, and the cosign signature are not images.
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImage",
        ["digest", "type", "uri", "architecture"],
    ) == {
        (API_INDEX, "manifest_list", f"{REGISTRY}/team/api", None),
        (API_AMD64, "image", f"{REGISTRY}/team/api", "amd64"),
        (API_ARM64, "image", f"{REGISTRY}/team/api", "arm64"),
        (ALPINE, "image", f"{REGISTRY}/base/alpine", "amd64"),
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
    ) >= {(API_AMD64, "https://github.com/example/api", "4f2c1d0")}
    assert check_rels(
        neo4j_session,
        "OCIRegistryImageTag",
        "id",
        "OCIRegistryImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{REGISTRY}/team/api:v1.0.0", API_INDEX),
        (f"{REGISTRY}/team/api:latest", API_INDEX),
        (f"{REGISTRY}/base/alpine:3.20", ALPINE),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryRepository",
        "id",
        "OCIRegistryImageTag",
        "id",
        "REPO_IMAGE",
    ) == {
        (f"{REGISTRY}/team/api", f"{REGISTRY}/team/api:v1.0.0"),
        (f"{REGISTRY}/team/api", f"{REGISTRY}/team/api:latest"),
        (f"{REGISTRY}/base/alpine", f"{REGISTRY}/base/alpine:3.20"),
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


def test_kubernetes_container_resolves_to_registry_platform_image(
    neo4j_session,
    monkeypatch,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _sync(neo4j_session, _client(monkeypatch, f"https://{REGISTRY}", REPOSITORIES))
    containers = deepcopy(KUBERNETES_CONTAINER_DATA)[:1]
    containers[0]["image"] = f"{REGISTRY}/team/api:v1.0.0"
    containers[0]["status_image_id"] = f"{REGISTRY}/team/api@{API_AMD64}"
    containers[0]["status_image_sha"] = API_AMD64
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
    ) == {("my-pod-container", API_AMD64)}
    assert check_rels(
        neo4j_session,
        "Container",
        "name",
        "Image",
        "uri",
        "RESOLVED_IMAGE",
    ) == {("my-pod-container", f"{REGISTRY}/team/api")}


def test_each_registry_keeps_its_own_image(neo4j_session, monkeypatch):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    alpine_only = {"base/alpine": {"3.20": ALPINE}}
    registry = _client(monkeypatch, f"https://{REGISTRY}", alpine_only)
    mirror = _client(monkeypatch, f"https://{OTHER_REGISTRY}", alpine_only)
    _sync(neo4j_session, registry)
    _sync(neo4j_session, mirror)
    second_tag = TEST_UPDATE_TAG + 1
    mirror_without_alpine = _client(
        monkeypatch,
        f"https://{OTHER_REGISTRY}",
        {"team/api": REPOSITORIES["team/api"]},
    )

    # Act
    _sync(neo4j_session, mirror_without_alpine, second_tag)
    _sync(neo4j_session, registry, second_tag)

    # Assert
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImage",
        ["id", "registry_id", "lastupdated"],
    ) == {
        (f"{REGISTRY}@{ALPINE}", REGISTRY, second_tag),
        (f"{OTHER_REGISTRY}@{API_INDEX}", OTHER_REGISTRY, second_tag),
        (f"{OTHER_REGISTRY}@{API_AMD64}", OTHER_REGISTRY, second_tag),
        (f"{OTHER_REGISTRY}@{API_ARM64}", OTHER_REGISTRY, second_tag),
    }
    assert check_rels(
        neo4j_session,
        "OCIRegistryImage",
        "id",
        "OCIRegistryImageLayer",
        "id",
        "HAS_LAYER",
    ) == {
        (f"{REGISTRY}@{ALPINE}", f"{REGISTRY}@{BASE_DIFF_ID}"),
        (f"{OTHER_REGISTRY}@{API_AMD64}", f"{OTHER_REGISTRY}@{BASE_DIFF_ID}"),
        (f"{OTHER_REGISTRY}@{API_AMD64}", f"{OTHER_REGISTRY}@{APP_AMD64_DIFF_ID}"),
        (f"{OTHER_REGISTRY}@{API_ARM64}", f"{OTHER_REGISTRY}@{BASE_DIFF_ID}"),
        (f"{OTHER_REGISTRY}@{API_ARM64}", f"{OTHER_REGISTRY}@{APP_ARM64_DIFF_ID}"),
    }
    assert check_nodes(
        neo4j_session,
        "OCIRegistryImageTag",
        ["id", "lastupdated"],
    ) == {
        (f"{REGISTRY}/base/alpine:3.20", second_tag),
        (f"{OTHER_REGISTRY}/team/api:v1.0.0", second_tag),
        (f"{OTHER_REGISTRY}/team/api:latest", second_tag),
    }


def test_configured_repositories_skip_the_catalog(neo4j_session, monkeypatch):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    client = _client(monkeypatch, f"https://{REGISTRY}", REPOSITORIES)

    def catalog_denied() -> Iterator[list[str]]:
        raise AssertionError("the catalog is not readable")

    monkeypatch.setattr(client, "list_repositories", catalog_denied)

    # Act
    _sync(neo4j_session, client, configured_repositories=["base/alpine"])

    # Assert
    assert check_nodes(neo4j_session, "OCIRegistryRepository", ["id"]) == {
        (f"{REGISTRY}/base/alpine",),
    }
    assert check_nodes(neo4j_session, "OCIRegistryImage", ["digest"]) == {(ALPINE,)}
