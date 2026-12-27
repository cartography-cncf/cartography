import pytest
import requests

from cartography.intel.oci_registry.client import OCIRegistryClient
from tests.data.oci_registry.registry import ALPINE_ARM64_MANIFEST_BYTES
from tests.data.oci_registry.registry import ALPINE_ARM64_PUBLISHED_DIGEST
from tests.data.oci_registry.registry import MANIFESTS
from tests.data.oci_registry.registry import REPOSITORIES
from tests.integration.cartography.intel.oci_registry.fake_registry import FakeRegistry
from tests.integration.cartography.intel.oci_registry.fake_registry import PASSWORD
from tests.integration.cartography.intel.oci_registry.fake_registry import (
    RegistryBehavior,
)
from tests.integration.cartography.intel.oci_registry.fake_registry import (
    RegistryContent,
)
from tests.integration.cartography.intel.oci_registry.fake_registry import USERNAME


def test_digest_comes_from_the_served_bytes_when_the_registry_rejects_head_and_omits_the_header():
    # Arrange
    content = RegistryContent(
        repositories={"base/alpine": {"3.20": ALPINE_ARM64_PUBLISHED_DIGEST}},
        manifests={ALPINE_ARM64_PUBLISHED_DIGEST: ALPINE_ARM64_MANIFEST_BYTES},
    )
    behavior = RegistryBehavior(head_allowed=False, sends_digest_header=False)

    # Act
    with FakeRegistry(content, behavior) as registry:
        digest = OCIRegistryClient(
            registry.url,
            USERNAME,
            PASSWORD,
        ).get_manifest_digest("base/alpine", "3.20")

    # Assert
    assert digest == (
        "sha256:45e09956dc667c5eff3583c9d94830261fb1ca0be10a0a7db36266edf5de9e1d"
    )


def test_pagination_link_to_another_origin_is_refused():
    # Arrange
    content = RegistryContent(REPOSITORIES, MANIFESTS)
    behavior = RegistryBehavior(page_size=1, next_link_origin="http://evil.example")

    # Act and assert
    with FakeRegistry(content, behavior) as registry:
        client = OCIRegistryClient(registry.url, USERNAME, PASSWORD)
        with pytest.raises(ValueError, match="another origin"):
            list(client.list_repositories())


def test_wrong_password_fails_the_sync_instead_of_reading_nothing():
    # Arrange
    content = RegistryContent(REPOSITORIES, MANIFESTS)

    # Act and assert
    with FakeRegistry(content) as registry:
        client = OCIRegistryClient(registry.url, USERNAME, "wrong-password")
        with pytest.raises(requests.HTTPError, match="401"):
            list(client.list_repositories())


def test_url_with_credentials_is_rejected():
    # Act and assert
    with pytest.raises(ValueError, match="must not contain credentials"):
        OCIRegistryClient("https://robot:secret@registry.example.com")
