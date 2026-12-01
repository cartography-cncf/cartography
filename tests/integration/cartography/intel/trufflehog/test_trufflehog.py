import datetime
import json
from pathlib import Path
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.aws.ecr
import tests.data.aws.ecr
from cartography.intel.common.object_store import LocalReportReader
from cartography.intel.trufflehog import sync_trufflehog_from_report_reader
from tests.data.aws.ecr import MANIFEST_LIST_DIGEST
from tests.data.trufflehog import AWS_ACCESS_KEY_ID
from tests.data.trufflehog import AWS_RESULT
from tests.data.trufflehog import AWS_SECRET_ACCESS_KEY
from tests.data.trufflehog import GITHUB_RESULT
from tests.data.trufflehog import GITHUB_TOKEN
from tests.data.trufflehog import IMAGE_DIGEST
from tests.data.trufflehog import MANIFEST_LIST_RESULT
from tests.data.trufflehog import OTHER_IMAGE_DIGEST
from tests.data.trufflehog import OTHER_IMAGE_RESULT
from tests.data.trufflehog import TAG_ONLY_RESULT
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_UPDATE_TAG_2 = 123456790
TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"


def _sync_multi_arch_ecr_image(neo4j_session) -> None:
    """Sync a manifest list with amd64, arm64, and attestation children from ECR."""
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    describe_images = MagicMock()
    describe_images.paginate.return_value = [
        {"imageDetails": [tests.data.aws.ecr.MULTI_ARCH_IMAGE_DETAILS]},
    ]
    client = MagicMock()
    client.get_paginator.return_value = describe_images
    client.batch_get_image.return_value = (
        tests.data.aws.ecr.BATCH_GET_MANIFEST_LIST_RESPONSE
    )
    boto3_session = MagicMock()
    boto3_session.client.return_value = client
    with patch.object(
        cartography.intel.aws.ecr,
        "get_ecr_repositories",
        return_value=[
            {
                "repositoryArn": f"arn:aws:ecr:{TEST_REGION}:{TEST_ACCOUNT_ID}:repository/multi-arch-repository",
                "registryId": TEST_ACCOUNT_ID,
                "repositoryName": "multi-arch-repository",
                "repositoryUri": f"{TEST_ACCOUNT_ID}.dkr.ecr.{TEST_REGION}.amazonaws.com/multi-arch-repository",
                "createdAt": datetime.datetime(2025, 1, 1, 0, 0, 1),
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


def _seed_graph(neo4j_session) -> None:
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _sync_multi_arch_ecr_image(neo4j_session)
    neo4j_session.run(
        """
        MERGE (k:AWSAccountAccessKey {id: $key_id})
        SET k.accesskeyid = $key_id
        """,
        key_id=AWS_ACCESS_KEY_ID,
    )


def _write_report(directory: Path, name: str, results: list[dict]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(
        "".join(json.dumps(result) + "\n" for result in results),
    )


def _sync(neo4j_session, directory: Path, update_tag: int) -> None:
    sync_trufflehog_from_report_reader(
        neo4j_session,
        LocalReportReader(str(directory)),
        update_tag,
    )


def test_sync_links_findings_to_images_and_access_keys(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(
        tmp_path,
        "api.json",
        [AWS_RESULT, GITHUB_RESULT, TAG_ONLY_RESULT],
    )
    _write_report(tmp_path, "worker.json", [OTHER_IMAGE_RESULT])
    _write_report(tmp_path, "index.json", [MANIFEST_LIST_RESULT])

    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    assert check_nodes(
        neo4j_session,
        "TruffleHogFinding",
        [
            "detector_name",
            "verified",
            "verification_error",
            "file_path",
            "image_digest",
            "aws_access_key_id",
            "arn",
        ],
    ) == {
        (
            "AWS",
            True,
            None,
            "/app/.env",
            IMAGE_DIGEST,
            AWS_ACCESS_KEY_ID,
            "arn:aws:iam::123456789012:user/deploy",
        ),
        (
            "Github",
            False,
            "context deadline exceeded",
            "image-metadata:history:4:created-by",
            IMAGE_DIGEST,
            None,
            None,
        ),
        (
            "Github",
            False,
            "context deadline exceeded",
            "/srv/config.yaml",
            OTHER_IMAGE_DIGEST,
            None,
            None,
        ),
        (
            "AWS",
            True,
            None,
            "/etc/app.conf",
            MANIFEST_LIST_DIGEST,
            AWS_ACCESS_KEY_ID,
            "arn:aws:iam::123456789012:user/deploy",
        ),
    }
    # Findings attach only to the concrete platform images, once each, never
    # to the manifest list, which carries ImageManifestList instead of Image.
    assert check_rels(
        neo4j_session,
        "TruffleHogFinding",
        "detector_name",
        "AWSECRImage",
        "digest",
        "AFFECTS",
    ) == {
        ("AWS", IMAGE_DIGEST),
        ("Github", IMAGE_DIGEST),
        ("Github", OTHER_IMAGE_DIGEST),
    }
    assert (
        neo4j_session.run(
            "MATCH (:TruffleHogFinding)-[r:AFFECTS]->(:Image) RETURN count(r) AS n",
        ).single()["n"]
        == 3
    )
    assert check_rels(
        neo4j_session,
        "TruffleHogFinding",
        "detector_name",
        "Image",
        "_ont_digest",
        "AFFECTS",
    ) == {
        ("AWS", IMAGE_DIGEST),
        ("Github", IMAGE_DIGEST),
        ("Github", OTHER_IMAGE_DIGEST),
    }
    assert check_rels(
        neo4j_session,
        "TruffleHogFinding",
        "file_path",
        "AWSAccountAccessKey",
        "accesskeyid",
        "AFFECTS",
    ) == {("/app/.env", AWS_ACCESS_KEY_ID), ("/etc/app.conf", AWS_ACCESS_KEY_ID)}
    assert check_nodes(
        neo4j_session,
        "SecurityIssue",
        ["_ont_source", "_ont_title", "_ont_type"],
    ) == {
        ("trufflehog", "AWS credential", "AWS"),
        ("trufflehog", "Github credential", "Github"),
    }


def test_sync_never_stores_raw_secrets(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])

    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    stored_values = [
        str(value)
        for record in neo4j_session.run(
            "MATCH (f:TruffleHogFinding) RETURN properties(f) AS props",
        )
        for value in record["props"].values()
    ]
    assert stored_values
    for secret in (AWS_SECRET_ACCESS_KEY, GITHUB_TOKEN):
        assert not any(secret in value for value in stored_values)


def test_cleanup_removes_findings_no_longer_reported(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    _write_report(tmp_path, "api.json", [AWS_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert check_nodes(neo4j_session, "TruffleHogFinding", ["detector_name"]) == {
        ("AWS",),
    }


@pytest.mark.parametrize(
    ("removed_images", "expected"),
    [
        ([], {("AWS", IMAGE_DIGEST), ("Github", OTHER_IMAGE_DIGEST)}),
        ([OTHER_IMAGE_DIGEST], {("AWS", IMAGE_DIGEST)}),
    ],
    ids=["scan-failed", "image-removed"],
)
def test_cleanup_keeps_findings_of_unreported_images_still_in_graph(
    neo4j_session, tmp_path, removed_images, expected
):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT])
    _write_report(tmp_path, "worker.json", [OTHER_IMAGE_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    (tmp_path / "worker.json").unlink()
    neo4j_session.run(
        "MATCH (i:Image) WHERE i._ont_digest IN $digests DETACH DELETE i",
        digests=removed_images,
    )
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert (
        check_nodes(
            neo4j_session, "TruffleHogFinding", ["detector_name", "image_digest"]
        )
        == expected
    )


def test_unreadable_report_keeps_previous_findings(neo4j_session, tmp_path):
    _seed_graph(neo4j_session)
    _write_report(tmp_path, "api.json", [AWS_RESULT, GITHUB_RESULT])
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG)

    (tmp_path / "api.json").write_text("not json\n")
    _sync(neo4j_session, tmp_path, TEST_UPDATE_TAG_2)

    assert check_nodes(neo4j_session, "TruffleHogFinding", ["detector_name"]) == {
        ("AWS",),
        ("Github",),
    }
