from copy import deepcopy

import pytest
import requests

import cartography.intel.harbor
import cartography.intel.ontology.packages
from cartography.analysis.ontology.analysis import CONTAINER_RESOLVED_IMAGE
from cartography.intel.harbor.client import HarborClient
from cartography.intel.kubernetes.clusters import load_kubernetes_cluster
from cartography.intel.kubernetes.namespaces import load_namespaces
from cartography.intel.kubernetes.pods import load_containers
from cartography.intel.kubernetes.pods import load_pods
from cartography.util import run_typed_analysis_job
from tests.data.harbor.registry import AMD64
from tests.data.harbor.registry import AMD64_SBOM
from tests.data.harbor.registry import ARM64
from tests.data.harbor.registry import INDEX
from tests.data.harbor.registry import report
from tests.data.harbor.registry import sbom_package
from tests.data.harbor.registry import scan_overview
from tests.data.harbor.registry import UNTAGGED
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_DATA
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_IDS
from tests.data.kubernetes.clusters import KUBERNETES_CLUSTER_NAMES
from tests.data.kubernetes.namespaces import KUBERNETES_CLUSTER_1_NAMESPACES_DATA
from tests.data.kubernetes.pods import KUBERNETES_CONTAINER_DATA
from tests.data.kubernetes.pods import KUBERNETES_PODS_DATA
from tests.integration.cartography.intel.harbor.fake_harbor import FakeHarbor
from tests.integration.cartography.intel.harbor.fake_harbor import PASSWORD
from tests.integration.cartography.intel.harbor.fake_harbor import USERNAME
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

FIRST_TAG = 1
SECOND_TAG = 2


def _sync(
    neo4j_session,
    harbor: FakeHarbor,
    update_tag: int = FIRST_TAG,
    password: str = PASSWORD,
    sync_sboms: bool = False,
) -> None:
    client = HarborClient(harbor.url, USERNAME, password)
    cartography.intel.harbor.sync(
        neo4j_session,
        client,
        update_tag,
        {"UPDATE_TAG": update_tag, "REGISTRY_ID": client.registry_id},
        sync_sboms=sync_sboms,
    )


@pytest.fixture
def graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    return neo4j_session


# One item per page makes every list paginate.
@pytest.mark.parametrize("page_size", [100, 1])
def test_sync_records_projects_repositories_images_and_tags(graph, page_size):
    # Act
    with FakeHarbor(page_size) as harbor:
        _sync(graph, harbor)
    host = harbor.registry_id

    # Assert
    assert check_nodes(graph, "HarborRegistry", ["id", "version"]) == {
        (host, "v2.14.0-abc"),
    }
    assert check_nodes(
        graph,
        "HarborProject",
        ["id", "public", "auto_scan", "prevent_vulnerable_images"],
    ) == {
        (f"{host}/library", True, None, None),
        (f"{host}/team", False, True, True),
    }
    assert check_rels(
        graph,
        "HarborProject",
        "name",
        "ContainerRegistry",
        "_ont_uri",
        "CONTAINS",
    ) == {
        ("library", f"{host}/library/nginx"),
        ("team", f"{host}/team/backend/api"),
    }
    # The attestation and the Helm chart are not images.
    assert check_nodes(
        graph,
        "Image",
        ["_ont_digest", "_ont_architecture", "_ont_variant", "_ont_source_uri"],
    ) == {
        (AMD64, "amd64", None, "https://github.com/example/nginx"),
        (ARM64, "arm64", "v8", "https://github.com/example/nginx"),
        (UNTAGGED, "amd64", None, "https://github.com/example/nginx"),
    }
    assert check_nodes(graph, "ImageManifestList", ["digest"]) == {(INDEX,)}
    assert check_rels(
        graph,
        "HarborImage",
        "digest",
        "HarborImage",
        "digest",
        "CONTAINS_IMAGE",
    ) == {(INDEX, AMD64), (INDEX, ARM64)}
    assert check_rels(
        graph,
        "ImageTag",
        "id",
        "HarborImage",
        "digest",
        "IMAGE",
    ) == {
        (f"{host}/library/nginx:1.27", INDEX),
        (f"{host}/library/nginx:latest", INDEX),
        (f"{host}/team/backend/api:v1", AMD64),
    }
    # Harbor's zero time means that the tag was never pulled.
    assert check_nodes(graph, "HarborImageTag", ["name", "last_pulled_at"]) == {
        ("1.27", "2026-01-11T00:00:00.000Z"),
        ("latest", None),
        ("v1", None),
    }
    assert check_rels(
        graph,
        "HarborRepository",
        "name",
        "HarborImageTag",
        "name",
        "REPO_IMAGE",
    ) == {
        ("library/nginx", "1.27"),
        ("library/nginx", "latest"),
        ("team/backend/api", "v1"),
    }


def test_sync_links_a_repository_to_untagged_and_shared_images(graph):
    # Act
    with FakeHarbor() as harbor:
        _sync(graph, harbor)

    # Assert
    rows = graph.run(
        """
        MATCH (repo:HarborRepository)-[r:CONTAINS]->(image:HarborImage)
        RETURN repo.name, image.digest, r.last_pulled_at, r.labels
        """,
    )
    assert {(*row.values()[:3], tuple(row.values()[3])) for row in rows} == {
        ("library/nginx", INDEX, "2026-01-11T00:00:00.000Z", ()),
        ("library/nginx", AMD64, None, ()),
        ("library/nginx", ARM64, None, ()),
        ("team/backend/api", AMD64, "2026-01-20T00:00:00.000Z", ("approved",)),
        ("team/backend/api", UNTAGGED, None, ()),
    }


def test_sync_records_vulnerabilities(graph):
    # Act
    with FakeHarbor() as harbor:
        _sync(graph, harbor)
    host = harbor.registry_id

    # Assert: a repository without a scan result for a shared image does not hide
    # the result from the repository that has one.
    assert check_nodes(
        graph,
        "HarborImage",
        ["digest", "scan_status", "vulnerability_count"],
    ) == {
        (INDEX, "Success", 3),
        (AMD64, "Success", 3),
        (ARM64, None, None),
        (UNTAGGED, "Success", 1),
    }
    assert check_nodes(graph, "Risk", ["id"]) == {
        (f"{host}|CVE-2024-0001",),
        (f"{host}|GHSA-aaaa-bbbb-cccc",),
    }
    # Only a CVE identifier earns the CVE label.
    assert check_nodes(
        graph,
        "CVE",
        [
            "_ont_cve_id",
            "_ont_base_severity",
            "_ont_vuln_status",
            "_ont_base_score",
            "_ont_vector_string",
        ],
    ) == {("CVE-2024-0001", "high", "fixed", 7.5, "CVSS:3.1/NVD")}
    # Each image keeps its own rating: the worst of the packages that carry it.
    ratings = graph.run(
        """
        MATCH (f:HarborImageFinding)-[r:AFFECTS]->(image:Image)
        RETURN f.name, image.digest, r.severity, r.status
        """,
    )
    assert {tuple(row.values()) for row in ratings} == {
        ("CVE-2024-0001", AMD64, "Critical", "affected"),
        ("CVE-2024-0001", UNTAGGED, "High", "fixed"),
        ("GHSA-aaaa-bbbb-cccc", AMD64, "Unknown", "fixed"),
    }
    assert check_rels(
        graph,
        "HarborImageFinding",
        "name",
        "HarborPackage",
        "name",
        "AFFECTS",
    ) == {
        ("CVE-2024-0001", "libssl"),
        ("CVE-2024-0001", "openssl"),
        ("GHSA-aaaa-bbbb-cccc", "requests"),
    }
    assert check_rels(
        graph,
        "HarborPackage",
        "name",
        "Image",
        "digest",
        "DEPLOYED",
    ) == {
        ("libssl", AMD64),
        ("openssl", AMD64),
        ("requests", AMD64),
        ("libssl", UNTAGGED),
    }
    assert check_rels(
        graph,
        "HarborPackage",
        "name",
        "Fix",
        "version",
        "SHOULD_UPDATE_TO",
    ) == {("libssl", "1.1"), ("requests", "2.0")}
    assert check_rels(
        graph,
        "HarborFix",
        "version",
        "HarborImageFinding",
        "name",
        "APPLIES_TO",
    ) == {("1.1", "CVE-2024-0001"), ("2.0", "GHSA-aaaa-bbbb-cccc")}


def _vulnerability_graph(neo4j_session) -> set[tuple[str, str, str]]:
    rows = neo4j_session.run(
        """
        MATCH (a)-[r:AFFECTS|DEPLOYED|SHOULD_UPDATE_TO|APPLIES_TO]->(b)
        RETURN a.id, type(r), b.id
        """,
    )
    return {tuple(row.values()) for row in rows}


@pytest.mark.parametrize("status", ["Running", "Error"])
def test_findings_survive_a_scan_without_a_report(graph, status):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor)
        before = _vulnerability_graph(graph)
        harbor.reports.clear()
        for repository, digest in (
            ("library/nginx", AMD64),
            ("team/backend/api", UNTAGGED),
        ):
            harbor.artifact(repository, digest)["scan_overview"] = scan_overview(status)

        # Act
        _sync(graph, harbor, SECOND_TAG)

    # Assert
    assert before and _vulnerability_graph(graph) == before
    assert (AMD64, status) in check_nodes(
        graph,
        "HarborImage",
        ["digest", "scan_status"],
    )


def test_fixed_vulnerabilities_are_removed(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor)
        harbor.reports[AMD64] = report()

        # Act
        _sync(graph, harbor, SECOND_TAG)
    host = harbor.registry_id

    # Assert: only what the other image still has remains.
    assert _vulnerability_graph(graph) == {
        (f"{host}|CVE-2024-0001", "AFFECTS", f"{host}@{UNTAGGED}"),
        (f"{host}|CVE-2024-0001", "AFFECTS", f"{host}|1.0|libssl"),
        (f"{host}|1.0|libssl", "DEPLOYED", f"{host}@{UNTAGGED}"),
        (f"{host}|1.0|libssl", "SHOULD_UPDATE_TO", f"{host}|1.1|libssl"),
        (f"{host}|1.1|libssl", "APPLIES_TO", f"{host}|CVE-2024-0001"),
    }
    assert check_nodes(graph, "HarborPackage", ["name"]) == {("libssl",)}


def _package_version_rels(neo4j_session, update_tag: int) -> set[tuple[str, str, str]]:
    """Run the ontology packages sync and return the PackageVersion edges."""
    cartography.intel.ontology.packages.sync(
        neo4j_session,
        update_tag,
        {"UPDATE_TAG": update_tag},
    )
    rows = neo4j_session.run(
        """
        MATCH (p:PackageVersion)-[r:DEPLOYED|SHOULD_UPDATE_TO|AFFECTS]-(other)
        RETURN p.id, type(r), coalesce(other.digest, other.version, other.name)
        """,
    )
    return {tuple(row.values()) for row in rows}


def test_sbom_links_packages_to_package_versions(graph):
    # Act
    with FakeHarbor() as harbor:
        _sync(graph, harbor, sync_sboms=True)

    # Assert: the packages of the image without an SBOM stay unlinked.
    assert _package_version_rels(graph, FIRST_TAG) == {
        ("deb|debian/bash|5.1-2", "DEPLOYED", AMD64),
        ("deb|debian/libssl|1.0", "DEPLOYED", AMD64),
        ("deb|debian/libssl|1.0", "AFFECTS", "CVE-2024-0001"),
        ("deb|debian/libssl|1.0", "SHOULD_UPDATE_TO", "1.1"),
        ("deb|debian/openssl|1.0", "DEPLOYED", AMD64),
        ("deb|debian/openssl|1.0", "AFFECTS", "CVE-2024-0001"),
        ("pypi|requests|1.0", "DEPLOYED", AMD64),
        ("pypi|requests|1.0", "AFFECTS", "GHSA-aaaa-bbbb-cccc"),
        ("pypi|requests|1.0", "SHOULD_UPDATE_TO", "2.0"),
    }
    assert check_nodes(graph, "HarborPackage", ["name", "normalized_id"]) == {
        ("bash", "deb|debian/bash|5.1-2"),
        ("libssl", "deb|debian/libssl|1.0"),
        ("openssl", "deb|debian/openssl|1.0"),
        ("requests", "pypi|requests|1.0"),
        ("libssl", None),
    }


def test_sbom_does_not_guess_between_ecosystems(graph):
    with FakeHarbor() as harbor:
        # Arrange
        harbor.sboms[AMD64_SBOM]["packages"].append(
            sbom_package("requests", "1.0", "pkg:deb/debian/requests@1.0"),
        )

        # Act
        _sync(graph, harbor, sync_sboms=True)

    # Assert: both are installed, and neither gets the vulnerability.
    rels = _package_version_rels(graph, FIRST_TAG)
    assert {rel for rel in rels if "requests" in rel[0]} == {
        ("deb|debian/requests|1.0", "DEPLOYED", AMD64),
        ("pypi|requests|1.0", "DEPLOYED", AMD64),
    }
    assert ("GHSA-aaaa-bbbb-cccc", f"{harbor.registry_id}|1.0|requests") in check_rels(
        graph,
        "HarborImageFinding",
        "name",
        "HarborPackage",
        "id",
        "AFFECTS",
    )


def test_missing_sbom_keeps_vulnerabilities_and_removes_package_versions(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor, sync_sboms=True)
        assert _package_version_rels(graph, FIRST_TAG)
        harbor.sboms.clear()

        # Act
        _sync(graph, harbor, SECOND_TAG, sync_sboms=True)

    # Assert
    assert _package_version_rels(graph, SECOND_TAG) == set()
    assert check_nodes(graph, "PackageVersion", ["id"]) == set()
    assert check_nodes(graph, "HarborPackage", ["name", "purl"]) == {
        ("libssl", None),
        ("openssl", None),
        ("requests", None),
    }


def _node_ids(neo4j_session) -> set[str]:
    return {row["id"] for row in neo4j_session.run("MATCH (n) RETURN n.id AS id")}


def test_rejected_credentials_do_not_delete_private_projects(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor)
        before = _node_ids(graph)

        # Act: Harbor answers 200 with only the public projects.
        with pytest.raises(PermissionError, match="did not accept"):
            _sync(graph, harbor, SECOND_TAG, password="expired")

    # Assert
    assert _node_ids(graph) == before


def test_failed_read_does_not_delete_anything(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor)
        before = _node_ids(graph)
        harbor.errors["/projects/team/repositories"] = 403

        # Act
        with pytest.raises(requests.HTTPError):
            _sync(graph, harbor, SECOND_TAG)

    # Assert
    assert _node_ids(graph) == before


def test_each_registry_keeps_its_own_nodes(graph):
    # Arrange
    with FakeHarbor() as first, FakeHarbor() as second:
        _sync(graph, first, FIRST_TAG)
        _sync(graph, second, FIRST_TAG)
        del first.artifacts["library/nginx"]
        del first.artifacts["team/backend/api"]

        # Act
        _sync(graph, first, SECOND_TAG)

    # Assert
    assert check_nodes(graph, "HarborImage", ["registry_id", "digest"]) == {
        (second.registry_id, digest) for digest in (INDEX, AMD64, ARM64, UNTAGGED)
    }
    assert check_nodes(graph, "HarborImageFinding", ["registry_id", "name"]) == {
        (second.registry_id, "CVE-2024-0001"),
        (second.registry_id, "GHSA-aaaa-bbbb-cccc"),
    }
    assert len(check_nodes(graph, "HarborProject", ["id"])) == 4


def test_kubernetes_container_resolves_to_the_vulnerable_image(graph):
    # Arrange
    with FakeHarbor() as harbor:
        _sync(graph, harbor)
    # The kubelet reports the manifest list's digest for a multi-platform tag.
    containers = deepcopy(KUBERNETES_CONTAINER_DATA)[:1]
    containers[0]["status_image_sha"] = INDEX
    containers[0]["architecture_normalized"] = "amd64"
    pods = deepcopy(KUBERNETES_PODS_DATA)[:1]
    pods[0]["containers"] = containers
    cluster = {
        "cluster_id": KUBERNETES_CLUSTER_IDS[0],
        "cluster_name": KUBERNETES_CLUSTER_NAMES[0],
    }
    load_kubernetes_cluster(graph, KUBERNETES_CLUSTER_DATA, FIRST_TAG)
    load_namespaces(
        graph,
        KUBERNETES_CLUSTER_1_NAMESPACES_DATA,
        FIRST_TAG,
        KUBERNETES_CLUSTER_NAMES[0],
        KUBERNETES_CLUSTER_IDS[0],
    )
    load_pods(graph, pods, update_tag=FIRST_TAG, **cluster)
    load_containers(graph, containers, update_tag=FIRST_TAG, **cluster)

    # Act
    run_typed_analysis_job(CONTAINER_RESOLVED_IMAGE, graph, {"UPDATE_TAG": FIRST_TAG})

    # Assert
    rows = graph.run(
        """
        MATCH (c:Container)-[:RESOLVED_IMAGE]->(:Image)<-[:AFFECTS]-(f:CVE)
        RETURN c.name, f._ont_cve_id
        """,
    )
    assert {tuple(row.values()) for row in rows} == {
        ("my-pod-container", "CVE-2024-0001"),
    }


@pytest.mark.parametrize(
    ("url", "username", "password"),
    [
        ("https://user:secret@harbor.example.com", None, None),
        ("harbor.example.com", None, None),
        # A missing secret must not fall back to anonymous access.
        ("https://harbor.example.com", USERNAME, None),
    ],
)
def test_client_rejects_unsafe_configuration(url, username, password):
    with pytest.raises(ValueError):
        HarborClient(url, username, password)
