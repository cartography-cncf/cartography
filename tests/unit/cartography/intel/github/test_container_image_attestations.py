import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

import cartography.intel.github.container_image_attestations as attestations_module
from cartography.intel.github.container_image_attestations import _extract_provenance
from cartography.intel.github.container_image_attestations import _snappy_decompress

REPO_URL = "https://github.com/simpsoncorp/sample_repo"
# The SLSA provenance bundle GitHub served for gh_2.108.0_linux_amd64.tar.gz
# from cli/cli, with its SHA-256 after decoding by the reference decoder,
# cramjam 2.15.1.
REAL_BUNDLE = Path("tests/data/github/attestation_bundle.json.sn").read_bytes()
REAL_BUNDLE_SHA256 = "9aad07b8a2fcd6cd69b72da8a24446ba1cb8648fdcb7b251b1ea096273b1ca00"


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


def _literal(raw: bytes) -> bytes:
    """Encode fewer than 60 bytes as one raw Snappy literal."""
    return bytes([len(raw), (len(raw) - 1) << 2]) + raw


TEXT_300 = bytes(range(256)) + b"x" * 44
TEXT_65540 = bytes(range(256)) * 256 + b"abcd"


@pytest.mark.parametrize(
    "data, expected",
    [
        # No elements, with the shortest and the longest length header.
        pytest.param(b"\x00", b"", id="empty"),
        pytest.param(b"\x80\x80\x80\x80\x00", b"", id="empty 5-byte header"),
        # Literal with its length in the tag.
        pytest.param(b"\x05\x10hello", b"hello", id="literal"),
        # Literals with their length in 1 to 4 extra bytes. The 300-byte case
        # also has a 2-byte length header.
        pytest.param(
            b"\x64\xf0\x63" + b"a" * 100, b"a" * 100, id="literal 1-byte length"
        ),
        pytest.param(
            b"\xac\x02\xf4\x2b\x01" + TEXT_300, TEXT_300, id="literal 2-byte length"
        ),
        pytest.param(b"\x01\xf8\x00\x00\x00x", b"x", id="literal 3-byte length"),
        pytest.param(b"\x01\xfc\x00\x00\x00\x00x", b"x", id="literal 4-byte length"),
        # Copies with 1-, 2-, and 4-byte offsets.
        pytest.param(b"\x08\x0cabcd\x01\x04", b"abcdabcd", id="copy 1-byte offset"),
        pytest.param(b"\x08\x0cabcd\x0e\x04\x00", b"abcdabcd", id="copy 2-byte offset"),
        pytest.param(
            b"\x08\x0cabcd\x0f\x04\x00\x00\x00", b"abcdabcd", id="copy 4-byte offset"
        ),
        # A 1-byte-offset copy of the longest length, 11, with offset bits in
        # the tag, reaching back to the first byte.
        pytest.param(
            b"\xb7\x02\xf4\x2b\x01" + TEXT_300 + b"\x3d\x2c",
            TEXT_300 + TEXT_300[:11],
            id="copy 1-byte offset max",
        ),
        # A 2-byte-offset copy of the longest length, 64.
        pytest.param(
            b"\xec\x02\xf4\x2b\x01" + TEXT_300 + b"\xfe\x2c\x01",
            TEXT_300 + TEXT_300[:64],
            id="copy 2-byte offset max",
        ),
        # Copies that overlap their own output.
        pytest.param(b"\x08\x00a\x0d\x01", b"a" * 8, id="overlap offset 1"),
        pytest.param(b"\x07\x04ab\x05\x02", b"abababa", id="overlap offset 2"),
        pytest.param(b"\x41\x00a\xfe\x01\x00", b"a" * 65, id="overlap length 65"),
        # Output over 64 KB, which real encoders split into blocks, with a
        # 4-byte-offset copy reaching back to the first byte.
        pytest.param(
            b"\x88\x80\x04\xf8\x03\x00\x01" + TEXT_65540 + b"\x0f\x04\x00\x01\x00",
            TEXT_65540 + TEXT_65540[:4],
            id="over 64 KB",
        ),
    ],
)
def test_snappy_decompress(data, expected):
    # Act and assert
    assert _snappy_decompress(data) == expected


def test_snappy_decompress_real_bundle():
    # Act and assert
    assert hashlib.sha256(_snappy_decompress(REAL_BUNDLE)).hexdigest() == (
        REAL_BUNDLE_SHA256
    )


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"", id="no header"),
        pytest.param(b"\x80", id="header ends early"),
        pytest.param(b"\x80\x80\x80\x80\x80\x00", id="header over 5 bytes"),
        pytest.param(b"\x81\x80\x80\x08", id="length over the cap"),
        pytest.param(b"\x64\xf0", id="literal length ends early"),
        pytest.param(b"\x05\x10hel", id="literal ends early"),
        pytest.param(b"\x08\x0cabcd\x0e\x04", id="copy offset ends early"),
        pytest.param(b"\x08\x0cabcd\x01\x00", id="copy offset is zero"),
        pytest.param(b"\x08\x0cabcd\x01\x05", id="copy offset before start"),
        pytest.param(b"\x04\x01\x01", id="copy before any output"),
        pytest.param(b"\x02\x10hello", id="output over header length"),
        pytest.param(b"\x06\x10hello", id="output under header length"),
    ],
)
def test_snappy_decompress_rejects_malformed_data(data):
    # Act and assert
    with pytest.raises(ValueError):
        _snappy_decompress(data)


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
    # Arrange
    mock_get.return_value = _bundle_response(REAL_BUNDLE)
    mock_pages.return_value = [_attestation_served_by_url()]

    # Act
    fetched = attestations_module.get_attestations_for_digest(
        "token", "https://api.github.com/graphql", "simpsoncorp", "sha256:abc"
    )
    rows, provenance = attestations_module.transform_attestations(
        "simpsoncorp", {"sha256:abc": fetched}
    )

    # Assert
    assert "headers" not in mock_get.call_args.kwargs
    assert [row["source_uri"] for row in rows] == ["https://github.com/cli/cli"]
    assert [row["source_uri"] for row in provenance] == ["https://github.com/cli/cli"]


@pytest.mark.parametrize(
    "response",
    [
        _bundle_response(b"", status=403),
        _bundle_response(b"not snappy"),
        _bundle_response(_literal(b"not json")),
        _bundle_response(_literal(b'{"dsseEnvelope": "not a dict"}')),
        # JSON nested too deeply for the parser.
        _bundle_response(b"\xc0\x9a\x0c\xf8\x3f\x0d\x03" + b"[" * 200_000),
    ],
)
@patch.object(attestations_module, "fetch_all_rest_api_pages")
@patch("requests.get")
def test_unreadable_bundle_url_is_skipped(mock_get, mock_pages, response):
    # Arrange
    mock_get.return_value = response
    mock_pages.return_value = [_attestation_served_by_url()]

    # Act
    fetched = attestations_module.get_attestations_for_digest(
        "token", "https://api.github.com/graphql", "simpsoncorp", "sha256:abc"
    )

    # Assert
    assert attestations_module.transform_attestations(
        "simpsoncorp", {"sha256:abc": fetched}
    ) == ([], [])


@pytest.mark.parametrize(
    "response, cleaned_up",
    [
        (_bundle_response(b"", status=503), False),
        (_bundle_response(_literal(b'{"dsseEnvelope": {}}')), True),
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
    # Arrange
    mock_get.return_value = response
    mock_pages.return_value = [_attestation_served_by_url()]

    # Act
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

    # Assert
    assert mock_cleanup.called is cleaned_up
