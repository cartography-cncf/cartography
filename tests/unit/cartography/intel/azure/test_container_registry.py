from unittest.mock import MagicMock

import responses

from cartography.intel.azure.container_registry import get_repositories
from cartography.intel.azure.util.credentials import Credentials

REGISTRY = "https://myregistry.azurecr.io"
MANIFEST_LIST_DIGEST = "sha256:" + "a" * 64
AMD64_DIGEST = "sha256:" + "1" * 64


@responses.activate
def test_get_repositories_keeps_manifest_list_references():
    responses.get(f"{REGISTRY}/acr/v1/_catalog", json={"repositories": ["team/app"]})
    responses.get(
        f"{REGISTRY}/acr/v1/team%2Fapp/_manifests",
        json={
            "registry": "myregistry.azurecr.io",
            "imageName": "team/app",
            "manifests": [
                {
                    "digest": MANIFEST_LIST_DIGEST,
                    "imageSize": 1024,
                    "references": [
                        {
                            "digest": AMD64_DIGEST,
                            "architecture": "amd64",
                            "os": "linux",
                        },
                    ],
                    "tags": ["latest"],
                },
                {
                    "digest": AMD64_DIGEST,
                    "imageSize": 2048,
                    "architecture": "amd64",
                    "os": "linux",
                },
            ],
        },
    )

    repositories = get_repositories(Credentials(MagicMock()), "myregistry.azurecr.io")

    assert repositories == [
        {
            "name": "team/app",
            "manifests": [
                {
                    "digest": MANIFEST_LIST_DIGEST,
                    "size": 1024,
                    "related_artifacts": [
                        {
                            "digest": AMD64_DIGEST,
                            "architecture": "amd64",
                            "operating_system": "linux",
                        },
                    ],
                    "tags": ["latest"],
                },
                {
                    "digest": AMD64_DIGEST,
                    "size": 2048,
                    "architecture": "amd64",
                    "operating_system": "linux",
                },
            ],
        },
    ]


@responses.activate
def test_get_repositories_returns_none_when_registry_refuses_access():
    responses.get(
        f"{REGISTRY}/acr/v1/_catalog",
        status=403,
        json={"errors": [{"code": "DENIED", "message": "requested access denied"}]},
    )

    assert get_repositories(Credentials(MagicMock()), "myregistry.azurecr.io") is None
