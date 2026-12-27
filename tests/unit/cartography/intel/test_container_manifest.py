import pytest

from cartography.intel.container_manifest import ARTIFACT
from cartography.intel.container_manifest import ATTESTATION
from cartography.intel.container_manifest import classify_index_entry
from cartography.intel.container_manifest import classify_manifest
from cartography.intel.container_manifest import classify_manifest_document
from cartography.intel.container_manifest import IMAGE
from cartography.intel.container_manifest import MANIFEST_LIST
from cartography.intel.container_manifest import ManifestKind

SUBJECT = "sha256:" + "a" * 64
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
OCI_CONFIG = "application/vnd.oci.image.config.v1+json"


def _manifest(config, *layers, **extra):
    return {
        "mediaType": OCI_MANIFEST,
        "config": {"mediaType": config},
        "layers": [{"mediaType": layer} for layer in layers],
        **extra,
    }


@pytest.mark.parametrize(
    ("manifest", "tags", "expected"),
    [
        pytest.param(
            {
                "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
                "config": {
                    "mediaType": "application/vnd.docker.container.image.v1+json"
                },
                "layers": [
                    {"mediaType": "application/vnd.docker.image.rootfs.diff.tar.gzip"}
                ],
            },
            [],
            ManifestKind(IMAGE),
            id="docker-image",
        ),
        pytest.param(
            _manifest(OCI_CONFIG, "application/vnd.oci.image.layer.v1.tar+zstd"),
            [],
            ManifestKind(IMAGE),
            id="oci-image",
        ),
        pytest.param(
            {"mediaType": "application/vnd.oci.image.index.v1+json", "manifests": []},
            [],
            ManifestKind(MANIFEST_LIST),
            id="index",
        ),
        pytest.param(
            _manifest(OCI_CONFIG, "application/vnd.in-toto+json"),
            [],
            ManifestKind(ATTESTATION),
            id="buildkit-attestation",
        ),
        pytest.param(
            _manifest(OCI_CONFIG, "application/vnd.dev.cosign.simplesigning.v1+json"),
            [f"sha256-{'a' * 64}.sig"],
            ManifestKind(ATTESTATION, SUBJECT),
            id="cosign-signature-tag",
        ),
        pytest.param(
            _manifest(
                "application/vnd.oci.empty.v1+json",
                "application/vnd.dev.sigstore.bundle.v0.3+json",
                artifactType="application/vnd.dev.sigstore.bundle.v0.3+json",
                subject={"digest": SUBJECT},
            ),
            [],
            ManifestKind(ATTESTATION, SUBJECT),
            id="sigstore-bundle-referrer",
        ),
        pytest.param(
            _manifest(
                "application/vnd.oci.empty.v1+json",
                "application/spdx+json",
                artifactType="application/spdx+json",
                subject={"digest": SUBJECT},
            ),
            [],
            ManifestKind(ATTESTATION, SUBJECT),
            id="sbom-referrer",
        ),
        pytest.param(
            _manifest(
                "application/vnd.cncf.helm.config.v1+json",
                "application/vnd.cncf.helm.chart.content.v1.tar+gzip",
            ),
            [],
            ManifestKind(ARTIFACT),
            id="helm-chart",
        ),
        pytest.param(
            _manifest(
                "application/vnd.buildkit.cacheconfig.v0",
                "application/vnd.oci.image.layer.v1.tar+gzip",
            ),
            [],
            ManifestKind(ARTIFACT),
            id="buildkit-cache",
        ),
        pytest.param(
            _manifest(
                OCI_CONFIG,
                "application/vnd.wasm.content.layer.v1+wasm",
            ),
            [],
            ManifestKind(ARTIFACT),
            id="wasm-layer",
        ),
    ],
)
def test_classify_manifest_document(manifest, tags, expected):
    assert classify_manifest_document(manifest, tags) == expected


@pytest.mark.parametrize(
    ("artifact_type", "expected"),
    [
        pytest.param(None, IMAGE, id="unknown"),
        pytest.param(OCI_CONFIG, IMAGE, id="image-config"),
        pytest.param("application/vnd.cncf.helm.config.v1+json", ARTIFACT, id="helm"),
    ],
)
def test_classify_manifest_with_only_an_artifact_type(artifact_type, expected):
    # ECR and Artifact Registry list a manifest without its config or layers.
    assert classify_manifest(artifact_type=artifact_type).type == expected


@pytest.mark.parametrize(
    ("descriptor", "expected"),
    [
        pytest.param(
            {
                "mediaType": OCI_MANIFEST,
                "platform": {"architecture": "unknown", "os": "unknown"},
                "annotations": {
                    "vnd.docker.reference.type": "attestation-manifest",
                    "vnd.docker.reference.digest": SUBJECT,
                },
            },
            ManifestKind(ATTESTATION, SUBJECT),
            id="buildkit-attestation",
        ),
        pytest.param(
            {
                "mediaType": OCI_MANIFEST,
                "platform": {"architecture": "unknown", "os": "unknown"},
            },
            ManifestKind(ATTESTATION),
            id="unknown-platform-without-annotations",
        ),
        pytest.param(
            {
                "mediaType": OCI_MANIFEST,
                "platform": {"architecture": "arm64", "os": "linux"},
            },
            ManifestKind(IMAGE),
            id="platform-image",
        ),
    ],
)
def test_classify_index_entry(descriptor, expected):
    assert classify_index_entry(descriptor) == expected
