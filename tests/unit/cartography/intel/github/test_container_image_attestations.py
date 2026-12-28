import base64
import json
from unittest.mock import patch

import cramjam
import pytest
import requests

import cartography.intel.github.container_image_attestations as attestations_module
from cartography.intel.github.container_image_attestations import _extract_provenance

REPO_URL = "https://github.com/simpsoncorp/sample_repo"


def _statement(workflow_repository: str | None, dependency_uri: str | None) -> dict:
    external = {}
    if workflow_repository:
        external["workflow"] = {"repository": workflow_repository}
    dependencies = [{"uri": dependency_uri}] if dependency_uri else []
    return {
        "predicate": {
            "buildDefinition": {
                "externalParameters": external,
                "resolvedDependencies": dependencies,
            },
        },
    }


@pytest.mark.parametrize(
    "workflow_repository, dependency_uri, expected",
    [
        (REPO_URL, None, REPO_URL),
        (f"{REPO_URL}.git", None, REPO_URL),
        (None, f"git+{REPO_URL}@refs/heads/main", REPO_URL),
        (None, f"git+{REPO_URL}.git@refs/tags/v1.2.3", REPO_URL),
        (None, f"git+{REPO_URL}", REPO_URL),
        (
            None,
            "git+ssh://git@github.com/simpsoncorp/sample_repo.git@refs/heads/main",
            REPO_URL,
        ),
        (None, "pkg:docker/library/python@3.12", "pkg:docker/library/python@3.12"),
        (None, None, None),
    ],
)
def test_extract_provenance_normalizes_source_uri(
    workflow_repository, dependency_uri, expected
):
    provenance = _extract_provenance(_statement(workflow_repository, dependency_uri))
    assert provenance["source_uri"] == expected


def _attestation_served_by_url() -> dict:
    return {"bundle": None, "bundle_url": "https://storage.example/bundle.json.sn"}


def _bundle_response(content: bytes, status: int = 200) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = content
    return response


@patch.object(attestations_module, "fetch_all_rest_api_pages")
@patch("requests.get")
def test_bundle_url_attestation_yields_provenance(mock_get, mock_pages):
    statement = _statement(REPO_URL, None)
    payload = base64.b64encode(json.dumps(statement).encode()).decode()
    bundle = {"dsseEnvelope": {"payload": payload}}
    mock_get.return_value = _bundle_response(
        bytes(cramjam.snappy.compress_raw(json.dumps(bundle).encode())),
    )
    mock_pages.return_value = [_attestation_served_by_url()]

    fetched = attestations_module.get_attestations_for_digest(
        "token", "https://api.github.com/graphql", "simpsoncorp", "sha256:abc"
    )
    rows, provenance = attestations_module.transform_attestations(
        "simpsoncorp", {"sha256:abc": fetched}
    )

    assert "headers" not in mock_get.call_args.kwargs
    assert [row["source_uri"] for row in rows] == [REPO_URL]
    assert [row["source_uri"] for row in provenance] == [REPO_URL]


@pytest.mark.parametrize(
    "response",
    [
        _bundle_response(b"", status=403),
        _bundle_response(b"not snappy"),
        _bundle_response(bytes(cramjam.snappy.compress_raw(b"not json"))),
        _bundle_response(
            bytes(cramjam.snappy.compress_raw(b'{"dsseEnvelope": "not a dict"}')),
        ),
    ],
)
@patch.object(attestations_module, "fetch_all_rest_api_pages")
@patch("requests.get")
def test_unreadable_bundle_url_is_skipped(mock_get, mock_pages, response):
    mock_get.return_value = response
    mock_pages.return_value = [_attestation_served_by_url()]

    fetched = attestations_module.get_attestations_for_digest(
        "token", "https://api.github.com/graphql", "simpsoncorp", "sha256:abc"
    )

    assert attestations_module.transform_attestations(
        "simpsoncorp", {"sha256:abc": fetched}
    ) == ([], [])


@pytest.mark.parametrize(
    "response, cleaned_up",
    [
        (_bundle_response(b"", status=503), False),
        (
            _bundle_response(
                bytes(cramjam.snappy.compress_raw(b'{"dsseEnvelope": {}}')),
            ),
            True,
        ),
    ],
)
@patch.object(attestations_module, "cleanup_attestations")
@patch.object(attestations_module, "load_attestations")
@patch.object(attestations_module, "get_ghcr_enriched_attestations", return_value=[])
@patch.object(attestations_module, "fetch_all_rest_api_pages")
@patch("requests.get")
def test_failed_bundle_download_skips_cleanup(
    mock_get, mock_pages, mock_enriched, mock_load, mock_cleanup, response, cleaned_up
):
    mock_get.return_value = response
    mock_pages.return_value = [_attestation_served_by_url()]

    attestations_module.sync_container_image_attestations(
        None,
        "token",
        "https://api.github.com/graphql",
        "simpsoncorp",
        [],
        1,
        {"UPDATE_TAG": 1},
        additional_observed_digests={"sha256:abc"},
    )

    assert mock_cleanup.called is cleaned_up
