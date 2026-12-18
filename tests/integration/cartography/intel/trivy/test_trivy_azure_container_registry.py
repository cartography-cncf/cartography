import json
from typing import Any
from typing import cast
from unittest.mock import mock_open
from unittest.mock import patch

from cartography.intel.common.object_store import ReportRef
from cartography.intel.trivy import sync_trivy_from_dir
from tests.data.trivy.trivy_gcp_sample import TRIVY_GCP_SAMPLE
from tests.integration.cartography.intel.azure.test_container_registry import (
    _sync_container_registry,
)
from tests.integration.cartography.intel.azure.test_container_registry import (
    AZURELINUX_AMD64,
)
from tests.integration.cartography.intel.azure.test_container_registry import (
    COMMON_JOB_PARAMETERS,
)
from tests.integration.cartography.intel.azure.test_container_registry import (
    TEST_UPDATE_TAG,
)
from tests.integration.cartography.intel.trivy.test_helpers import (
    assert_trivy_image_relationships,
)

# The scanner pulls a platform image of a manifest list by repository and digest,
# which is the only name Trivy then reports.
SCANNED_REF = f"myregistry.azurecr.io/base/azurelinux@{AZURELINUX_AMD64}"
TRIVY_ACR_SAMPLE = {
    **TRIVY_GCP_SAMPLE,
    "ArtifactName": SCANNED_REF,
    "Metadata": {
        **cast(dict[str, Any], TRIVY_GCP_SAMPLE["Metadata"]),
        "RepoTags": [],
        "RepoDigests": [SCANNED_REF],
    },
}


@patch(
    "builtins.open",
    new_callable=mock_open,
    read_data=json.dumps(TRIVY_ACR_SAMPLE).encode("utf-8"),
)
@patch(
    "cartography.intel.common.object_store.LocalReportReader.list_reports",
    return_value=[ReportRef(uri="/tmp/scan.json", name="scan.json")],
)
def test_sync_trivy_azure_container_registry(
    mock_list_reports,
    mock_file_open,
    neo4j_session,
):
    _sync_container_registry(neo4j_session)

    sync_trivy_from_dir(
        neo4j_session,
        "/tmp",
        TEST_UPDATE_TAG,
        COMMON_JOB_PARAMETERS,
    )

    assert_trivy_image_relationships(
        neo4j_session,
        {
            ("3.0.15-1~deb12u1|openssl", AZURELINUX_AMD64),
            ("7.88.1-10+deb12u5|curl", AZURELINUX_AMD64),
            ("2.36-9+deb12u4|libc6", AZURELINUX_AMD64),
        },
        {
            ("TIF|CVE-2024-77777", AZURELINUX_AMD64),
            ("TIF|CVE-2024-66666", AZURELINUX_AMD64),
        },
    )
