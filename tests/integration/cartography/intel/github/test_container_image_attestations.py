import base64
import json
from unittest.mock import patch

import requests

import cartography.intel.github.container_image_attestations as attestations_module
from tests.integration.util import check_nodes

TEST_ORG = "simpsoncorp"
ORG_URL = f"https://github.com/{TEST_ORG}"
API_URL = "https://api.github.com/graphql"
DIGEST_KEPT = "sha256:" + "a" * 64
DIGEST_GONE = "sha256:" + "b" * 64


def _inline_attestation(repo: str) -> dict:
    statement = {
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "externalParameters": {"workflow": {"repository": repo}},
            },
        },
    }
    payload = base64.b64encode(json.dumps(statement).encode()).decode()
    return {"id": 1, "bundle": {"dsseEnvelope": {"payload": payload}}}


def _sync(neo4j_session, update_tag: int) -> None:
    attestations_module.sync_container_image_attestations(
        neo4j_session,
        "token",
        API_URL,
        TEST_ORG,
        [],
        update_tag,
        {"UPDATE_TAG": update_tag},
        additional_observed_digests={DIGEST_KEPT, DIGEST_GONE},
    )


@patch("requests.get")
@patch.object(attestations_module, "fetch_all_rest_api_pages")
def test_failed_bundle_download_keeps_only_that_digest(
    mock_pages, mock_get, neo4j_session
):
    # Arrange
    neo4j_session.run("MERGE (:GitHubOrganization {id: $id})", id=ORG_URL)
    mock_pages.return_value = [_inline_attestation(f"{ORG_URL}/api")]
    _sync(neo4j_session, 1)

    # Act: the first digest's bundle download fails, the second has no attestation.
    failed = requests.Response()
    failed.status_code = 503
    mock_get.return_value = failed
    mock_pages.return_value = None
    mock_pages.side_effect = lambda token, base, endpoint, result_key: (
        [{"id": 1, "bundle_url": "https://storage.example/bundle"}]
        if DIGEST_KEPT[-8:] in endpoint
        else []
    )
    _sync(neo4j_session, 2)

    # Assert
    assert check_nodes(
        neo4j_session,
        "GitHubContainerImageAttestation",
        ["attests_digest", "lastupdated"],
    ) == {(DIGEST_KEPT, 2)}
