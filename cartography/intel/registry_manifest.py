from __future__ import annotations

import re
from typing import Any
from typing import Iterable
from typing import NamedTuple

# What a registry manifest holds, as the image nodes of every registry record it
# in `type`. Only IMAGE gets the ontology Image label.
IMAGE = "image"
MANIFEST_LIST = "manifest_list"
ATTESTATION = "attestation"
ARTIFACT = "artifact"

MANIFEST_LIST_MEDIA_TYPES = frozenset(
    {
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.index.v1+json",
    }
)
IMAGE_CONFIG_MEDIA_TYPES = frozenset(
    {
        "application/vnd.docker.container.image.v1+json",
        "application/vnd.oci.image.config.v1+json",
    }
)
IMAGE_LAYER_MEDIA_TYPE_PREFIXES = (
    "application/vnd.oci.image.layer.",
    "application/vnd.docker.image.rootfs.",
)
IN_TOTO_MEDIA_TYPE = "application/vnd.in-toto+json"
# Signatures and attestations name their format in one of these media types:
# the artifact type, the config, or a layer.
ATTESTATION_MEDIA_TYPE_FRAGMENTS = (
    "attestation",
    "cosign",
    "dsse",
    "in-toto",
    "notary",
    "sigstore",
)

REFERENCE_TYPE_ANNOTATION = "vnd.docker.reference.type"
REFERENCE_DIGEST_ANNOTATION = "vnd.docker.reference.digest"
ATTESTATION_MANIFEST_REFERENCE_TYPE = "attestation-manifest"
UNKNOWN_PLATFORM = "unknown"

# Cosign can store a signature, attestation, or SBOM as an ordinary image whose
# tag names the digest it is for, so its media types don't set it apart.
COSIGN_TAG = re.compile(r"sha256-([0-9a-f]{64})\.(?:sig|att|sbom)")


class ManifestKind(NamedTuple):
    type: str
    attests_digest: str | None = None


def is_unknown_platform(platform: dict[str, Any] | None) -> bool:
    # BuildKit gives attestation manifests an unknown/unknown platform so
    # runtimes never pull them.
    platform = platform or {}
    return (
        platform.get("architecture") == UNKNOWN_PLATFORM
        and platform.get("os") == UNKNOWN_PLATFORM
    )


def _is_attestation_media_type(media_type: str) -> bool:
    return any(fragment in media_type for fragment in ATTESTATION_MEDIA_TYPE_FRAGMENTS)


def classify_manifest(
    *,
    media_type: str | None = None,
    artifact_type: str | None = None,
    config_media_type: str | None = None,
    layer_media_types: Iterable[str] | None = None,
    subject_digest: str | None = None,
    tags: Iterable[str] = (),
) -> ManifestKind:
    """
    Tell an image from the other things a registry stores in the same manifest
    format: manifest lists, signatures and attestations, and artifacts such as
    Helm charts or BuildKit caches. Registries report different subsets of these
    fields, so pass what is known. A field that is unknown never counts against
    an image: only positive evidence makes a manifest something else.
    """
    media_type = (media_type or "").lower()
    artifact_type = (artifact_type or "").lower()
    config_media_type = (config_media_type or "").lower()
    layer_media_types = [m.lower() for m in layer_media_types or [] if m]

    for tag in tags:
        if cosign_tag := COSIGN_TAG.fullmatch(tag or ""):
            return ManifestKind(ATTESTATION, f"sha256:{cosign_tag.group(1)}")

    if media_type in MANIFEST_LIST_MEDIA_TYPES and not artifact_type:
        return ManifestKind(MANIFEST_LIST)

    descriptor_media_types = [artifact_type, config_media_type, *layer_media_types]
    if any(_is_attestation_media_type(m) for m in descriptor_media_types if m):
        return ManifestKind(ATTESTATION, subject_digest)
    # A manifest with a subject describes another one (OCI 1.1 referrers), so
    # it is never an image to run.
    if subject_digest:
        return ManifestKind(ATTESTATION, subject_digest)

    # Some registries (ECR's artifactMediaType) report an image's config media
    # type where an artifact type would go.
    if artifact_type and artifact_type not in IMAGE_CONFIG_MEDIA_TYPES:
        return ManifestKind(ARTIFACT)
    if config_media_type and config_media_type not in IMAGE_CONFIG_MEDIA_TYPES:
        return ManifestKind(ARTIFACT)
    if any(
        not m.startswith(IMAGE_LAYER_MEDIA_TYPE_PREFIXES) for m in layer_media_types
    ):
        return ManifestKind(ARTIFACT)
    return ManifestKind(IMAGE)


def classify_manifest_document(
    manifest: dict[str, Any],
    tags: Iterable[str] = (),
) -> ManifestKind:
    """Classify a manifest fetched from a registry's Distribution API."""
    return classify_manifest(
        media_type=manifest.get("mediaType"),
        artifact_type=manifest.get("artifactType"),
        config_media_type=(manifest.get("config") or {}).get("mediaType"),
        layer_media_types=[
            layer.get("mediaType") for layer in manifest.get("layers") or []
        ],
        subject_digest=(manifest.get("subject") or {}).get("digest"),
        tags=tags,
    )


def classify_index_entry(descriptor: dict[str, Any]) -> ManifestKind:
    """
    Classify a manifest from its descriptor in a manifest list. Only the list's
    annotations say which image a BuildKit attestation is for.
    """
    annotations = descriptor.get("annotations") or {}
    if annotations.get(
        REFERENCE_TYPE_ANNOTATION
    ) == ATTESTATION_MANIFEST_REFERENCE_TYPE or is_unknown_platform(
        descriptor.get("platform")
    ):
        return ManifestKind(ATTESTATION, annotations.get(REFERENCE_DIGEST_ANNOTATION))
    return classify_manifest(
        media_type=descriptor.get("mediaType"),
        artifact_type=descriptor.get("artifactType"),
    )
