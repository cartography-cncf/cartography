import json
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


def test_sync_writes_artifact_batches_before_reading_later_pages(graph, monkeypatch):
    # Arrange
    monkeypatch.setattr(cartography.intel.harbor, "WRITE_BATCH_SIZE", 1)
    list_artifacts = HarborClient.list_artifacts

    def observe_artifact_pages(client, project_name, repository_name, with_accessories):
        pages = list_artifacts(client, project_name, repository_name, with_accessories)
        yield next(pages)
        if project_name == "library":
            assert check_nodes(graph, "HarborImage", ["digest"]) == {(INDEX,)}
        yield from pages

    monkeypatch.setattr(HarborClient, "list_artifacts", observe_artifact_pages)

    # Act
    with FakeHarbor(page_size=1) as harbor:
        _sync(graph, harbor)

    # Assert
    assert check_rels(
        graph,
        "HarborImage",
        "digest",
        "HarborImage",
        "digest",
        "CONTAINS_IMAGE",
    ) == {(INDEX, AMD64), (INDEX, ARM64)}
    assert (ARM64, "v8", "v8") in check_nodes(
        graph,
        "HarborImage",
        ["digest", "variant", "_ont_variant"],
    )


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
    # Only a CVE identifier earns the CVE label. Ratings belong to each image.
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
    ) == {("CVE-2024-0001", None, None, 7.5, "CVSS:3.1/NVD")}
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


@pytest.mark.parametrize("status", [None, "Running", "Error"])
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
            harbor.artifact(repository, digest)["scan_overview"] = (
                scan_overview(status) if status else None
            )

        # Act
        _sync(graph, harbor, SECOND_TAG)

    # Assert
    assert before and _vulnerability_graph(graph) == before
    assert (AMD64, status) in check_nodes(
        graph,
        "HarborImage",
        ["digest", "scan_status"],
    )


def test_sync_removes_legacy_ontology_ratings_from_retained_findings(graph):
    with FakeHarbor() as harbor:
        # Arrange: an earlier sync exported an image's ratings onto shared findings.
        _sync(graph, harbor)
        graph.run(
            "MATCH (f:HarborImageFinding) "
            "SET f._ont_base_severity = 'high', f._ont_vuln_status = 'fixed'",
        ).consume()
        harbor.reports.clear()

        # Act
        _sync(graph, harbor, SECOND_TAG)

    # Assert: the migration also clears ratings on findings that weren't reloaded.
    assert check_nodes(
        graph,
        "HarborImageFinding",
        ["name", "_ont_base_severity", "_ont_vuln_status"],
    ) == {
        ("CVE-2024-0001", None, None),
        ("GHSA-aaaa-bbbb-cccc", None, None),
    }


def test_fetching_in_several_batches_gives_the_same_graph(graph, monkeypatch):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor, sync_sboms=True)
        expected = _vulnerability_graph(graph)
        graph.run("MATCH (n) DETACH DELETE n").consume()
        monkeypatch.setattr("cartography.intel.harbor.FETCH_WORKERS", 1)

        # Act
        _sync(graph, harbor, sync_sboms=True)

    # Assert
    assert expected
    assert _vulnerability_graph(graph) == expected


def test_fixed_vulnerabilities_are_removed(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor)
        harbor.reports[AMD64] = report()

        # Act
        _sync(graph, harbor, SECOND_TAG)
    host = harbor.registry_id

    # Assert: only what the other image still has remains.
    finding_id = f"{host}|CVE-2024-0001"
    package_id = f"{host}|1.0|libssl"
    image_id = f"{host}@{UNTAGGED}"
    fix_id = json.dumps(
        [image_id, "CVE-2024-0001", package_id, "1.1"], separators=(",", ":")
    )
    assert _vulnerability_graph(graph) == {
        (finding_id, "AFFECTS", image_id),
        (finding_id, "AFFECTS", package_id),
        (package_id, "DEPLOYED", image_id),
        (package_id, "SHOULD_UPDATE_TO", fix_id),
        (fix_id, "APPLIES_TO", finding_id),
        (fix_id, "APPLIES_TO", image_id),
    }
    assert check_nodes(graph, "HarborPackage", ["name"]) == {("libssl",)}


def _fixes_by_image(graph):
    rows = graph.run(
        """
        MATCH (img:HarborImage)<-[:APPLIES_TO]-(fix:HarborFix)
        MATCH (p:HarborPackage)-[:SHOULD_UPDATE_TO]->(fix)
              -[:APPLIES_TO]->(f:HarborImageFinding)-[:AFFECTS]->(img)
        RETURN img.digest, f.name, p.name, p.version, fix.version
        """,
    )
    return {tuple(row.values()) for row in rows}


def test_a_pending_scan_does_not_inherit_another_images_fix(graph):
    with FakeHarbor() as harbor:
        # Arrange: both images have the same CVE and package version. Only one has a fix.
        harbor.reports[UNTAGGED]["vulnerabilities"][0].update(
            status="will_not_fix",
            fix_version="",
        )

        # Act
        _sync(graph, harbor)

        # Assert
        assert _fixes_by_image(graph) == {
            (AMD64, "CVE-2024-0001", "libssl", "1.0", "1.1"),
            (AMD64, "GHSA-aaaa-bbbb-cccc", "requests", "1.0", "2.0"),
        }

        # Arrange: the reporting image loses the fix while the other scan is pending.
        harbor.reports[AMD64]["vulnerabilities"][0].update(
            status="will_not_fix",
            fix_version="",
        )
        harbor.artifact("team/backend/api", UNTAGGED)["scan_overview"] = scan_overview(
            "Running"
        )
        del harbor.reports[UNTAGGED]

        # Act
        _sync(graph, harbor, SECOND_TAG)

        # Assert
        assert _fixes_by_image(graph) == {
            (AMD64, "GHSA-aaaa-bbbb-cccc", "requests", "1.0", "2.0"),
        }
        assert check_nodes(graph, "HarborFix", ["version"]) == {("2.0",)}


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


def test_unlisted_sbom_keeps_vulnerabilities_and_removes_package_versions(graph):
    with FakeHarbor() as harbor:
        # Arrange
        _sync(graph, harbor, sync_sboms=True)
        assert _package_version_rels(graph, FIRST_TAG)
        harbor.artifact("team/backend/api", AMD64)["accessories"] = []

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


def test_unavailable_listed_sbom_preserves_packages_and_refreshes_findings(graph):
    with FakeHarbor() as harbor:
        # Arrange: the listing still advertises the SBOM, but the download returns 404.
        _sync(graph, harbor, sync_sboms=True)
        previous = _package_version_rels(graph, FIRST_TAG)
        del harbor.sboms[AMD64_SBOM]
        vulnerabilities = harbor.reports[AMD64]["vulnerabilities"]
        harbor.reports[AMD64] = report(*vulnerabilities[:2])

        # Act
        _sync(graph, harbor, SECOND_TAG, sync_sboms=True)

    # Assert: the SBOM-only packages and current findings keep their links.
    assert _package_version_rels(graph, SECOND_TAG) == previous - {
        ("pypi|requests|1.0", "AFFECTS", "GHSA-aaaa-bbbb-cccc"),
        ("pypi|requests|1.0", "SHOULD_UPDATE_TO", "2.0"),
    }
    assert check_nodes(graph, "HarborImageFinding", ["name"]) == {
        ("CVE-2024-0001",),
    }
    assert check_nodes(graph, "HarborPackage", ["name", "normalized_id"]) == {
        ("bash", "deb|debian/bash|5.1-2"),
        ("libssl", "deb|debian/libssl|1.0"),
        ("openssl", "deb|debian/openssl|1.0"),
        ("requests", "pypi|requests|1.0"),
        ("libssl", None),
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
        second.reports[UNTAGGED]["vulnerabilities"][0]["fix_version"] = "1.2"
        _sync(graph, first, FIRST_TAG)
        _sync(graph, second, SECOND_TAG)
        del first.artifacts["library/nginx"]
        del first.artifacts["team/backend/api"]

        # Act
        _sync(graph, first, SECOND_TAG + 1)

    # Assert
    assert check_nodes(graph, "HarborImage", ["registry_id", "digest"]) == {
        (second.registry_id, digest) for digest in (INDEX, AMD64, ARM64, UNTAGGED)
    }
    assert check_nodes(graph, "HarborImageFinding", ["registry_id", "name"]) == {
        (second.registry_id, "CVE-2024-0001"),
        (second.registry_id, "GHSA-aaaa-bbbb-cccc"),
    }
    assert check_nodes(graph, "HarborFix", ["registry_id", "version"]) == {
        (second.registry_id, version) for version in ("1.1", "1.2", "2.0")
    }
    assert check_nodes(graph, "HarborProject", ["id"]) == {
        (f"{registry_id}/{project_name}",)
        for registry_id in (first.registry_id, second.registry_id)
        for project_name in ("library", "team")
    }


@pytest.mark.parametrize(
    ("digest", "registry_source", "architecture", "platform_digest"),
    [
        (INDEX, None, "amd64", AMD64),
        (INDEX, "runtime", "amd64", AMD64),
        (INDEX, "spec", "arm64", ARM64),
        (AMD64, "runtime", "amd64", AMD64),
        (ARM64, "runtime", "arm64", ARM64),
        (INDEX, "alias", "amd64", AMD64),
    ],
)
def test_kubernetes_container_resolves_to_the_vulnerable_image(
    graph, digest, registry_source, architecture, platform_digest
):
    # Arrange
    with FakeHarbor() as harbor, FakeHarbor() as mirror:
        harbor.artifact("library/nginx", ARM64)["scan_overview"] = scan_overview(
            "Success",
            total=1,
            fixable=1,
        )
        harbor.reports[ARM64] = report(harbor.reports[AMD64]["vulnerabilities"][0])
        _sync(graph, harbor)
        if registry_source in ("runtime", "spec"):
            _sync(graph, mirror)
    containers = deepcopy(KUBERNETES_CONTAINER_DATA)[:1]
    container = containers[0]
    container["status_image_sha"] = digest
    container["status_image_id"] = f"docker-pullable://library/nginx@{digest}"
    container["image"] = "library/nginx:1.27"
    container["architecture_normalized"] = architecture
    if registry_source == "runtime":
        container["status_image_id"] = (
            f"docker-pullable://{harbor.registry_id}/library/nginx@{digest}"
        )
        container["image"] = f"{mirror.registry_id}/library/nginx:1.27"
    elif registry_source == "spec":
        container["image"] = f"{harbor.registry_id}/library/nginx:1.27"
    elif registry_source == "alias":
        # A pull-through host that no HarborRegistry has as its ID.
        container["status_image_id"] = (
            f"docker-pullable://mirror.example.com/library/nginx@{digest}"
        )
        container["image"] = "mirror.example.com/library/nginx:1.27"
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
    assert check_rels(
        graph,
        "KubernetesContainer",
        "name",
        "HarborImage",
        "id",
        "HAS_IMAGE",
    ) == {("my-pod-container", f"{harbor.registry_id}@{digest}")}
    rows = graph.run(
        """
        MATCH (c:Container)-[:RESOLVED_IMAGE]->(i:Image)<-[:AFFECTS]-(f:CVE)
        RETURN c.name, i.registry_id, i.digest, f._ont_cve_id
        """,
    )
    assert {tuple(row.values()) for row in rows} == {
        ("my-pod-container", harbor.registry_id, platform_digest, "CVE-2024-0001"),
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
