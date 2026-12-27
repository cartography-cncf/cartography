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
    # The amd64 config labels its source; a stale manifest annotation must not
    # override the label.
    API_AMD64: {
        **_image_manifest(API_AMD64_CONFIG, [BASE_LAYER, APP_AMD64_LAYER]),
        "annotations": {"org.opencontainers.image.revision": "0000000"},
    },
    # The arm64 config has no labels. Its source is only in the manifest
    # annotations, in the git build-context form Docker official images use.
    API_ARM64: {
        **_image_manifest(API_ARM64_CONFIG, [BASE_LAYER, APP_ARM64_LAYER]),
        "annotations": {
            "org.opencontainers.image.base.name": "scratch",
            "org.opencontainers.image.revision": "9b1e7a3",
            "org.opencontainers.image.source": "https://github.com/example/api.git#9b1e7a3:arm64",
            "org.opencontainers.image.version": "1.0.0",
        },
    },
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


# The linux/arm64 manifest of alpine:3.20 exactly as `registry:2` served it. Its
# digest is the SHA-256 of these bytes, so a registry that omits
# Docker-Content-Digest still yields the published digest.
ALPINE_ARM64_PUBLISHED_DIGEST = (
    "sha256:45e09956dc667c5eff3583c9d94830261fb1ca0be10a0a7db36266edf5de9e1d"
)
ALPINE_ARM64_MANIFEST_BYTES = (
    b"{\n"
    b'  "schemaVersion": 2,\n'
    b'  "mediaType": "application/vnd.oci.image.manifest.v1+json",\n'
    b'  "config": {\n'
    b'    "mediaType": "application/vnd.oci.image.config.v1+json",\n'
    b'    "digest": "sha256:ab3fe4defd29ba6231229a4d41440ac8bde8218e85870e53876277faa24b35c4",\n'
    b'    "size": 628\n'
    b"  },\n"
    b'  "layers": [\n'
    b"    {\n"
    b'      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",\n'
    b'      "digest": "sha256:3f26bc2dec0b515f1c2818f6e13a8f1da1f88179a008445d4e587233386bff78",\n'
    b'      "size": 4092319\n'
    b"    }\n"
    b"  ],\n"
    b'  "annotations": {\n'
    b'    "com.docker.official-images.bashbrew.arch": "arm64v8",\n'
    b'    "org.opencontainers.image.base.name": "scratch",\n'
    b'    "org.opencontainers.image.created": "2026-04-16T23:53:21Z",\n'
    b'    "org.opencontainers.image.revision": "0db70ae354ee747109ce0b9a0cfbcd3c907bc822",\n'
    b'    "org.opencontainers.image.source": "https://github.com/alpinelinux/docker-alpine.git#0db70ae354ee747109ce0b9a0cfbcd3c907bc822:aarch64",\n'
    b'    "org.opencontainers.image.url": "https://hub.docker.com/_/alpine",\n'
    b'    "org.opencontainers.image.version": "3.20.10"\n'
    b"  }\n"
    b"}"
)
