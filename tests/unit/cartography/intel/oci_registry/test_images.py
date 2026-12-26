from copy import deepcopy
from unittest.mock import Mock

import pytest
from requests import HTTPError

from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.intel.oci_registry.images import get_manifests
from tests.data.oci_registry.registry import ALPINE
from tests.data.oci_registry.registry import API_AMD64
from tests.data.oci_registry.registry import API_AMD64_CONFIG
from tests.data.oci_registry.registry import BLOBS
from tests.data.oci_registry.registry import MANIFESTS


def test_failed_repository_does_not_claim_digests_read_before_the_error():
    # Arrange
    client = Mock(spec=OCIRegistryClient)
    client.get_manifest.side_effect = lambda _, digest: {
        **deepcopy(MANIFESTS[digest]),
        "_digest": digest,
    }
    client.get_blob.side_effect = [
        BLOBS[API_AMD64_CONFIG],
        HTTPError("config could not be read"),
        BLOBS[API_AMD64_CONFIG],
    ]
    seen: set[str] = set()
    observed: set[str] = set()

    # Act and assert
    with pytest.raises(HTTPError):
        get_manifests(
            client, "team/partial", [API_AMD64, ALPINE], set(), seen, observed
        )
    assert seen == set()
    assert observed == set()

    manifests = get_manifests(
        client, "team/readable", [API_AMD64], set(), seen, observed
    )
    assert [manifest["_digest"] for manifest in manifests] == [API_AMD64]
    assert seen == {API_AMD64}
