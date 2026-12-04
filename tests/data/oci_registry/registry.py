OCI_INDEX = "application/vnd.oci.image.index.v1+json"
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
OCI_CONFIG = "application/vnd.oci.image.config.v1+json"
OCI_LAYER = "application/vnd.oci.image.layer.v1.tar+gzip"
DOCKER_MANIFEST = "application/vnd.docker.distribution.manifest.v2+json"
DOCKER_CONFIG = "application/vnd.docker.container.image.v1+json"
DOCKER_LAYER = "application/vnd.docker.image.rootfs.diff.tar.gzip"


def _digest(character: str) -> str:
    return f"sha256:{character * 64}"


API_INDEX = _digest("1")
API_AMD64 = _digest("2")
API_ARM64 = _digest("3")
API_ATTESTATION = _digest("4")
ALPINE = _digest("5")
HELM_CHART = _digest("6")

API_AMD64_CONFIG = _digest("a")
API_ARM64_CONFIG = _digest("b")
ALPINE_CONFIG = _digest("c")
HELM_CONFIG = _digest("d")

BASE_DIFF_ID = _digest("e")
APP_AMD64_DIFF_ID = _digest("f")
APP_ARM64_DIFF_ID = _digest("0")
BASE_LAYER = "sha256:" + "e0" * 32
APP_AMD64_LAYER = "sha256:" + "f0" * 32
APP_ARM64_LAYER = "sha256:" + "01" * 32
HELM_LAYER = "sha256:" + "d0" * 32

COSIGN_SIGNATURE_TAG = f"sha256-{'1' * 64}.sig"

# Tag name to the digest each repository's tag points to.
REPOSITORIES = {
    "team/api": {
        "v1.0.0": API_INDEX,
        "latest": API_INDEX,
        COSIGN_SIGNATURE_TAG: _digest("9"),
    },
    "base/alpine": {"3.20": ALPINE},
    "charts/api": {"0.1.0": HELM_CHART},
}


def _image_manifest(
    config_digest: str,
    layers: list[str],
    media_type: str = OCI_MANIFEST,
    config_media_type: str = OCI_CONFIG,
    layer_media_type: str = OCI_LAYER,
) -> dict:
    return {
        "schemaVersion": 2,
        "mediaType": media_type,
        "config": {"mediaType": config_media_type, "digest": config_digest, "size": 1},
        "layers": [
            {"mediaType": layer_media_type, "digest": layer, "size": 1024}
            for layer in layers
        ],
    }


MANIFESTS = {
    API_INDEX: {
        "schemaVersion": 2,
        "mediaType": OCI_INDEX,
        "manifests": [
            {
                "mediaType": OCI_MANIFEST,
                "digest": API_AMD64,
                "size": 1,
                "platform": {"architecture": "amd64", "os": "linux"},
            },
            {
                "mediaType": OCI_MANIFEST,
                "digest": API_ARM64,
                "size": 1,
                "platform": {"architecture": "arm64", "os": "linux", "variant": "v8"},
            },
            {
                "mediaType": OCI_MANIFEST,
                "digest": API_ATTESTATION,
                "size": 1,
                "platform": {"architecture": "unknown", "os": "unknown"},
                "annotations": {
                    "vnd.docker.reference.type": "attestation-manifest",
                    "vnd.docker.reference.digest": API_AMD64,
                },
            },
        ],
    },
    API_AMD64: _image_manifest(API_AMD64_CONFIG, [BASE_LAYER, APP_AMD64_LAYER]),
    API_ARM64: _image_manifest(API_ARM64_CONFIG, [BASE_LAYER, APP_ARM64_LAYER]),
    ALPINE: _image_manifest(
        ALPINE_CONFIG,
        [BASE_LAYER],
        media_type=DOCKER_MANIFEST,
        config_media_type=DOCKER_CONFIG,
        layer_media_type=DOCKER_LAYER,
    ),
    HELM_CHART: _image_manifest(
        HELM_CONFIG,
        [HELM_LAYER],
        config_media_type="application/vnd.cncf.helm.config.v1+json",
        layer_media_type="application/vnd.cncf.helm.chart.content.v1.tar+gzip",
    ),
}


def _image_config(architecture: str, diff_ids: list[str], **extra: object) -> dict:
    return {
        "architecture": architecture,
        "os": "linux",
        "rootfs": {"type": "layers", "diff_ids": diff_ids},
        "history": [
            {"created_by": "ADD alpine-minirootfs.tar.gz /"},
            {"created_by": "ENV APP_ENV=production", "empty_layer": True},
            {"created_by": "COPY app /app"},
        ][: len(diff_ids) + 1],
        **extra,
    }


BLOBS = {
    API_AMD64_CONFIG: _image_config(
        "amd64",
        [BASE_DIFF_ID, APP_AMD64_DIFF_ID],
        config={
            "Labels": {
                "org.opencontainers.image.source": "https://github.com/example/api",
                "org.opencontainers.image.revision": "4f2c1d0",
            },
        },
    ),
    API_ARM64_CONFIG: _image_config(
        "arm64",
        [BASE_DIFF_ID, APP_ARM64_DIFF_ID],
        variant="v8",
    ),
    ALPINE_CONFIG: _image_config("amd64", [BASE_DIFF_ID]),
}
