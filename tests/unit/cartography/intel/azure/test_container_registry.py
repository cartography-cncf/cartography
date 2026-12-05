import json
from unittest.mock import MagicMock
from unittest.mock import patch
from urllib.parse import quote

import pytest
import responses
from azure.core.exceptions import HttpResponseError

from cartography.intel.azure.container_registry import ARM_TOKEN_AUDIENCE
from cartography.intel.azure.container_registry import get_registries
from cartography.intel.azure.container_registry import get_repositories
from cartography.intel.azure.util.credentials import Credentials
from tests.data.azure.container_registry import MOCK_INDEX_MANIFEST
from tests.data.azure.container_registry import MOCK_MANIFEST_LISTING

REGISTRY = "myregistry.azurecr.io"
INDEX_DIGEST = "sha256:456a1150aa41340a14c7be1342deda2cde9e6e7df9fde6b8a69de0ae04f92fad"


@responses.activate
def test_get_repositories_reads_each_manifest_list_once_and_reports_refusals():
    responses.get(
        f"https://{REGISTRY}/acr/v1/_catalog",
        json={"repositories": ["aci-helloworld", "locked/app"]},
    )
    responses.get(
        f"https://{REGISTRY}/acr/v1/locked%2Fapp/_manifests",
        status=403,
        json={"errors": [{"code": "DENIED", "message": "requested access denied"}]},
    )
    responses.get(
        f"https://{REGISTRY}/acr/v1/aci-helloworld/_manifests",
        json=MOCK_MANIFEST_LISTING,
    )
    index = responses.get(
        f"https://{REGISTRY}/v2/aci-helloworld/manifests/{quote(INDEX_DIGEST)}",
        body=MOCK_INDEX_MANIFEST,
        headers={
            "Content-Type": "application/vnd.oci.image.index.v1+json",
            "Docker-Content-Digest": INDEX_DIGEST,
            "Content-Length": str(len(MOCK_INDEX_MANIFEST)),
        },
    )

    repositories, complete = get_repositories(
        Credentials(MagicMock()), REGISTRY, ARM_TOKEN_AUDIENCE
    )

    # The refused repository may still exist, so the read is not complete.
    assert complete is False
    assert [repository["name"] for repository in repositories] == ["aci-helloworld"]
    manifests = {m["digest"]: m for m in repositories[0]["manifests"]}
    assert manifests[INDEX_DIGEST]["media_type"] == (
        "application/vnd.oci.image.index.v1+json"
    )
    assert manifests[INDEX_DIGEST]["manifest"] == json.loads(MOCK_INDEX_MANIFEST)
    # Manifests the listing reports a platform for, the attestation included,
    # are not read again.
    assert index.call_count == 1
    assert {
        digest: (manifest["architecture"], manifest["operating_system"])
        for digest, manifest in manifests.items()
        if digest != INDEX_DIGEST
    } == {
        "sha256:3af01ee2d97dd3ec875ea71d31616cac4ca8c75c1b282644b27d947da569fbd1": (
            "unknown",
            "unknown",
        ),
        "sha256:b9cec4d6b50c6bf25e3f7f93bdc1628e5dca972cf132d38ed8f5bc955bb179c3": (
            "amd64",
            "linux",
        ),
    }


@responses.activate
def test_get_repositories_returns_none_when_registry_refuses_access():
    responses.get(
        f"https://{REGISTRY}/acr/v1/_catalog",
        status=403,
        json={"errors": [{"code": "DENIED", "message": "requested access denied"}]},
    )

    assert (
        get_repositories(Credentials(MagicMock()), REGISTRY, ARM_TOKEN_AUDIENCE) is None
    )


def _management_client_raising(code: str) -> MagicMock:
    error = HttpResponseError(message=code)
    error.error = MagicMock(code=code)
    client = MagicMock()
    client.registries.list.side_effect = error
    return client


@pytest.mark.parametrize(
    "code", ["DisallowedProvider", "MissingSubscriptionRegistration"]
)
def test_get_registries_skips_unavailable_provider(code):
    with patch(
        "cartography.intel.azure.container_registry.ContainerRegistryManagementClient",
        return_value=_management_client_raising(code),
    ):
        assert get_registries(MagicMock(), "subscription-id") is None


def test_get_registries_reraises_unexpected_error():
    with patch(
        "cartography.intel.azure.container_registry.ContainerRegistryManagementClient",
        return_value=_management_client_raising("AuthorizationFailed"),
    ):
        with pytest.raises(HttpResponseError):
            get_registries(MagicMock(), "subscription-id")
