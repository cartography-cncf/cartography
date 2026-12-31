import json
from typing import Any
from typing import cast
from unittest.mock import Mock
from unittest.mock import mock_open
from unittest.mock import patch

import pytest

import cartography.intel.scaleway.container_registry.namespaces
from cartography.intel.common.object_store import ReportRef
from cartography.intel.trivy import sync_trivy_from_dir
from tests.data.scaleway.container_registry import SCALEWAY_REGISTRY_IMAGES
from tests.data.scaleway.container_registry import SCALEWAY_REGISTRY_NAMESPACES
from tests.data.scaleway.container_registry import SCALEWAY_REGISTRY_TAGS
from tests.data.scaleway.container_registry import TEST_TAG_DIGEST
from tests.data.trivy.trivy_gcp_sample import TRIVY_GCP_SAMPLE
from tests.integration.cartography.intel.azure.test_container_registry import (
    _sync_container_registry,
)
from tests.integration.cartography.intel.azure.test_container_registry import (
    AZURELINUX_AMD64,
)
from tests.integration.cartography.intel.scaleway.test_projects import (
    _ensure_local_neo4j_has_test_projects_and_orgs,
)
from tests.integration.cartography.intel.trivy.test_helpers import (
    assert_trivy_image_relationships,
)

TEST_UPDATE_TAG = 123456789
SCALEWAY_ORG_ID = "0681c477-fbb9-4820-b8d6-0eef10cfcd6d"


def _sync_scaleway_registry(neo4j_session):
    _ensure_local_neo4j_has_test_projects_and_orgs(neo4j_session)
    with patch.object(
        cartography.intel.scaleway.container_registry.namespaces,
        "get",
        return_value=(
            SCALEWAY_REGISTRY_NAMESPACES,
            SCALEWAY_REGISTRY_IMAGES,
            SCALEWAY_REGISTRY_TAGS,
        ),
    ):
        cartography.intel.scaleway.container_registry.namespaces.sync(
            neo4j_session,
            Mock(),
            {"UPDATE_TAG": TEST_UPDATE_TAG, "ORG_ID": SCALEWAY_ORG_ID},
            org_id=SCALEWAY_ORG_ID,
            projects_id=[SCALEWAY_ORG_ID],
            update_tag=TEST_UPDATE_TAG,
        )


def _report_for(scanned_ref: str) -> dict[str, Any]:
    return {
        **TRIVY_GCP_SAMPLE,
        "ArtifactName": scanned_ref,
        "Metadata": {
            **cast(dict[str, Any], TRIVY_GCP_SAMPLE["Metadata"]),
            "RepoTags": [],
            "RepoDigests": [scanned_ref],
        },
    }


# The scanner pulls every image by repository and digest, the only name Trivy then
# reports, and a report attaches to whichever registry's image carries that digest.
@pytest.mark.parametrize(
    "sync_registry, scanned_ref, digest",
    [
        (
            _sync_container_registry,
            f"myregistry.azurecr.io/base/azurelinux@{AZURELINUX_AMD64}",
            AZURELINUX_AMD64,
        ),
        (
            _sync_scaleway_registry,
            f"rg.fr-par.scw.cloud/demo-namespace/demo-image@{TEST_TAG_DIGEST}",
            TEST_TAG_DIGEST,
        ),
    ],
    ids=["azure_container_registry", "scaleway_container_registry"],
)
def test_sync_trivy_matches_registry_image_by_digest(
    neo4j_session, sync_registry, scanned_ref, digest
):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    sync_registry(neo4j_session)

    with (
        patch(
            "builtins.open",
            new_callable=mock_open,
            read_data=json.dumps(_report_for(scanned_ref)).encode("utf-8"),
        ),
        patch(
            "cartography.intel.common.object_store.LocalReportReader.list_reports",
            return_value=[ReportRef(uri="/tmp/scan.json", name="scan.json")],
        ),
    ):
        sync_trivy_from_dir(
            neo4j_session,
            "/tmp",
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG},
        )

    assert_trivy_image_relationships(
        neo4j_session,
        {
            ("3.0.15-1~deb12u1|openssl", digest),
            ("7.88.1-10+deb12u5|curl", digest),
            ("2.36-9+deb12u4|libc6", digest),
        },
        {
            ("TIF|CVE-2024-77777", digest),
            ("TIF|CVE-2024-66666", digest),
        },
    )
