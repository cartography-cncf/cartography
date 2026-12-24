"""
Trivy reports for a multi-architecture ECR tag.

`trivy image <repo>:<tag>` resolves the tag's image index to one platform image, but
writes the index digest in `Metadata.RepoDigests`. The index node carries the
`ImageManifestList` label, not `Image`, so the findings must land on the platform
child that Trivy scanned.
"""

import copy
import json
from datetime import datetime
from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws.ecr
import tests.data.aws.ecr
from cartography.intel.aws.inspector import load_inspector_findings
from cartography.intel.aws.inspector import transform_inspector_findings
from cartography.intel.common.object_store import LocalReportReader
from cartography.intel.common.object_store import ReportRef
from cartography.intel.trivy import sync_trivy_from_dir
from tests.data.trivy.trivy_sample import TRIVY_SAMPLE
from tests.integration.cartography.intel.aws.common import create_test_account

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789
REPO_URI = "000000000000.dkr.ecr.us-east-1.amazonaws.com/multi-arch-repository"
INDEX_DIGEST = tests.data.aws.ecr.MANIFEST_LIST_DIGEST
AMD64_DIGEST = tests.data.aws.ecr.MANIFEST_LIST_AMD64_DIGEST
ARM64_DIGEST = tests.data.aws.ecr.MANIFEST_LIST_ARM64_DIGEST


def _sync_multi_arch_repository(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    mock_client = MagicMock()
    describe_paginator = MagicMock()
    describe_paginator.paginate.return_value = [
        {"imageDetails": [tests.data.aws.ecr.MULTI_ARCH_IMAGE_DETAILS]},
    ]
    mock_client.get_paginator.return_value = describe_paginator
    mock_client.batch_get_image.return_value = (
        tests.data.aws.ecr.BATCH_GET_MANIFEST_LIST_RESPONSE
    )
    boto3_session = MagicMock()
    boto3_session.client.return_value = mock_client
    with patch.object(
        cartography.intel.aws.ecr,
        "get_ecr_repositories",
        return_value=[
            {
                "repositoryArn": "arn:aws:ecr:us-east-1:000000000000:repository/multi-arch-repository",
                "registryId": TEST_ACCOUNT_ID,
                "repositoryName": "multi-arch-repository",
                "repositoryUri": REPO_URI,
                "createdAt": "2025-01-01T00:00:00",
            },
        ],
    ):
        cartography.intel.aws.ecr.sync(
            neo4j_session,
            boto3_session,
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
        )


def _trivy_report_for_tag(architecture, os_name="linux"):
    # The report that `trivy image <repo>:v1.0 --platform <os>/<arch>` writes: the
    # tag in RepoTags, the index digest in RepoDigests, the scanned platform in
    # ImageConfig.
    report = copy.deepcopy(TRIVY_SAMPLE)
    report["ArtifactName"] = f"{REPO_URI}:v1.0"
    report["Metadata"]["RepoTags"] = [f"{REPO_URI}:v1.0"]
    report["Metadata"]["RepoDigests"] = [f"{REPO_URI}@{INDEX_DIGEST}"]
    report["Metadata"]["ImageConfig"]["architecture"] = architecture
    report["Metadata"]["ImageConfig"]["os"] = os_name
    return report


def _sync_trivy_report(neo4j_session, report):
    with (
        patch.object(
            LocalReportReader,
            "list_reports",
            return_value=[ReportRef(uri="/tmp/scan.json", name="scan.json")],
        ),
        patch(
            "builtins.open",
            new_callable=lambda: (
                lambda *args, **kwargs: _BytesFile(json.dumps(report).encode())
            ),
        ),
    ):
        sync_trivy_from_dir(
            neo4j_session,
            "/tmp",
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
        )


class _BytesFile:
    def __init__(self, data):
        self._data = data

    def read(self, *args, **kwargs):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _affected_digests(neo4j_session):
    return {
        row["digest"]
        for row in neo4j_session.run(
            """
            MATCH (:TrivyImageFinding)-[:AFFECTS]->(img:AWSECRImage)
            RETURN DISTINCT img.digest AS digest
            """,
        )
    }


def test_trivy_report_for_a_multi_arch_tag_links_to_the_scanned_platform_image(
    neo4j_session,
):
    # Arrange
    _sync_multi_arch_repository(neo4j_session)

    # Act
    _sync_trivy_report(neo4j_session, _trivy_report_for_tag("amd64"))

    # Assert: the findings land on the amd64 child, not on the index or arm64.
    assert _affected_digests(neo4j_session) == {AMD64_DIGEST}
    assert (
        neo4j_session.run(
            """
            MATCH (:TrivyPackage)-[:DEPLOYED]->(img:AWSECRImage)
            RETURN collect(DISTINCT img.digest) AS digests
            """,
        ).single()["digests"]
        == [AMD64_DIGEST]
    )
    # The tag a workload references reaches the findings through the index.
    reachable = neo4j_session.run(
        """
        MATCH (:AWSECRRepositoryImage {tag: 'v1.0'})-[:IMAGE]->(:ImageManifestList)
              -[:CONTAINS_IMAGE]->(child:Image)<-[:AFFECTS]-(f:TrivyImageFinding)
        RETURN count(DISTINCT f) AS findings, collect(DISTINCT child.digest) AS children
        """,
    ).single()
    assert reachable["findings"] > 0
    assert reachable["children"] == [AMD64_DIGEST]


def test_trivy_report_for_a_multi_arch_tag_picks_the_child_by_architecture(
    neo4j_session,
):
    # Arrange
    _sync_multi_arch_repository(neo4j_session)

    # Act
    _sync_trivy_report(neo4j_session, _trivy_report_for_tag("arm64"))

    # Assert
    assert _affected_digests(neo4j_session) == {ARM64_DIGEST}


def test_trivy_report_with_no_matching_platform_is_not_guessed(neo4j_session):
    # Arrange: the index holds amd64 and arm64 only.
    _sync_multi_arch_repository(neo4j_session)

    # Act
    _sync_trivy_report(neo4j_session, _trivy_report_for_tag("s390x"))

    # Assert: no child matches, so no image gets the findings.
    assert _affected_digests(neo4j_session) == set()


def test_trivy_report_is_not_linked_to_a_child_without_an_os(neo4j_session):
    # Arrange: the amd64 child matches the report's architecture but has no OS.
    _sync_multi_arch_repository(neo4j_session)
    neo4j_session.run(
        """
        MATCH (i:AWSECRImage {digest: $digest})
        REMOVE i.os, i._ont_os
        """,
        digest=AMD64_DIGEST,
    )

    # Act
    _sync_trivy_report(neo4j_session, _trivy_report_for_tag("amd64", "linux"))

    # Assert: the child's platform can't be verified, so no image gets the findings.
    assert _affected_digests(neo4j_session) == set()


def test_trivy_report_keeps_the_index_digest_when_an_image_node_has_it(
    neo4j_session,
):
    # Arrange: another registry module labels the same index digest `Image`.
    _sync_multi_arch_repository(neo4j_session)
    neo4j_session.run(
        """
        MERGE (i:Image {id: $digest})
        SET i._ont_digest = $digest, i.lastupdated = $update_tag
        """,
        digest=INDEX_DIGEST,
        update_tag=TEST_UPDATE_TAG,
    )

    # Act
    _sync_trivy_report(neo4j_session, _trivy_report_for_tag("amd64"))

    # Assert: the findings stay on the node that had them before this resolution.
    assert _affected_digests(neo4j_session) == set()
    assert (
        neo4j_session.run(
            """
            MATCH (:TrivyImageFinding)-[:AFFECTS]->(img:Image)
            RETURN collect(DISTINCT img._ont_digest) AS digests
            """,
        ).single()["digests"]
        == [INDEX_DIGEST]
    )


def test_inspector_finding_on_a_platform_image_is_reachable_from_the_tag(
    neo4j_session,
):
    """
    Inspector reports an ECR finding on the platform image digest, so the existing
    CONTAINS_IMAGE edge already carries it to the tag. This guards that path.
    """
    # Arrange
    _sync_multi_arch_repository(neo4j_session)
    finding_arn = (
        "arn:aws:inspector2:us-east-1:000000000000:finding/"
        "0123456789abcdef0123456789abcdef"
    )
    findings, _, _, _ = transform_inspector_findings(
        [
            {
                "awsAccountId": TEST_ACCOUNT_ID,
                "description": "A test finding.",
                "findingArn": finding_arn,
                "firstObservedAt": datetime(2026, 1, 1),
                "updatedAt": datetime(2026, 1, 2),
                "severity": "HIGH",
                "status": "ACTIVE",
                "title": "Test finding",
                "type": "NETWORK_REACHABILITY",
                "resources": [
                    {
                        "id": (
                            "arn:aws:ecr:us-east-1:000000000000:repository/"
                            f"multi-arch-repository/{AMD64_DIGEST}"
                        ),
                        "type": "AWS_ECR_CONTAINER_IMAGE",
                    },
                ],
            },
        ],
    )

    # Act
    load_inspector_findings(
        neo4j_session, findings, TEST_REGION, TEST_UPDATE_TAG, TEST_ACCOUNT_ID
    )

    # Assert
    rows = neo4j_session.run(
        """
        MATCH (:AWSECRRepositoryImage {tag: 'v1.0'})-[:IMAGE]->(:ImageManifestList)
              -[:CONTAINS_IMAGE]->(child:Image)<-[:AFFECTS]-(f:AWSInspectorFinding)
        RETURN f.id AS finding, child.digest AS digest
        """,
    ).data()
    assert rows == [{"finding": finding_arn, "digest": AMD64_DIGEST}]
