import logging
from collections.abc import Iterable
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.container_image_layers import build_next_layer_rows
from cartography.intel.container_image_layers import ContainerImageLayerGraphShape
from cartography.intel.container_image_layers import get_complete_layer_digests
from cartography.intel.container_image_layers import refresh_layer_closures
from cartography.intel.oci_registry.client import MANIFEST_LIST_MEDIA_TYPES
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.intel.supply_chain import image_config_label_provenance
from cartography.intel.supply_chain import LABEL_PROVENANCE_VERSION
from cartography.models.oci_registry.image import OCIRegistryImageSchema
from cartography.models.oci_registry.image_layer import (
    OCIRegistryImageLayerNextRelSchema,
)
from cartography.models.oci_registry.image_layer import OCIRegistryImageLayerNodeSchema
from cartography.models.oci_registry.image_layer import OCIRegistryImageLayerSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

IMAGE_BATCH_SIZE = 500
LAYER_BATCH_SIZE = 200
LAYER_NEXT_BATCH_SIZE = 1000

OCI_REGISTRY_LAYER_GRAPH = ContainerImageLayerGraphShape(
    image_label="OCIRegistryImage",
    layer_label="OCIRegistryImageLayer",
    scope_label="OCIRegistry",
    scope_properties=("id",),
    stable_image_rel_types=(),
    has_next=True,
)

_IMAGE_CONFIG_MEDIA_TYPES = frozenset(
    [
        "application/vnd.oci.image.config.v1+json",
        "application/vnd.docker.container.image.v1+json",
    ],
)
_LAYER_MEDIA_TYPE_PREFIXES = (
    "application/vnd.oci.image.layer.",
    "application/vnd.docker.image.rootfs.",
)


def _is_manifest_list(manifest: dict[str, Any]) -> bool:
    return not manifest.get("artifactType") and (
        manifest.get("mediaType") in MANIFEST_LIST_MEDIA_TYPES
        or ("manifests" in manifest and "config" not in manifest)
    )


def _is_container_image(manifest: dict[str, Any]) -> bool:
    """
    Tell a runnable image from another artifact stored in the registry, such as a
    Helm chart, a cosign signature, or an in-toto attestation. Those reuse the
    image manifest format, so only the config and layer media types set them apart.
    """
    if manifest.get("artifactType"):
        return False
    config_media_type = (manifest.get("config") or {}).get("mediaType")
    return config_media_type in _IMAGE_CONFIG_MEDIA_TYPES and all(
        str(layer.get("mediaType", "")).startswith(_LAYER_MEDIA_TYPE_PREFIXES)
        for layer in manifest.get("layers") or []
    )


def _layer_diff_ids(manifest: dict[str, Any]) -> list[str] | None:
    """
    Return the image's uncompressed layer digests, or None when the config and
    the manifest disagree on the number of layers. Such an image is recorded
    without layers, so it never counts as complete and is read again next sync.
    """
    diff_ids = (manifest["_config"].get("rootfs") or {}).get("diff_ids") or []
    compressed = manifest.get("layers") or []
    if len(diff_ids) == len(compressed):
        return diff_ids
    logger.warning(
        "Image %s in %s lists %d layers but its config lists %d diff IDs; "
        "its layers are not recorded.",
        manifest["_digest"],
        manifest["_repository"],
        len(compressed),
        len(diff_ids),
    )
    return None


def _is_attestation(descriptor: dict[str, Any]) -> bool:
    annotations = descriptor.get("annotations") or {}
    platform = descriptor.get("platform") or {}
    return (
        annotations.get("vnd.docker.reference.type") == "attestation-manifest"
        or platform.get("os") == "unknown"
    )


@timeit
def get_manifests(
    client: OCIRegistryClient,
    repository: str,
    digests: Iterable[str],
    skip_digests: set[str],
    seen_digests: set[str],
    observed_and_skipped: set[str],
) -> list[dict[str, Any]]:
    """
    Fetch the manifest, and for platform images the config blob, of each digest
    that a previous sync has not already recorded in full.

    `seen_digests` spans the whole registry, because the same digest pushed to
    two repositories is one image. A digest in `skip_digests` costs no request:
    it goes into `observed_and_skipped` so that its existing nodes are refreshed
    instead of cleaned up.
    """
    manifests: list[dict[str, Any]] = []
    # Publish the digests to the run only after this repository succeeds. A
    # later repository may still provide a manifest from an unreadable one.
    repository_digests: set[str] = set()
    skipped_repository_digests: set[str] = set()

    def add_image(digest: str, manifest: dict[str, Any] | None = None) -> bool:
        if digest in seen_digests or digest in repository_digests:
            return True
        if digest in skip_digests:
            repository_digests.add(digest)
            skipped_repository_digests.add(digest)
            return True
        manifest = manifest or client.get_manifest(repository, digest)
        if manifest is None or not _is_container_image(manifest):
            return False
        manifest["_repository"] = repository
        manifest["_config"] = client.get_blob(repository, manifest["config"]["digest"])
        repository_digests.add(digest)
        manifests.append(manifest)
        return True

    for digest in sorted(set(digests)):
        if (
            digest in seen_digests
            or digest in repository_digests
            or digest in skip_digests
        ):
            add_image(digest)
            continue
        manifest = client.get_manifest(repository, digest)
        if manifest is None:
            continue
        if not _is_manifest_list(manifest):
            add_image(digest, manifest)
            continue
        children = [
            child["digest"]
            for child in manifest.get("manifests") or []
            if child.get("digest") and not _is_attestation(child)
        ]
        present = [child for child in children if add_image(child)]
        if not present:
            continue
        if len(present) < len(children):
            logger.warning(
                "Manifest list %s in %s: %d of %d platform images could not be read.",
                digest,
                repository,
                len(children) - len(present),
                len(children),
            )
        manifest["_repository"] = repository
        manifest["_child_digests"] = present
        repository_digests.add(digest)
        manifests.append(manifest)
    seen_digests.update(repository_digests)
    observed_and_skipped.update(skipped_repository_digests)
    return manifests


def transform_images(
    registry_id: str,
    manifests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    images: list[dict[str, Any]] = []
    for manifest in manifests:
        digest = manifest["_digest"]
        image: dict[str, Any] = {
            "id": f"{registry_id}@{digest}",
            "digest": digest,
            "uri": f"{registry_id}/{manifest['_repository']}",
            "media_type": manifest.get("mediaType"),
            "schema_version": manifest.get("schemaVersion"),
        }
        if "_child_digests" in manifest:
            image["type"] = "manifest_list"
            image["child_image_digests"] = manifest["_child_digests"]
        else:
            config = manifest["_config"]
            diff_ids = _layer_diff_ids(manifest)
            image.update(
                {
                    "type": "image",
                    "architecture": config.get("architecture"),
                    "os": config.get("os"),
                    "variant": config.get("variant"),
                    "layer_diff_ids": diff_ids,
                    "head_layer_diff_id": diff_ids[0] if diff_ids else None,
                    "tail_layer_diff_id": diff_ids[-1] if diff_ids else None,
                    **image_config_label_provenance(
                        config,
                        manifest.get("annotations"),
                    ),
                },
            )
        images.append(image)
    return images


def transform_layers(
    registry_id: str,
    manifests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Return one row per distinct layer, keyed by its uncompressed digest. The
    config's `rootfs.diff_ids` line up with the manifest's compressed `layers`,
    and its non-empty `history` entries line up with both.
    """
    layers: dict[str, dict[str, Any]] = {}
    for manifest in manifests:
        if "_child_digests" in manifest:
            continue
        diff_ids = _layer_diff_ids(manifest)
        if diff_ids is None:
            continue
        history = [
            entry.get("created_by")
            for entry in manifest["_config"].get("history") or []
            if not entry.get("empty_layer")
        ]
        compressed = manifest.get("layers") or []
        for index, (diff_id, layer) in enumerate(zip(diff_ids, compressed)):
            row = layers.setdefault(
                diff_id,
                {
                    "id": f"{registry_id}@{diff_id}",
                    "diff_id": diff_id,
                    "digest": layer.get("digest"),
                    "media_type": layer.get("mediaType"),
                    "size": layer.get("size"),
                    "is_empty": False,
                    "history": history[index] if index < len(history) else None,
                    "next_diff_ids": set(),
                },
            )
            if index + 1 < len(diff_ids):
                row["next_diff_ids"].add(diff_ids[index + 1])
    return [
        {**row, "next_diff_ids": sorted(row["next_diff_ids"])}
        for row in layers.values()
    ]


def load_images_and_layers(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    layers: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    # Layers go first so that the image load can link HAS_LAYER, HEAD, and TAIL.
    load(
        neo4j_session,
        OCIRegistryImageLayerNodeSchema(),
        [
            {key: value for key, value in layer.items() if key != "next_diff_ids"}
            for layer in layers
        ],
        batch_size=LAYER_BATCH_SIZE,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )
    load(
        neo4j_session,
        OCIRegistryImageLayerNextRelSchema(),
        [
            {**row, "id": f"{registry_id}@{row['diff_id']}"}
            for row in build_next_layer_rows(layers)
        ],
        batch_size=LAYER_NEXT_BATCH_SIZE,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )
    load(
        neo4j_session,
        OCIRegistryImageSchema(),
        images,
        batch_size=IMAGE_BATCH_SIZE,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def get_complete_digests(neo4j_session: neo4j.Session, registry_id: str) -> set[str]:
    return get_complete_layer_digests(
        neo4j_session,
        OCI_REGISTRY_LAYER_GRAPH,
        None,
        {"id": registry_id},
        min_label_provenance_version=LABEL_PROVENANCE_VERSION,
    )


def refresh_skipped(
    neo4j_session: neo4j.Session,
    registry_id: str,
    digests: set[str],
    update_tag: int,
) -> None:
    refresh_layer_closures(
        neo4j_session,
        OCI_REGISTRY_LAYER_GRAPH,
        digests,
        {"id": registry_id},
        update_tag,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(OCIRegistryImageSchema(), common_job_parameters).run(
        neo4j_session,
    )
    GraphJob.from_node_schema(
        OCIRegistryImageLayerSchema(),
        common_job_parameters,
    ).run(neo4j_session)
