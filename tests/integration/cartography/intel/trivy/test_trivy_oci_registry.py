import json
from copy import deepcopy

import pytest

import cartography.intel.oci_registry
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.intel.trivy import sync_trivy_from_dir
from tests.data.oci_registry.registry import ALPINE
from tests.data.oci_registry.registry import API_AMD64
from tests.data.oci_registry.registry import API_INDEX
from tests.data.oci_registry.registry import BLOBS
from tests.data.oci_registry.registry import MANIFESTS
from tests.data.oci_registry.registry import REPOSITORIES
from tests.data.trivy.trivy_gitlab_sample import TRIVY_GITLAB_SAMPLE
from tests.integration.cartography.intel.oci_registry.fake_registry import FakeRegistry
from tests.integration.cartography.intel.oci_registry.fake_registry import PASSWORD
from tests.integration.cartography.intel.oci_registry.fake_registry import (
    RegistryContent,
)
from tests.integration.cartography.intel.oci_registry.fake_registry import USERNAME
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789


@pytest.mark.parametrize(
    ("artifact_name", "repo_digest", "scanned_digest"),
    [
        # A scan by digest, as a scanner pulls a platform image from a manifest list.
        ("team/api@" + API_AMD64, "team/api@" + API_AMD64, API_AMD64),
        # A scan by tag of a single-platform image.
        ("base/alpine:3.20", "base/alpine@" + ALPINE, ALPINE),
        # A multi-platform image promoted to a second repository and scanned by its
        # tag there: only the tag names the target, as the platform digest was
        # recorded under the first repository.
        ("team/api-release:v1.0.0", "team/api-release@" + API_AMD64, API_AMD64),
        # The same promoted image scanned by its platform digest in the second
        # repository, which no tag names directly.
        (
            "team/api-release@" + API_AMD64,
            "team/api-release@" + API_AMD64,
            API_AMD64,
        ),
    ],
    ids=[
        "digest-reference",
        "tag-reference",
        "promoted-tag-reference",
        "promoted-digest-reference",
    ],
)
def test_trivy_findings_attach_to_registry_images(
    neo4j_session,
    tmp_path,
    artifact_name,
    repo_digest,
    scanned_digest,
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    repositories = {**REPOSITORIES, "team/api-release": {"v1.0.0": API_INDEX}}
    with FakeRegistry(RegistryContent(repositories, MANIFESTS, BLOBS)) as registry:
        client = OCIRegistryClient(registry.url, USERNAME, PASSWORD)
        cartography.intel.oci_registry.sync(
            neo4j_session,
            client,
            None,
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG, "REGISTRY_ID": client.registry_id},
        )
    host = registry.registry_id
    report = deepcopy(TRIVY_GITLAB_SAMPLE)
    report["ArtifactName"] = f"{host}/{artifact_name}"
    report["Metadata"]["RepoTags"] = []
    report["Metadata"]["RepoDigests"] = [f"{host}/{repo_digest}"]
    (tmp_path / "scan.json").write_text(json.dumps(report))

    # Act
    sync_trivy_from_dir(
        neo4j_session,
        f"{tmp_path}/",
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    # Assert
    assert check_rels(
        neo4j_session,
        "TrivyImageFinding",
        "id",
        "OCIRegistryImage",
        "digest",
        "AFFECTS",
    ) == {
        ("TIF|CVE-2024-99999", scanned_digest),
        ("TIF|CVE-2024-88888", scanned_digest),
    }
