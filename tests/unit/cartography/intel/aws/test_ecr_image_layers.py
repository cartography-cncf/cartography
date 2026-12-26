import asyncio
import contextlib
import json
import logging
from unittest.mock import AsyncMock
from unittest.mock import MagicMock

import httpx
import pytest
from botocore.exceptions import ClientError

import cartography.intel.aws.ecr_image_layers as ecr_layers
import tests.data.aws.ecr as test_data
from cartography.intel.aws.ecr_image_layers import batch_get_manifest
from cartography.intel.aws.ecr_image_layers import ECRLayerFetchTransientError
from cartography.intel.aws.ecr_image_layers import extract_repo_uri_from_image_uri
from cartography.intel.aws.ecr_image_layers import fetch_image_layers_async
from cartography.intel.aws.ecr_image_layers import get_blob_json_via_presigned
from cartography.intel.aws.ecr_image_layers import transform_ecr_image_layers
from cartography.intel.supply_chain import extract_workflow_path_from_ref


def test_load_ecr_image_layers_flattens_relationships(monkeypatch):
    load_mock = MagicMock()
    monkeypatch.setattr(ecr_layers, "load", load_mock)

    layers = [
        {
            "diff_id": "sha256:layer-1",
            "is_empty": False,
            "next_diff_ids": ["sha256:layer-2", "sha256:layer-3"],
            "head_image_ids": ["sha256:image-1"],
            "tail_image_ids": ["sha256:image-2"],
        },
        {
            "diff_id": "sha256:layer-2",
            "is_empty": False,
        },
    ]

    ecr_layers.load_ecr_image_layers(
        MagicMock(),
        layers,
        "us-east-1",
        "123456789012",
        123,
    )

    node_call, next_call, head_call, tail_call = load_mock.call_args_list
    assert node_call.args[1].__class__.__name__ == "ECRImageLayerNodeSchema"
    assert node_call.kwargs["batch_size"] == ecr_layers.ECR_LAYER_BATCH_SIZE
    assert next_call.args[1].__class__.__name__ == "ECRImageLayerNextRelSchema"
    assert next_call.args[2] == [
        {"diff_id": "sha256:layer-1", "next_diff_ids": ["sha256:layer-2"]},
        {"diff_id": "sha256:layer-1", "next_diff_ids": ["sha256:layer-3"]},
    ]
    assert head_call.args[1].__class__.__name__ == "ECRImageLayerHeadRelSchema"
    assert head_call.args[2] == [
        {"head_image_ids": ["sha256:image-1"], "diff_id": "sha256:layer-1"},
    ]
    assert tail_call.args[1].__class__.__name__ == "ECRImageLayerTailRelSchema"
    assert tail_call.args[2] == [
        {"tail_image_ids": ["sha256:image-2"], "diff_id": "sha256:layer-1"},
    ]
    assert all(
        call.kwargs["batch_size"] == ecr_layers.ECR_LAYER_REL_BATCH_SIZE
        for call in load_mock.call_args_list[1:]
    )


def test_load_ecr_image_layer_memberships_flattens_has_layer(monkeypatch):
    load_mock = MagicMock()
    monkeypatch.setattr(ecr_layers, "load", load_mock)

    memberships = [
        {
            "imageDigest": "sha256:image-1",
            "layer_diff_ids": ["sha256:layer-1", "sha256:layer-2"],
        },
        {
            "imageDigest": "sha256:image-2",
            "layer_diff_ids": ["sha256:layer-3"],
        },
    ]

    ecr_layers.load_ecr_image_layer_memberships(
        MagicMock(),
        memberships,
        "us-east-1",
        "123456789012",
        123,
    )

    enrichment_call = load_mock.call_args_list[0]
    has_layer_call = load_mock.call_args_list[1]
    assert enrichment_call.args[1].__class__.__name__ == "ECRImageLayerEnrichmentSchema"
    assert enrichment_call.kwargs["batch_size"] == ecr_layers.ECR_LAYER_BATCH_SIZE
    assert has_layer_call.args[1].__class__.__name__ == "ECRImageHasLayerRelSchema"
    assert has_layer_call.args[2] == [
        {"imageDigest": "sha256:image-1", "layer_diff_ids": ["sha256:layer-1"]},
        {"imageDigest": "sha256:image-1", "layer_diff_ids": ["sha256:layer-2"]},
        {"imageDigest": "sha256:image-2", "layer_diff_ids": ["sha256:layer-3"]},
    ]
    assert has_layer_call.kwargs["batch_size"] == ecr_layers.ECR_LAYER_REL_BATCH_SIZE


def test_cleanup_skips_all_writes_when_fetch_incomplete(monkeypatch):
    run_scoped_analysis_job_mock = MagicMock()
    monkeypatch.setattr(
        ecr_layers,
        "run_scoped_analysis_job",
        run_scoped_analysis_job_mock,
    )

    ecr_layers.cleanup(
        MagicMock(),
        {"UPDATE_TAG": 123, "AWS_ID": "123456789012"},
        fetch_complete=False,
    )

    run_scoped_analysis_job_mock.assert_not_called()


def test_extract_circleci_label_provenance_normalizes_namespaced_labels():
    config_json = {
        "config": {
            "Labels": {
                "com.example.CIRCLE_REPOSITORY_URL": "git@github.com:ExampleOrg/service.git",
                "com.example.CIRCLE_SHA1": "abcdef0123456789abcdef0123456789abcdef01",
                "com.example.DOCKERFILE": "deploy/Dockerfile",
            }
        }
    }

    assert ecr_layers._extract_circleci_label_provenance(config_json) == {
        "source_uri": "https://github.com/ExampleOrg/service",
        "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
        "source_file": "deploy/Dockerfile",
    }


def test_extract_config_label_provenance_reads_codebuild_variables():
    config_json = {
        "config": {
            "Labels": {
                "CODEBUILD_SOURCE_REPO_URL": "https://github.com/ExampleOrg/service.git",
                "CODEBUILD_RESOLVED_SOURCE_VERSION": "abcdef0123456789abcdef0123456789abcdef01",
            }
        }
    }

    assert ecr_layers._extract_config_label_provenance(config_json) == {
        "source_uri": "https://github.com/ExampleOrg/service",
        "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
    }


def test_extract_config_label_provenance_prefers_circleci_labels():
    config_json = {
        "config": {
            "Labels": {
                "com.example.CIRCLE_REPOSITORY_URL": "git@github.com:ExampleOrg/service.git",
                "CODEBUILD_SOURCE_REPO_URL": "https://github.com/ExampleOrg/other.git",
            }
        }
    }

    assert ecr_layers._extract_config_label_provenance(config_json) == {
        "source_uri": "https://github.com/ExampleOrg/service",
    }


def test_extract_config_label_provenance_reads_oci_source_labels():
    config_json = {
        "config": {
            "Labels": {
                "org.opencontainers.image.source": "https://github.com/ExampleOrg/service.git",
                "org.opencontainers.image.revision": "abcdef0123456789abcdef0123456789abcdef01",
            }
        }
    }

    assert ecr_layers._extract_config_label_provenance(config_json) == {
        "source_uri": "https://github.com/ExampleOrg/service",
        "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
    }


def test_extract_circleci_label_provenance_ignores_empty_or_missing_labels():
    config_json = {
        "config": {
            "Labels": {
                "com.example.CIRCLE_REPOSITORY_URL": "",
                "com.example.CIRCLE_SHA1": "   ",
                "com.example.UNRELATED": "value",
            }
        }
    }

    assert ecr_layers._extract_circleci_label_provenance(config_json) == {}


def test_extract_circleci_label_provenance_skips_ambiguous_suffix_labels(caplog):
    config_json = {
        "config": {
            "Labels": {
                "com.example.CIRCLE_REPOSITORY_URL": "git@github.com:ExampleOrg/service.git",
                "io.example.CIRCLE_REPOSITORY_URL": "git@github.com:ExampleOrg/other.git",
                "com.example.CIRCLE_SHA1": "abcdef0123456789abcdef0123456789abcdef01",
            }
        }
    }

    with caplog.at_level(logging.WARNING):
        assert ecr_layers._extract_circleci_label_provenance(config_json) == {
            "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
        }

    assert "multiple label keys matched by suffix" in caplog.text


def test_extract_circleci_label_provenance_ignores_empty_duplicate_suffix_labels():
    config_json = {
        "config": {
            "Labels": {
                "com.example.CIRCLE_SHA1": "",
                "io.example.CIRCLE_SHA1": "abcdef0123456789abcdef0123456789abcdef01",
            }
        }
    }

    assert ecr_layers._extract_circleci_label_provenance(config_json) == {
        "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
    }


def test_extract_circleci_label_provenance_ignores_dockerfile_without_circleci_signal():
    config_json = {
        "config": {
            "Labels": {
                "com.example.DOCKERFILE": "deploy/Dockerfile",
            }
        }
    }

    assert ecr_layers._extract_circleci_label_provenance(config_json) == {}


def test_normalize_git_repository_url_strips_https_git_suffix():
    assert (
        ecr_layers._normalize_git_repository_url(
            "https://github.com/ExampleOrg/service.git"
        )
        == "https://github.com/ExampleOrg/service"
    )


def test_label_provenance_does_not_override_attestation_provenance():
    provenance_by_key = {
        "sha256:image": {
            "source_uri": "https://github.com/ExampleOrg/attested",
            "source_revision": "attested-revision",
        }
    }

    ecr_layers._merge_provenance(
        provenance_by_key,
        "sha256:image",
        {
            "source_uri": "https://github.com/ExampleOrg/label",
            "source_revision": "label-revision",
            "source_file": "Dockerfile",
        },
        fallback=True,
    )

    assert provenance_by_key["sha256:image"] == {
        "source_uri": "https://github.com/ExampleOrg/attested",
        "source_revision": "attested-revision",
        "source_file": "Dockerfile",
    }


def test_attestation_provenance_survives_later_label_merge():
    provenance_by_key = {
        "image-uri": {
            ecr_layers.ATTESTATION_PROVENANCE_FIELD: True,
            "parent_image_digest": "sha256:attested-parent",
            "source_uri": "https://github.com/exampleorg/attested",
        }
    }

    ecr_layers._merge_provenance(
        provenance_by_key,
        "image-uri",
        {
            "source_uri": "https://github.com/exampleorg/label",
            "source_revision": "label-revision",
        },
        fallback=True,
    )

    assert provenance_by_key["image-uri"] == {
        ecr_layers.ATTESTATION_PROVENANCE_FIELD: True,
        "parent_image_digest": "sha256:attested-parent",
        "source_uri": "https://github.com/exampleorg/attested",
        "source_revision": "label-revision",
    }


@pytest.mark.parametrize(
    "input_uri,expected_repo_uri",
    [
        # Digest-based URI
        (
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo@sha256:abcdef123456789",
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo",
        ),
        # Tag-based URI
        (
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo:v1.0.0",
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo",
        ),
        # No tag or digest
        (
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo",
            "123456789.dkr.ecr.us-east-1.amazonaws.com/my-repo",
        ),
        # Complex repository name with slashes
        (
            "123456789.dkr.ecr.us-west-2.amazonaws.com/team/service/component:latest",
            "123456789.dkr.ecr.us-west-2.amazonaws.com/team/service/component",
        ),
        # Tag with multiple colons in name
        (
            "123456789.dkr.ecr.us-east-1.amazonaws.com/namespace/my-repo:v1.0.0",
            "123456789.dkr.ecr.us-east-1.amazonaws.com/namespace/my-repo",
        ),
        # Port in tag (edge case)
        (
            "123456789.dkr.ecr.eu-west-1.amazonaws.com/app:build-123",
            "123456789.dkr.ecr.eu-west-1.amazonaws.com/app",
        ),
        # Edge cases
        # Empty string
        ("", ""),
        # Only digest marker (malformed)
        ("@sha256:", ""),
        # Only colon (malformed)
        (":", ""),
        # Multiple @ symbols (should split on first)
        ("repo@sha256:abc@def", "repo"),
        # Mixed digest and tag markers (digest takes precedence)
        ("repo@sha256:abc:tag", "repo"),
    ],
)
def test_extract_repo_uri_from_image_uri(input_uri, expected_repo_uri):
    """Test the extract_repo_uri_from_image_uri helper function."""
    actual_repo_uri = extract_repo_uri_from_image_uri(input_uri)
    assert actual_repo_uri == expected_repo_uri


def test_transform_ecr_image_layers_missing_digest_fails():
    """Test that transform_ecr_image_layers fails when digest is missing from map."""
    image_layers_data = {"repo/image:tag": {"linux/amd64": ["sha256:layer1"]}}
    image_digest_map = {}  # Missing the digest mapping

    # Should raise KeyError since we use direct dictionary access
    with pytest.raises(KeyError):
        transform_ecr_image_layers(image_layers_data, image_digest_map)


def test_transform_ecr_image_layers_empty_input():
    """Test transform_ecr_image_layers with empty input."""
    layers, memberships = transform_ecr_image_layers({}, {})

    assert layers == []
    assert memberships == []


@pytest.mark.parametrize(
    "error_code",
    [
        "AccessDenied",
        "AccessDeniedException",
        "ImageNotFoundException",
        "RepositoryNotFoundException",
    ],
)
def test_batch_get_manifest_skippable_error_returns_empty_result(error_code):
    """Test that access-denied and deleted-image errors are non-fatal when fetching manifests."""
    mock_ecr_client = AsyncMock()
    mock_ecr_client.batch_get_image.side_effect = ClientError(
        {"Error": {"Code": error_code, "Message": error_code}},
        "BatchGetImage",
    )

    manifest, media_type = asyncio.run(
        batch_get_manifest(
            mock_ecr_client,
            "example/repository",
            "sha256:12345",
            ["application/vnd.oci.image.manifest.v1+json"],
        )
    )

    assert manifest == {}
    assert media_type == ""


@pytest.mark.parametrize(
    "failure_code",
    ["UpstreamTooManyRequests", "UpstreamUnavailable"],
)
def test_batch_get_manifest_transient_image_failure_raises_skip_signal(failure_code):
    mock_ecr_client = AsyncMock()
    mock_ecr_client.batch_get_image.return_value = {
        "images": [],
        "failures": [
            {
                "imageId": {"imageDigest": "sha256:12345"},
                "failureCode": failure_code,
                "failureReason": "Upstream registry is unavailable",
            },
        ],
    }

    with pytest.raises(ECRLayerFetchTransientError):
        asyncio.run(
            batch_get_manifest(
                mock_ecr_client,
                "example/repository",
                "sha256:12345",
                ["application/vnd.oci.image.manifest.v1+json"],
            )
        )


def test_read_manifest_lists_skips_only_lists_whose_children_are_complete_here():
    stamped = {"label_provenance_version": ecr_layers.LABEL_PROVENANCE_VERSION}
    existing_properties = {
        "sha256:complete-list": {
            "type": "manifest_list",
            "child_image_digests": ["sha256:amd64", "sha256:arm64"],
            **stamped,
        },
        "sha256:list-with-child-new-to-account": {
            "type": "manifest_list",
            "child_image_digests": ["sha256:amd64", "sha256:other"],
            **stamped,
        },
        "sha256:unstamped-list": {
            "type": "manifest_list",
            "child_image_digests": ["sha256:amd64"],
        },
    }

    assert ecr_layers._read_manifest_lists(
        existing_properties,
        {"sha256:amd64", "sha256:arm64"},
    ) == {"sha256:complete-list"}


def test_batch_get_manifest_transient_aws_error_raises_skip_signal():
    mock_ecr_client = AsyncMock()
    mock_ecr_client.batch_get_image.side_effect = ClientError(
        {
            "Error": {
                "Code": "ServiceUnavailableException",
                "Message": "Try again later",
            },
            "ResponseMetadata": {"HTTPStatusCode": 503},
        },
        "BatchGetImage",
    )

    with pytest.raises(ECRLayerFetchTransientError):
        asyncio.run(
            batch_get_manifest(
                mock_ecr_client,
                "example/repository",
                "sha256:12345",
                ["application/vnd.oci.image.manifest.v1+json"],
            )
        )


def test_get_blob_json_via_presigned_returns_empty_for_deleted_repository():
    mock_ecr_client = AsyncMock()
    mock_ecr_client.get_download_url_for_layer.side_effect = ClientError(
        {"Error": {"Code": "RepositoryNotFoundException", "Message": "deleted"}},
        "GetDownloadUrlForLayer",
    )

    blob = asyncio.run(
        get_blob_json_via_presigned(
            mock_ecr_client,
            "example/repository",
            "sha256:config",
            AsyncMock(),
        )
    )

    assert blob == {}


def test_get_blob_json_via_presigned_retries_remote_protocol_error(mocker):
    mock_ecr_client = AsyncMock()
    mock_ecr_client.get_download_url_for_layer.return_value = {
        "downloadUrl": "https://example.com/blob"
    }

    response = MagicMock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"value": "ok"}

    http_client = AsyncMock()
    http_client.get.side_effect = [
        httpx.RemoteProtocolError("Server disconnected without sending a response."),
        response,
    ]

    sleep = mocker.patch(
        "cartography.intel.aws.ecr_image_layers.asyncio.sleep",
        new=AsyncMock(),
    )

    result = asyncio.run(
        get_blob_json_via_presigned(
            mock_ecr_client,
            "example/repository",
            "sha256:12345",
            http_client,
        )
    )

    assert result == {"value": "ok"}
    assert http_client.get.await_count == 2
    sleep.assert_awaited_once()


def test_get_blob_json_via_presigned_raises_skip_signal_after_retry_exhaustion(mocker):
    mock_ecr_client = AsyncMock()
    mock_ecr_client.get_download_url_for_layer.return_value = {
        "downloadUrl": "https://example.com/blob"
    }

    http_client = AsyncMock()
    http_client.get.side_effect = [
        httpx.ReadError("boom"),
        httpx.ReadError("boom"),
        httpx.ReadError("boom"),
    ]

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.asyncio.sleep",
        new=AsyncMock(),
    )

    with pytest.raises(ECRLayerFetchTransientError):
        asyncio.run(
            get_blob_json_via_presigned(
                mock_ecr_client,
                "example/repository",
                "sha256:12345",
                http_client,
            )
        )


def test_get_blob_json_via_presigned_redacts_presigned_url_in_http_status_logs(
    mocker, caplog
):
    mock_ecr_client = AsyncMock()
    signed_url = "https://example.com/blob?X-Amz-Signature=SECRET&X-Amz-Credential=ABC"
    mock_ecr_client.get_download_url_for_layer.return_value = {
        "downloadUrl": signed_url
    }

    request = httpx.Request("GET", signed_url)
    response = httpx.Response(503, request=request)
    with pytest.raises(httpx.HTTPStatusError) as excinfo:
        response.raise_for_status()
    status_error = excinfo.value

    http_client = AsyncMock()
    http_client.get.side_effect = [status_error, status_error, status_error]

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.asyncio.sleep",
        new=AsyncMock(),
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ECRLayerFetchTransientError):
            asyncio.run(
                get_blob_json_via_presigned(
                    mock_ecr_client,
                    "example/repository",
                    "sha256:12345",
                    http_client,
                )
            )

    assert "X-Amz-Signature" not in caplog.text
    assert "HTTPStatusError(status_code=503)" in caplog.text


def test_fetch_image_layers_async_skips_only_transient_image_failure(mocker):
    repo_uri = "000000000000.dkr.ecr.us-east-1.amazonaws.com/example-repository"
    repo_images_list = [
        {
            "uri": f"{repo_uri}:bad",
            "imageDigest": "sha256:bad",
            "repo_uri": repo_uri,
        },
        {
            "uri": f"{repo_uri}:good",
            "imageDigest": "sha256:good",
            "repo_uri": repo_uri,
        },
    ]

    async def mock_batch_get_manifest(_client, _repo, image_ref, _accepted):
        if image_ref == "sha256:bad":
            raise ECRLayerFetchTransientError("temporary failure")
        return (
            test_data.SAMPLE_MANIFEST,
            "application/vnd.docker.distribution.manifest.v2+json",
        )

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.batch_get_manifest",
        side_effect=mock_batch_get_manifest,
    )
    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.get_blob_json_via_presigned",
        new=AsyncMock(return_value=test_data.SAMPLE_CONFIG_BLOB),
    )

    (
        image_layers_data,
        image_digest_map,
        history_by_diff_id,
        image_attestation_map,
        fetch_complete,
        _,
    ) = asyncio.run(
        fetch_image_layers_async(
            AsyncMock(),
            repo_images_list,
            max_concurrent=2,
        )
    )

    assert f"{repo_uri}:bad" not in image_layers_data
    assert f"{repo_uri}:good" in image_layers_data
    assert image_digest_map == {f"{repo_uri}:good": "sha256:good"}
    assert isinstance(history_by_diff_id, dict)
    assert image_attestation_map == {}
    assert fetch_complete is False


@pytest.mark.asyncio
async def test_fetch_image_layers_async_downloads_blobs_on_one_connection_per_slot(
    mocker,
):
    """
    Every download URL gets a connection right away, and child manifests share the
    max_concurrent limit. Downloads that queued for a connection used to time out
    and fail as if the registry had.
    """
    # Arrange
    max_concurrent = 101  # above httpx's default pool of 100 connections
    outstanding = 0  # download URL issued, blob not yet served
    peak_outstanding = 0
    in_flight = 0  # request received, blob not yet served
    peak_in_flight = 0
    all_slots_busy = asyncio.Event()
    blob = json.dumps(test_data.SAMPLE_CONFIG_BLOB).encode()

    async def serve_blobs(reader, writer):
        nonlocal outstanding, in_flight, peak_in_flight
        try:
            while True:
                await reader.readuntil(b"\r\n\r\n")
                in_flight += 1
                peak_in_flight = max(peak_in_flight, in_flight)
                if in_flight == max_concurrent:
                    all_slots_busy.set()
                # Hold each download until every slot is busy, so the peak shows
                # how many downloads the fetch can run at once.
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(all_slots_busy.wait(), timeout=1)
                in_flight -= 1
                outstanding -= 1
                writer.write(
                    b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n%s"
                    % (len(blob), blob),
                )
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            writer.close()

    server = await asyncio.start_server(
        serve_blobs, "127.0.0.1", 0, backlog=2 * max_concurrent
    )
    port = server.sockets[0].getsockname()[1]

    async def issue_download_url(**_kwargs):
        nonlocal outstanding, peak_outstanding
        outstanding += 1
        peak_outstanding = max(peak_outstanding, outstanding)
        return {"downloadUrl": f"http://127.0.0.1:{port}/blob"}

    ecr_client = AsyncMock()
    ecr_client.get_download_url_for_layer.side_effect = issue_download_url

    async def mock_batch_get_manifest(_client, _repo, image_ref, _accepted):
        if image_ref.startswith("sha256:list"):
            return (
                test_data.SAMPLE_MANIFEST_LIST,
                "application/vnd.docker.distribution.manifest.list.v2+json",
            )
        return (
            test_data.SAMPLE_MANIFEST,
            "application/vnd.docker.distribution.manifest.v2+json",
        )

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.batch_get_manifest",
        side_effect=mock_batch_get_manifest,
    )
    repo_uri = "000000000000.dkr.ecr.us-east-1.amazonaws.com/example-repository"
    repo_images_list = [
        {
            "uri": f"{repo_uri}@sha256:list{i}",
            "imageDigest": f"sha256:list{i}",
            "repo_uri": repo_uri,
        }
        for i in range(max_concurrent)
    ]

    # Act
    async with server:
        image_layers_data, _, _, _, fetch_complete, _ = await fetch_image_layers_async(
            ecr_client,
            repo_images_list,
            max_concurrent=max_concurrent,
        )

    # Assert
    assert peak_outstanding == max_concurrent
    assert peak_in_flight == max_concurrent
    assert len(image_layers_data) == max_concurrent
    assert fetch_complete is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fetch",
    [
        fetch_image_layers_async,
        ecr_layers.fetch_config_label_provenance_async,
    ],
)
async def test_fetch_cancels_siblings_on_unexpected_failure(mocker, fetch):
    repo_uri = "111122223333.dkr.ecr.us-east-1.amazonaws.com/example-repository"
    repo_images_list = [
        {
            "uri": f"{repo_uri}:slow",
            "imageDigest": "sha256:slow",
            "repo_uri": repo_uri,
        },
        {
            "uri": f"{repo_uri}:invalid",
            "imageDigest": "sha256:invalid",
            "repo_uri": repo_uri,
        },
    ]
    slow_started = asyncio.Event()
    slow_cancelled = asyncio.Event()

    async def mock_batch_get_manifest(_client, _repo, image_ref, _accepted):
        if image_ref == "sha256:slow":
            slow_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                slow_cancelled.set()
                raise
        await slow_started.wait()
        raise ClientError(
            {
                "Error": {
                    "Code": "InvalidClientTokenId",
                    "Message": "Synthetic AWS client error",
                },
            },
            "AssumeRole",
        )

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.batch_get_manifest",
        side_effect=mock_batch_get_manifest,
    )

    with pytest.raises(ClientError):
        await fetch(
            AsyncMock(),
            repo_images_list,
            max_concurrent=2,
        )

    assert slow_cancelled.is_set()


def test_fetch_image_layers_async_discards_manifest_list_when_one_child_fails_transiently(
    mocker,
):
    """A transient child failure must discard all partial manifest-list data."""
    repo_uri = "000000000000.dkr.ecr.us-east-1.amazonaws.com/example-repository"
    repo_images_list = [
        {
            "uri": f"{repo_uri}:manifest-list",
            "imageDigest": "sha256:manifest-list",
            "repo_uri": repo_uri,
        },
    ]

    async def mock_batch_get_manifest(_client, _repo, image_ref, _accepted):
        if image_ref == "sha256:manifest-list":
            return (
                test_data.SAMPLE_MANIFEST_LIST,
                "application/vnd.docker.distribution.manifest.list.v2+json",
            )
        if (
            image_ref
            == "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa1"
        ):
            return (
                test_data.SAMPLE_MANIFEST,
                "application/vnd.docker.distribution.manifest.v2+json",
            )
        raise ECRLayerFetchTransientError("temporary child failure")

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.batch_get_manifest",
        side_effect=mock_batch_get_manifest,
    )
    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.get_blob_json_via_presigned",
        new=AsyncMock(return_value=test_data.SAMPLE_CONFIG_BLOB),
    )

    (
        image_layers_data,
        image_digest_map,
        history_by_diff_id,
        image_attestation_map,
        fetch_complete,
        read_digests,
    ) = asyncio.run(
        fetch_image_layers_async(
            AsyncMock(),
            repo_images_list,
            max_concurrent=4,
        )
    )

    assert image_layers_data == {}
    assert image_digest_map == {}
    assert history_by_diff_id == {}
    assert image_attestation_map == {}
    assert fetch_complete is False
    assert read_digests == set()


def test_fetch_image_layers_async_raises_unexpected_child_failure_over_transient(
    mocker,
):
    """An unexpected child error must fail the sync even if a sibling failed transiently."""
    # Arrange
    repo_uri = "000000000000.dkr.ecr.us-east-1.amazonaws.com/example-repository"
    unexpected_error = ClientError(
        {"Error": {"Code": "ValidationException", "Message": "Synthetic error"}},
        "BatchGetImage",
    )

    async def mock_batch_get_manifest(_client, _repo, image_ref, _accepted):
        if image_ref == "sha256:manifest-list":
            return (
                test_data.SAMPLE_MANIFEST_LIST,
                "application/vnd.docker.distribution.manifest.list.v2+json",
            )
        if image_ref.endswith("1"):
            raise ECRLayerFetchTransientError("temporary child failure")
        raise unexpected_error

    mocker.patch(
        "cartography.intel.aws.ecr_image_layers.batch_get_manifest",
        side_effect=mock_batch_get_manifest,
    )

    # Act and assert
    with pytest.raises(ClientError) as raised:
        asyncio.run(
            fetch_image_layers_async(
                AsyncMock(),
                [
                    {
                        "uri": f"{repo_uri}:manifest-list",
                        "imageDigest": "sha256:manifest-list",
                        "repo_uri": repo_uri,
                    },
                ],
                max_concurrent=4,
            )
        )
    assert raised.value is unexpected_error


@pytest.mark.asyncio
async def test_extract_provenance_from_attestation_supports_slsa_v1():
    mock_ecr_client = MagicMock()
    mock_http_client = AsyncMock()

    attestation_manifest = (
        {
            "layers": [
                {"mediaType": "application/vnd.in-toto+json", "digest": "sha256:intoto"}
            ]
        },
        "application/vnd.oci.image.manifest.v1+json",
    )
    attestation_blob = {
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "resolvedDependencies": [
                    {
                        "uri": "pkg:docker/111111111111.dkr.ecr.us-east-1.amazonaws.com/example-base@v1?platform=linux%2Famd64",
                        "digest": {
                            "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                        },
                    },
                    {
                        "uri": "pkg:docker/docker/dockerfile@1.9",
                        "digest": {
                            "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                        },
                    },
                ],
                "externalParameters": {
                    "configSource": {"path": "Dockerfile.custom"},
                },
            },
            "runDetails": {
                "builder": {
                    "id": "https://github.com/exampleco/example-repo/actions/runs/123456789/attempts/1",
                },
                "metadata": {
                    "buildkit_metadata": {
                        "vcs": {
                            "source": "https://github.com/exampleco/example-repo",
                            "revision": "abcdef0123456789abcdef0123456789abcdef01",
                            "localdir:dockerfile": "services/backend",
                        },
                    },
                },
            },
        },
    }

    original_batch_get_manifest = ecr_layers.batch_get_manifest
    original_get_blob = ecr_layers.get_blob_json_via_presigned
    ecr_layers.batch_get_manifest = AsyncMock(return_value=attestation_manifest)
    ecr_layers.get_blob_json_via_presigned = AsyncMock(return_value=attestation_blob)

    try:
        result = await ecr_layers._extract_provenance_from_attestation(
            mock_ecr_client,
            "example-repository",
            "sha256:attestation",
            mock_http_client,
        )
    finally:
        ecr_layers.batch_get_manifest = original_batch_get_manifest
        ecr_layers.get_blob_json_via_presigned = original_get_blob

    assert result is not None
    assert (
        result["parent_image_uri"]
        == "pkg:docker/111111111111.dkr.ecr.us-east-1.amazonaws.com/example-base@v1?platform=linux%2Famd64"
    )
    assert (
        result["parent_image_digest"]
        == "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    )
    assert result["source_uri"] == "https://github.com/exampleco/example-repo"
    assert result["source_revision"] == "abcdef0123456789abcdef0123456789abcdef01"
    assert result["invocation_uri"] == "https://github.com/exampleco/example-repo"
    assert result["source_file"] == "services/backend/Dockerfile.custom"


def test_transform_layers_creates_graph_structure():
    """Test that transform creates proper graph structure from layer data."""
    # Test images sharing base layers (common in Docker)
    image_layers_data = {
        "000000000000.dkr.ecr.us-east-1.amazonaws.com/web-app:v1": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",  # base OS layer
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",  # runtime layer
                "sha256:3333333333333333333333333333333333333333333333333333333333333333",  # app-specific
            ]
        },
        "000000000000.dkr.ecr.us-east-1.amazonaws.com/api-service:v1": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",  # shared base
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",  # shared runtime
                "sha256:4444444444444444444444444444444444444444444444444444444444444444",  # api-specific
            ]
        },
    }

    image_digest_map = {
        "000000000000.dkr.ecr.us-east-1.amazonaws.com/web-app:v1": "sha256:aaaa000000000000000000000000000000000000000000000000000000000001",
        "000000000000.dkr.ecr.us-east-1.amazonaws.com/api-service:v1": "sha256:bbbb000000000000000000000000000000000000000000000000000000000001",
    }

    layers, memberships = transform_ecr_image_layers(
        image_layers_data,
        image_digest_map,
    )

    # Should have 4 unique layers (2 shared, 2 unique)
    assert len(layers) == 4

    # Base layer should be HEAD of both images
    base_layer = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    )
    assert len(base_layer["head_image_ids"]) == 2
    assert (
        "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
        in base_layer["head_image_ids"]
    )
    assert (
        "sha256:bbbb000000000000000000000000000000000000000000000000000000000001"
        in base_layer["head_image_ids"]
    )
    # Base layer should have NEXT pointing to runtime layer
    assert base_layer["next_diff_ids"] == [
        "sha256:2222222222222222222222222222222222222222222222222222222222222222"
    ]

    # Runtime layer should have NEXT pointing to both app-specific layers (divergence point)
    runtime_layer = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:2222222222222222222222222222222222222222222222222222222222222222"
    )
    assert set(runtime_layer["next_diff_ids"]) == {
        "sha256:3333333333333333333333333333333333333333333333333333333333333333",
        "sha256:4444444444444444444444444444444444444444444444444444444444444444",
    }

    # App-specific layers should be TAIL of their respective images
    web_layer = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:3333333333333333333333333333333333333333333333333333333333333333"
    )
    assert web_layer["tail_image_ids"] == [
        "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    ]

    api_layer = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:4444444444444444444444444444444444444444444444444444444444444444"
    )
    assert api_layer["tail_image_ids"] == [
        "sha256:bbbb000000000000000000000000000000000000000000000000000000000001"
    ]
    # TAIL layers should have no NEXT relationships
    assert "next_diff_ids" not in web_layer
    assert "next_diff_ids" not in api_layer

    # Memberships should correspond to both images' layer sequences
    expected_memberships = {
        (
            "sha256:aaaa000000000000000000000000000000000000000000000000000000000001",
            (
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",
                "sha256:3333333333333333333333333333333333333333333333333333333333333333",
            ),
        ),
        (
            "sha256:bbbb000000000000000000000000000000000000000000000000000000000001",
            (
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",
                "sha256:4444444444444444444444444444444444444444444444444444444444444444",
            ),
        ),
    }

    observed_memberships = {
        (m["imageDigest"], tuple(m["layer_diff_ids"])) for m in memberships
    }
    assert observed_memberships == expected_memberships


def test_transform_ecr_image_layers_with_attestation_data():
    """Test that attestation data is correctly added to memberships."""
    image_layers_data = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",
            ]
        }
    }

    image_digest_map = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest": "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    }

    image_attestation_map = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest": {
            ecr_layers.ATTESTATION_PROVENANCE_FIELD: True,
            "parent_image_uri": "pkg:docker/123456789012.dkr.ecr.us-east-1.amazonaws.com/base-images@abc123",
            "parent_image_digest": "sha256:bbbb000000000000000000000000000000000000000000000000000000000001",
        }
    }

    layers, memberships = transform_ecr_image_layers(
        image_layers_data,
        image_digest_map,
        None,  # history_by_diff_id
        image_attestation_map,
    )

    # Should have 2 layers
    assert len(layers) == 2

    # Should have 1 membership with attestation data
    assert len(memberships) == 1
    membership = memberships[0]

    assert (
        membership["imageDigest"]
        == "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    )
    assert len(membership["layer_diff_ids"]) == 2
    assert (
        membership["parent_image_uri"]
        == "pkg:docker/123456789012.dkr.ecr.us-east-1.amazonaws.com/base-images@abc123"
    )
    assert (
        membership["parent_image_digest"]
        == "sha256:bbbb000000000000000000000000000000000000000000000000000000000001"
    )
    assert membership["from_attestation"] is True
    assert membership["confidence"] == "explicit"


def test_transform_ecr_image_layers_marks_source_only_attestation_provenance():
    image_uri = "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest"
    image_digest = (
        "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    )
    layers, memberships = transform_ecr_image_layers(
        {
            image_uri: {
                "linux/amd64": [
                    "sha256:1111111111111111111111111111111111111111111111111111111111111111"
                ]
            }
        },
        {image_uri: image_digest},
        image_attestation_map={
            image_uri: {
                ecr_layers.ATTESTATION_PROVENANCE_FIELD: True,
                "source_uri": "https://github.com/exampleorg/service",
                "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
            }
        },
    )

    assert len(layers) == 1
    assert memberships == [
        {
            "imageDigest": image_digest,
            "layer_diff_ids": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111"
            ],
            "label_provenance_version": ecr_layers.LABEL_PROVENANCE_VERSION,
            "source_uri": "https://github.com/exampleorg/service",
            "source_revision": "abcdef0123456789abcdef0123456789abcdef01",
            "from_attestation": True,
            "confidence": "explicit",
        }
    ]


def test_transform_ecr_image_layers_applies_new_provenance_to_skipped_image():
    image_uri = "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend@sha256:image"

    layers, memberships = transform_ecr_image_layers(
        {},
        {image_uri: "sha256:image"},
        image_attestation_map={
            image_uri: {
                ecr_layers.ATTESTATION_PROVENANCE_FIELD: True,
                "source_uri": "https://github.com/example/service",
            },
        },
        existing_properties_map={
            "sha256:image": {
                "type": "image",
                "layer_diff_ids": ["sha256:layer"],
                "source_revision": "existing-revision",
                "source_file": "Dockerfile",
                "invocation_uri": "https://github.com/example/actions/runs/1",
                "invocation_workflow": ".github/workflows/build.yml",
                "invocation_run_number": "1",
                "parent_image_digest": "sha256:parent",
                "parent_image_uri": "docker.io/library/alpine:3",
                "from_attestation": True,
                "confidence": "explicit",
            },
        },
    )

    assert layers == []
    assert memberships == [
        {
            "imageDigest": "sha256:image",
            "type": "image",
            "layer_diff_ids": ["sha256:layer"],
            "source_uri": "https://github.com/example/service",
            "source_revision": "existing-revision",
            "source_file": "Dockerfile",
            "invocation_uri": "https://github.com/example/actions/runs/1",
            "invocation_workflow": ".github/workflows/build.yml",
            "invocation_run_number": "1",
            "parent_image_digest": "sha256:parent",
            "parent_image_uri": "docker.io/library/alpine:3",
            "from_attestation": True,
            "confidence": "explicit",
        },
    ]


def test_transform_ecr_image_layers_without_attestation_data():
    """Test that transform works without attestation data (backward compatibility)."""
    image_layers_data = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
            ]
        }
    }

    image_digest_map = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/backend:latest": "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    }

    # No attestation map provided
    layers, memberships = transform_ecr_image_layers(
        image_layers_data,
        image_digest_map,
    )

    # Should work without errors
    assert len(layers) == 1
    assert len(memberships) == 1

    membership = memberships[0]
    # Should NOT have parent_image_uri or parent_image_digest
    assert "parent_image_uri" not in membership
    assert "parent_image_digest" not in membership


def test_transform_ecr_image_layers_with_history():
    """Test that history commands are correctly added to layers."""
    image_layers_data = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/app:latest": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",
                "sha256:3333333333333333333333333333333333333333333333333333333333333333",
            ]
        }
    }

    image_digest_map = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/app:latest": "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    }

    history_by_diff_id = {
        "sha256:1111111111111111111111111111111111111111111111111111111111111111": "/bin/sh -c #(nop) ADD file:abc123 in /",
        "sha256:2222222222222222222222222222222222222222222222222222222222222222": "/bin/sh -c apt-get update && apt-get install -y python3",
        "sha256:3333333333333333333333333333333333333333333333333333333333333333": "/bin/sh -c #(nop) COPY dir:xyz789 in /app",
    }

    layers, memberships = transform_ecr_image_layers(
        image_layers_data,
        image_digest_map,
        history_by_diff_id,
    )

    # Should have 3 layers
    assert len(layers) == 3

    # Each layer should have its history command
    for layer in layers:
        diff_id = layer["diff_id"]
        assert "history" in layer, f"Layer {diff_id} should have history"
        assert layer["history"] == history_by_diff_id[diff_id]


def test_transform_ecr_image_layers_with_partial_history():
    """Test that layers without history in the map don't get a history field."""
    image_layers_data = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/app:latest": {
            "linux/amd64": [
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "sha256:2222222222222222222222222222222222222222222222222222222222222222",
            ]
        }
    }

    image_digest_map = {
        "123456789012.dkr.ecr.us-east-1.amazonaws.com/app:latest": "sha256:aaaa000000000000000000000000000000000000000000000000000000000001"
    }

    # Only first layer has history
    history_by_diff_id = {
        "sha256:1111111111111111111111111111111111111111111111111111111111111111": "/bin/sh -c #(nop) ADD file:abc123 in /",
    }

    layers, memberships = transform_ecr_image_layers(
        image_layers_data,
        image_digest_map,
        history_by_diff_id,
    )

    # Should have 2 layers
    assert len(layers) == 2

    # Find each layer
    layer1 = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    )
    layer2 = next(
        layer
        for layer in layers
        if layer["diff_id"]
        == "sha256:2222222222222222222222222222222222222222222222222222222222222222"
    )

    # First layer should have history
    assert "history" in layer1
    assert layer1["history"] == "/bin/sh -c #(nop) ADD file:abc123 in /"

    # Second layer should NOT have history field (not in map)
    assert "history" not in layer2


@pytest.mark.parametrize(
    "workflow_ref,expected_path",
    [
        # Standard GitHub workflow ref
        (
            "subimagesec/subimage/.github/workflows/docker-push-subimage.yaml@refs/pull/1042/merge",
            ".github/workflows/docker-push-subimage.yaml",
        ),
        # Workflow ref with refs/heads/main
        (
            "owner/repo/.github/workflows/build.yaml@refs/heads/main",
            ".github/workflows/build.yaml",
        ),
        # Workflow ref with tag
        (
            "myorg/myrepo/.github/workflows/release.yml@refs/tags/v1.0.0",
            ".github/workflows/release.yml",
        ),
        # Nested workflow path
        (
            "org/repo/ci/workflows/test.yaml@refs/heads/develop",
            "ci/workflows/test.yaml",
        ),
        # Empty string
        ("", None),
        # None value
        (None, None),
        # No @ suffix (edge case)
        (
            "owner/repo/.github/workflows/build.yaml",
            ".github/workflows/build.yaml",
        ),
    ],
)
def testextract_workflow_path_from_ref(workflow_ref, expected_path):
    """Test extracting workflow path from GitHub workflow ref."""
    assert extract_workflow_path_from_ref(workflow_ref) == expected_path


def _credential_error(error_code: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": error_code, "Message": "Synthetic credential error"}},
        "GetDownloadUrlForLayer",
    )


def _stub_sync_dependencies(mocker, sessions_seen: list) -> None:
    """
    Neutralize everything sync() touches around the credential-retry loop so the tests
    only exercise that loop.
    """
    mocker.patch.object(
        ecr_layers,
        "get_complete_layer_digests",
        return_value=set(),
    )
    mocker.patch.object(
        ecr_layers,
        "partition_layer_fetches",
        side_effect=lambda images, complete, digest_key: (images, []),
    )
    mocker.patch.object(ecr_layers, "refresh_layer_closures")
    mocker.patch.object(
        ecr_layers,
        "transform_ecr_image_layers",
        return_value=([], []),
    )
    mocker.patch.object(ecr_layers, "load_ecr_image_layers")
    mocker.patch.object(ecr_layers, "load_ecr_image_layer_memberships")
    mocker.patch.object(ecr_layers, "cleanup")

    class _FakeClientContext:
        def __init__(self, session):
            sessions_seen.append(session)

        async def __aenter__(self):
            return AsyncMock()

        async def __aexit__(self, *_args):
            return False

    mocker.patch.object(
        ecr_layers,
        "create_aiobotocore_client",
        side_effect=lambda session, _service, **_kwargs: _FakeClientContext(session),
    )


def _neo4j_session_with_one_image() -> MagicMock:
    neo4j_session = MagicMock()
    neo4j_session.execute_read.return_value = [
        {
            "digest": "sha256:aaa",
            "uri": "1234.dkr.ecr.us-east-1.amazonaws.com/repo@sha256:aaa",
            "repo_uri": "1234.dkr.ecr.us-east-1.amazonaws.com/repo",
            "type": "image",
        }
    ]
    return neo4j_session


def _run_sync(neo4j_session, session_factory=None, initial_session="session-0"):
    ecr_layers.sync(
        neo4j_session,
        initial_session,
        ["us-east-1"],
        "1234",
        123456789,
        {"UPDATE_TAG": 123456789, "AWS_ID": "1234"},
        aiobotocore_session_factory=session_factory,
    )


@pytest.mark.parametrize(
    "error_code",
    [
        "ExpiredToken",
        "ExpiredTokenException",
        "InvalidClientTokenId",
        "RequestExpired",
    ],
)
def test_sync_retries_with_fresh_session_on_credential_error(mocker, error_code):
    sessions_seen: list = []
    _stub_sync_dependencies(mocker, sessions_seen)
    fetch_mock = mocker.patch.object(
        ecr_layers,
        "fetch_image_layers_async",
        side_effect=[
            _credential_error(error_code),
            ({}, {}, {}, {}, True, set()),
        ],
    )
    factory = MagicMock(return_value="session-refreshed")

    _run_sync(_neo4j_session_with_one_image(), session_factory=factory)

    assert fetch_mock.call_count == 2
    factory.assert_called_once_with()
    assert sessions_seen == ["session-0", "session-refreshed"]
    # The region completed, so cleanup is allowed to delete stale layers.
    assert ecr_layers.cleanup.call_args.kwargs["fetch_complete"] is True


def test_sync_raises_when_credential_retry_budget_is_exhausted(mocker):
    sessions_seen: list = []
    _stub_sync_dependencies(mocker, sessions_seen)
    fetch_mock = mocker.patch.object(
        ecr_layers,
        "fetch_image_layers_async",
        side_effect=[
            _credential_error("ExpiredTokenException"),
            _credential_error("ExpiredTokenException"),
        ],
    )
    factory = MagicMock(return_value="session-refreshed")

    with pytest.raises(ClientError) as excinfo:
        _run_sync(_neo4j_session_with_one_image(), session_factory=factory)

    assert excinfo.value.response["Error"]["Code"] == "ExpiredTokenException"
    assert fetch_mock.call_count == 2
    factory.assert_called_once_with()
    ecr_layers.cleanup.assert_not_called()


def test_sync_raises_credential_error_when_no_session_factory(mocker):
    sessions_seen: list = []
    _stub_sync_dependencies(mocker, sessions_seen)
    fetch_mock = mocker.patch.object(
        ecr_layers,
        "fetch_image_layers_async",
        side_effect=_credential_error("ExpiredTokenException"),
    )

    with pytest.raises(ClientError) as excinfo:
        _run_sync(_neo4j_session_with_one_image(), session_factory=None)

    assert excinfo.value.response["Error"]["Code"] == "ExpiredTokenException"
    assert fetch_mock.call_count == 1
    ecr_layers.cleanup.assert_not_called()


def test_sync_does_not_retry_non_credential_client_error(mocker):
    sessions_seen: list = []
    _stub_sync_dependencies(mocker, sessions_seen)
    fetch_mock = mocker.patch.object(
        ecr_layers,
        "fetch_image_layers_async",
        side_effect=_credential_error("AccessDeniedException"),
    )
    factory = MagicMock(return_value="session-refreshed")

    with pytest.raises(ClientError) as excinfo:
        _run_sync(_neo4j_session_with_one_image(), session_factory=factory)

    assert excinfo.value.response["Error"]["Code"] == "AccessDeniedException"
    assert fetch_mock.call_count == 1
    factory.assert_not_called()


def test_label_provenance_backfill_candidates_reads_each_stale_digest_once():
    source = "https://github.com/exampleorg/app"
    skipped_images = [
        {"imageDigest": "sha256:unread", "repo_uri": "r.example/app-a"},
        {"imageDigest": "sha256:unread", "repo_uri": "r.example/app-b"},
        {"imageDigest": "sha256:source-read-at-v1", "repo_uri": "r.example/app"},
        {"imageDigest": "sha256:no-source-read-at-v1", "repo_uri": "r.example/app"},
        {"imageDigest": "sha256:has-source-path", "repo_uri": "r.example/app"},
        {"imageDigest": "sha256:already-read", "repo_uri": "r.example/app"},
        {"imageDigest": "sha256:index", "repo_uri": "r.example/app"},
    ]
    existing_properties = {
        "sha256:unread": {"type": "image"},
        "sha256:source-read-at-v1": {
            "type": "image",
            "source_uri": source,
            "label_provenance_version": 1,
        },
        "sha256:no-source-read-at-v1": {
            "type": "image",
            "label_provenance_version": 1,
        },
        "sha256:has-source-path": {
            "type": "image",
            "source_uri": source,
            "source_path_uri": f"{source}/tree/main/services/api",
            "label_provenance_version": 1,
        },
        "sha256:already-read": {
            "type": "image",
            "source_uri": source,
            "label_provenance_version": ecr_layers.LABEL_PROVENANCE_VERSION,
        },
        "sha256:index": {"type": "manifest_list"},
    }

    candidates = ecr_layers._label_provenance_backfill_candidates(
        skipped_images,
        existing_properties,
    )

    assert candidates == [
        {"imageDigest": "sha256:unread", "repo_uri": "r.example/app-a"},
        {"imageDigest": "sha256:source-read-at-v1", "repo_uri": "r.example/app"},
    ]


def test_diff_ids_for_manifest_reads_null_history_entry_as_unknown(monkeypatch):
    monkeypatch.setattr(
        ecr_layers,
        "get_blob_json_via_presigned",
        AsyncMock(
            return_value={
                "rootfs": {"diff_ids": ["sha256:base", "sha256:app"]},
                "history": [None, {"created_by": "COPY app /app"}],
            },
        ),
    )

    diff_ids, history_by_diff_id, _ = asyncio.run(
        ecr_layers._diff_ids_for_manifest(
            MagicMock(),
            "repo",
            {"config": {"digest": "sha256:config"}},
            MagicMock(),
            "linux/amd64",
        ),
    )

    assert diff_ids == {"linux/amd64": ["sha256:base", "sha256:app"]}
    assert history_by_diff_id == {"sha256:app": "COPY app /app"}
