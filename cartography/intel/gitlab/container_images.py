"""
GitLab Container Images Intelligence Module

Syncs container images from GitLab into the graph.
Images are fetched via the Docker Registry V2 API to get full manifest details.
"""

import logging
from typing import Any
from urllib.parse import urlparse

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import read_list_of_values_tx
from cartography.graph.job import GraphJob
from cartography.helpers import batch
from cartography.intel.container_image_layers import build_next_layer_rows
from cartography.intel.container_image_layers import ContainerImageLayerGraphShape
from cartography.intel.container_image_layers import get_complete_layer_digests
from cartography.intel.container_image_layers import refresh_layer_closures
from cartography.intel.gitlab.util import fetch_registry_blob
from cartography.intel.gitlab.util import fetch_registry_manifest
from cartography.intel.gitlab.util import get_paginated
from cartography.intel.registry_manifest import ATTESTATION
from cartography.intel.registry_manifest import classify_index_entry
from cartography.intel.registry_manifest import classify_manifest_document
from cartography.intel.registry_manifest import IMAGE
from cartography.intel.registry_manifest import MANIFEST_LIST
from cartography.intel.registry_manifest import MANIFEST_LIST_MEDIA_TYPES
from cartography.intel.supply_chain import image_config_label_provenance
from cartography.intel.supply_chain import LABEL_PROVENANCE_VERSION
from cartography.models.gitlab.container_image_layers import (
    GitLabContainerImageLayerNextRelSchema,
)
from cartography.models.gitlab.container_image_layers import (
    GitLabContainerImageLayerNodeSchema,
)
from cartography.models.gitlab.container_image_layers import (
    GitLabContainerImageLayerSchema,
)
from cartography.models.gitlab.container_images import GitLabContainerImageSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Media types to accept when fetching manifests
# Includes both Docker and OCI formats, single images and manifest lists
MANIFEST_ACCEPT_HEADER = ", ".join(
    [
        "application/vnd.docker.distribution.manifest.v2+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.oci.image.index.v1+json",
    ]
)


# Container image registries can produce very large layer/image payloads for a
# single org. Use conservative load batch sizes so Neo4j transactions stay
# shorter and retries replay less work when a transient connection issue occurs.
GITLAB_CONTAINER_IMAGE_LAYER_BATCH_SIZE = 200
GITLAB_CONTAINER_IMAGE_LAYER_REL_BATCH_SIZE = 1000
GITLAB_CONTAINER_IMAGE_BATCH_SIZE = 500

# Fetch and write repositories in chunks so long-running org syncs do not spend
# hours accumulating manifests before issuing the next Neo4j write.
GITLAB_CONTAINER_REPOSITORY_BATCH_SIZE = 100

GITLAB_LAYER_GRAPH = ContainerImageLayerGraphShape(
    image_label="GitLabContainerImage",
    layer_label="GitLabContainerImageLayer",
    scope_label="GitLabOrganization",
    scope_properties=("id", "gitlab_url"),
    has_next=True,
)


def _parse_repository_location(location: str) -> tuple[str, str]:
    """
    Parse a repository location into registry URL and repository name.
    """
    parsed = urlparse(f"https://{location}" if "://" not in location else location)
    registry_url = f"https://{parsed.netloc}"
    # Repository name is the path without leading slash
    repository_name = parsed.path.lstrip("/")
    return registry_url, repository_name


def _get_manifest(
    gitlab_url: str,
    registry_url: str,
    repository_name: str,
    reference: str,
    token: str,
) -> dict[str, Any] | None:
    """
    Fetch a manifest from the Docker Registry V2 API.

    Handles 401 errors by refreshing the JWT token and retrying once.
    Returns None if the manifest is not found (404), allowing callers to skip deleted tags.
    """
    response = fetch_registry_manifest(
        gitlab_url,
        registry_url,
        repository_name,
        reference,
        token,
        accept_header=MANIFEST_ACCEPT_HEADER,
    )

    # Handle 404 errors gracefully - tag may have been deleted between list and fetch
    if response.status_code == 404:
        logger.debug(
            f"Manifest not found for {repository_name}:{reference} - tag may have been deleted"
        )
        return None

    response.raise_for_status()

    manifest = response.json()
    # Include the digest from response header (canonical digest)
    manifest["_digest"] = response.headers.get("Docker-Content-Digest")
    # Include the repository location for context
    manifest["_repository_name"] = repository_name
    manifest["_registry_url"] = registry_url
    manifest["_reference"] = reference

    return manifest


def _get_manifest_digest(
    gitlab_url: str,
    registry_url: str,
    repository_name: str,
    reference: str,
    token: str,
) -> str | None:
    """
    Resolve the manifest digest for a reference with a HEAD request.

    The OCI distribution spec requires HEAD on /v2/<name>/manifests/<reference>
    to return the same Docker-Content-Digest header as GET, so this learns the
    digest without transferring or parsing a manifest body.

    Returns None when the reference is gone (404), the registry omits the
    header, or the probe fails outright, leaving the caller to fall back to a
    full manifest fetch.
    """
    try:
        response = fetch_registry_manifest(
            gitlab_url,
            registry_url,
            repository_name,
            reference,
            token,
            accept_header=MANIFEST_ACCEPT_HEADER,
            method="HEAD",
        )
    except requests.exceptions.RequestException as e:
        logger.debug(
            "HEAD digest probe failed for %s:%s: %s. Falling back to a full manifest fetch.",
            repository_name,
            reference,
            e,
        )
        return None

    if response.status_code != 200:
        return None

    return response.headers.get("Docker-Content-Digest")


def get_container_images(
    gitlab_url: str,
    token: str,
    repositories: list[dict[str, Any]],
    *,
    skip_digests: set[str] | None = None,
    observed_and_skipped: set[str] | None = None,
    skipped_attestation_manifests: list[dict[str, Any]] | None = None,
    tags_by_repository: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Fetch container image manifests for all repositories via the Registry V2 API.

    For each repository, resolves each tag to a manifest digest and then fetches
    the manifests that are not already known. Returns raw manifest data for
    transformation, plus manifest lists for attestation discovery.

    ``tags_by_repository`` maps a repository location to the tag records resolved
    by the tag sync, which already carry the manifest ``digest``. Passing it lets
    both dedup checks run before any registry request, so an already-enriched
    digest costs zero HTTP. Without it this falls back to the tag list endpoint,
    which reports names only, and resolves digests with HEAD probes when there is
    something to skip against.

    Deduplication is scoped per repository to ensure complete attestation discovery.
    If the same digest appears in multiple repositories, each will be processed separately.
    """
    all_manifests: list[dict[str, Any]] = []
    manifest_lists: list[dict[str, Any]] = []
    seen_digests: dict[str, set[str]] = {}
    skip_digests = skip_digests or set()
    observed_and_skipped = (
        observed_and_skipped if observed_and_skipped is not None else set()
    )
    skipped_attestation_manifests = (
        skipped_attestation_manifests
        if skipped_attestation_manifests is not None
        else []
    )

    for repo in repositories:
        location = repo.get("location")
        project_id = repo.get("project_id")
        repository_id = repo.get("id")

        if not location or not project_id or not repository_id:
            logger.warning(f"Repository missing required fields: {repo}")
            continue

        # Parse location into registry URL and repository name
        # e.g., "registry.gitlab.com/group/project" -> ("https://registry.gitlab.com", "group/project")
        location = str(location)
        registry_url, repository_name = _parse_repository_location(location)

        # Initialize seen digests set for this repository
        if repository_name not in seen_digests:
            seen_digests[repository_name] = set()

        # Prefer tag records resolved by the tag sync: they already carry the
        # manifest digest, so both dedup checks below cost no HTTP at all. Fall
        # back to the tag list endpoint, which reports names only.
        if tags_by_repository is not None:
            tags = tags_by_repository.get(location, [])
        else:
            tags = get_paginated(
                gitlab_url,
                token,
                f"/api/v4/projects/{project_id}/registry/repositories/{repository_id}/tags",
            )

        for tag in tags:
            tag_name = tag.get("name")
            if not tag_name:
                continue

            # Resolve the digest before spending a manifest GET. Without this the
            # dedup below can only run on the response of the fetch it is meant
            # to avoid, so every tag costs a full manifest body on every run.
            known_digest = tag.get("digest")
            if not known_digest and skip_digests:
                # No digest on the tag record. A HEAD returns it in
                # Docker-Content-Digest without a body, which is only worth a
                # round trip when there are digests to skip against - on a first
                # run skip_digests is empty and a HEAD would be pure overhead.
                known_digest = _get_manifest_digest(
                    gitlab_url, registry_url, repository_name, tag_name, token
                )

            if known_digest:
                if known_digest in seen_digests[repository_name]:
                    # Another tag in this repository already resolved to this
                    # digest (e.g. "latest" and "v1.0.0" on one image).
                    continue
                if known_digest in skip_digests:
                    # Cross-run dedup: a previous sync already enriched this
                    # image and its layer closure. Record it so the caller
                    # refreshes lastupdated and cleanup leaves it alone, and
                    # keep it in the attestation discovery set - which only
                    # needs these three keys.
                    #
                    # Only single images reach here. skip_digests comes from
                    # get_complete_layer_digests, which requires layer_diff_ids
                    # to be set, and manifest lists have no layers, so a
                    # manifest list is never skipped and its children are always
                    # walked.
                    seen_digests[repository_name].add(known_digest)
                    observed_and_skipped.add(str(known_digest))
                    skipped_attestation_manifests.append(
                        {
                            "_digest": known_digest,
                            "_registry_url": registry_url,
                            "_repository_name": repository_name,
                        }
                    )
                    continue

            manifest = _get_manifest(
                gitlab_url, registry_url, repository_name, tag_name, token
            )  # can return an image or a manifest list

            # Skip if manifest not found (tag deleted between list and fetch)
            if manifest is None:
                continue

            # Re-check against the digest the registry actually served: the tag
            # may have moved since its digest was resolved above.
            digest = manifest.get("_digest")
            if not digest or digest in seen_digests[repository_name]:
                continue
            seen_digests[repository_name].add(digest)

            media_type = manifest.get("mediaType")
            is_manifest_list = media_type in MANIFEST_LIST_MEDIA_TYPES
            # Manifest lists are deliberately excluded from the skip: they carry
            # no layers, so get_complete_layer_digests never reports one as
            # complete, and short-circuiting here would drop the child walk that
            # discovers their platform images.
            if not is_manifest_list and digest in skip_digests:
                observed_and_skipped.add(digest)
                skipped_attestation_manifests.append(manifest)
                continue

            if is_manifest_list:
                # Save manifest list for buildx attestation discovery
                manifest_lists.append(manifest)
                # Also add to all_manifests so it becomes a ContainerImage node
                all_manifests.append(manifest)

                # For manifest lists, fetch child manifests (but skip attestation entries)
                child_manifests = manifest.get("manifests", [])
                expected_children = 0
                ingested_children = 0

                for child in child_manifests:
                    # The attestations module handles BuildKit attestation entries.
                    if classify_index_entry(child).type == ATTESTATION:
                        continue

                    expected_children += 1
                    child_digest = child.get("digest")

                    if child_digest in skip_digests:
                        observed_and_skipped.add(child_digest)
                        skipped_attestation_manifests.append(
                            {
                                "_digest": child_digest,
                                "_registry_url": registry_url,
                                "_repository_name": repository_name,
                            }
                        )
                        seen_digests[repository_name].add(child_digest)
                        ingested_children += 1
                        continue
                    if child_digest in seen_digests[repository_name]:
                        ingested_children += 1  # Already ingested
                        continue
                    seen_digests[repository_name].add(child_digest)

                    child_manifest = _get_manifest(
                        gitlab_url, registry_url, repository_name, child_digest, token
                    )

                    # Skip if child manifest not found (tag deleted between list and fetch)
                    if child_manifest is None:
                        logger.warning(
                            f"Failed to fetch child manifest {child_digest[:16]}... for manifest list "
                            f"{digest[:16]}... in {repository_name}. Child will be missing from graph."
                        )
                        continue

                    # Fetch config blob for child image
                    child_config = child_manifest.get("config")
                    if child_config and child_config.get("digest"):
                        try:
                            child_manifest["_config"] = fetch_registry_blob(
                                gitlab_url,
                                registry_url,
                                repository_name,
                                child_config["digest"],
                                token,
                            )
                        except Exception as e:
                            logger.warning(
                                f"Failed to fetch config blob for child {child_digest[:16]}...: {e}. "
                                f"Architecture metadata may be incomplete."
                            )

                    all_manifests.append(child_manifest)
                    ingested_children += 1

                # Log summary for this manifest list
                if expected_children > 0:
                    logger.info(
                        f"Manifest list {digest[:16]}... in {repository_name}: "
                        f"ingested {ingested_children}/{expected_children} platform images"
                    )
                    if ingested_children < expected_children:
                        logger.warning(
                            f"Manifest list {digest[:16]}... is missing "
                            f"{expected_children - ingested_children} child image(s). "
                            f"Trivy scans of missing platforms will not link to graph."
                        )
            else:
                # Fetch config blob for regular images to get architecture/os/variant properties
                config = manifest.get("config")
                if config and config.get("digest"):
                    manifest["_config"] = fetch_registry_blob(
                        gitlab_url,
                        registry_url,
                        repository_name,
                        config["digest"],
                        token,
                    )

                all_manifests.append(manifest)

    logger.info(
        f"Fetched {len(all_manifests)} unique image manifests and {len(manifest_lists)} manifest lists from {len(repositories)} repositories"
    )
    return all_manifests, manifest_lists


def _classify(manifest: dict[str, Any]) -> str:
    # A manifest fetched by tag carries the tag, which names a Cosign signature.
    reference = manifest.get("_reference")
    return classify_manifest_document(manifest, [reference] if reference else []).type


def transform_container_images(
    raw_manifests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Transform raw manifest data into the format expected by the schema.
    """
    transformed = []

    for manifest in raw_manifests:
        media_type = manifest.get("mediaType")
        image_type = _classify(manifest)
        is_manifest_list = image_type == MANIFEST_LIST
        is_image = image_type == IMAGE

        # Extract child image digests for manifest lists
        # Filter out attestation-manifest entries to match the ingestion logic
        child_image_digests = None
        if is_manifest_list:
            manifests_array = manifest.get("manifests", [])
            child_image_digests = [
                m.get("digest")
                for m in manifests_array
                if m.get("digest") and classify_index_entry(m).type != ATTESTATION
            ]

        # Extract architecture, os, variant and layer diff IDs from config blob (for regular images)
        config = manifest.get("_config", {})

        # Extract layer diff IDs from rootfs (used for Dockerfile matching and layer relationships)
        layer_diff_ids = None
        head_layer_diff_id = None
        tail_layer_diff_id = None
        if is_image:
            rootfs = config.get("rootfs") or {}
            diff_ids = rootfs.get("diff_ids")
            if isinstance(diff_ids, list):
                layer_diff_ids = diff_ids
                if diff_ids:
                    head_layer_diff_id = diff_ids[0]  # First layer
                    tail_layer_diff_id = diff_ids[-1]  # Last layer

        # Build URI from registry URL and repository name (e.g., registry.gitlab.com/group/project)
        registry_url = manifest.get("_registry_url", "")
        repository_name = manifest.get("_repository_name", "")
        # Strip https:// prefix from registry URL to get the host
        registry_host = urlparse(registry_url).netloc if registry_url else ""
        uri = (
            f"{registry_host}/{repository_name}"
            if registry_host and repository_name
            else None
        )

        transformed.append(
            {
                "digest": manifest.get("_digest"),
                "uri": uri,
                "media_type": media_type,
                "schema_version": manifest.get("schemaVersion"),
                "type": image_type,
                "architecture": config.get("architecture"),
                "os": config.get("os"),
                "variant": config.get("variant"),
                "child_image_digests": child_image_digests,
                "layer_diff_ids": layer_diff_ids,
                "head_layer_diff_id": head_layer_diff_id,
                "tail_layer_diff_id": tail_layer_diff_id,
                **(image_config_label_provenance(config) if is_image else {}),
            }
        )

    logger.info(f"Transformed {len(transformed)} container images")
    return transformed


def transform_container_image_layers(
    raw_manifests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Transform raw manifest data into layer nodes with linked list structure.
    Extracts layers from regular images (not manifest lists) and creates:
    - NEXT relationships between consecutive layers (linked list)
    - HEAD relationships from first layer to images
    - TAIL relationships from last layer to images

    This follows the ECR pattern for queryable layer ordering.
    Layers are keyed by diff_id (uncompressed) for cross-provider deduplication.
    """
    layers_by_diff_id: dict[str, dict[str, Any]] = {}
    skipped_layers_count = 0

    for manifest in raw_manifests:
        # Only images have filesystem layers.
        if _classify(manifest) != IMAGE:
            continue

        image_digest = manifest.get("_digest")
        layers = manifest.get("layers", [])
        config = manifest.get("_config", {})
        diff_ids_raw = (config.get("rootfs") or {}).get("diff_ids", [])
        history_raw = config.get("history", [])

        # Ensure diff_ids is a list for type checking
        diff_ids: list[Any] = diff_ids_raw if isinstance(diff_ids_raw, list) else []
        history_entries: list[Any] = (
            history_raw if isinstance(history_raw, list) else []
        )

        # Align history entries to diff_ids using the OCI config convention where
        # empty layers do not consume diff_ids.
        history_by_diff_id: dict[str, str] = {}
        diff_id_index = 0
        for history_entry_raw in history_entries:
            if not isinstance(history_entry_raw, dict):
                continue
            if history_entry_raw.get("empty_layer", False):
                continue
            if diff_id_index >= len(diff_ids):
                break
            created_by = history_entry_raw.get("created_by")
            if created_by:
                history_by_diff_id[str(diff_ids[diff_id_index])] = str(created_by)
            diff_id_index += 1

        # Process each layer in the chain
        for i, layer in enumerate(layers):
            layer_digest = layer.get("digest")
            if not layer_digest:
                logger.warning(
                    f"Skipping layer at index {i} in image {image_digest}: missing compressed digest"
                )
                skipped_layers_count += 1
                continue

            # Get diff_id from config (uncompressed layer ID)
            # diff_id is required for cross-provider deduplication
            diff_id = diff_ids[i] if i < len(diff_ids) else None
            if not diff_id:
                # Type narrowing for mypy
                layer_digest_str = str(layer_digest) if layer_digest else "unknown"
                image_digest_str = str(image_digest) if image_digest else "unknown"
                logger.warning(
                    f"Skipping layer {layer_digest_str[:16]}... at index {i} in image {image_digest_str[:16]}...: "
                    f"missing diff_id (config has {len(diff_ids)} diff_ids but manifest has {len(layers)} layers)"
                )
                skipped_layers_count += 1
                continue

            # Get or create layer entry keyed by diff_id for cross-provider deduplication
            if diff_id not in layers_by_diff_id:
                layers_by_diff_id[diff_id] = {
                    "diff_id": diff_id,
                    "digest": layer_digest,
                    "media_type": layer.get("mediaType"),
                    "size": layer.get("size"),
                    "is_empty": False,
                    "history": history_by_diff_id.get(str(diff_id)),
                    "next_diff_ids": set(),
                }

            layer_entry = layers_by_diff_id[diff_id]

            # Add NEXT relationship if not the last layer
            if i < len(layers) - 1:
                next_diff_id = diff_ids[i + 1] if i + 1 < len(diff_ids) else None
                if next_diff_id:
                    layer_entry["next_diff_ids"].add(next_diff_id)

    # Convert sets to lists for Neo4j ingestion
    all_layers = []
    for layer in layers_by_diff_id.values():
        layer_dict: dict[str, Any] = {
            "diff_id": layer["diff_id"],
            "digest": layer["digest"],
            "media_type": layer["media_type"],
            "size": layer["size"],
            "is_empty": layer["is_empty"],
        }
        if layer["history"]:
            layer_dict["history"] = layer["history"]
        if layer["next_diff_ids"]:
            layer_dict["next_diff_ids"] = list(layer["next_diff_ids"])
        all_layers.append(layer_dict)

    logger.info(
        f"Transformed {len(all_layers)} container image layers with linked list structure"
    )

    if skipped_layers_count > 0:
        logger.warning(
            f"Skipped {skipped_layers_count} layer(s) due to missing digest or diff_id. "
            f"These layers will not appear in the graph. Check config blob availability."
        )

    return all_layers


@timeit
def load_container_images(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    org_id: int,
    gitlab_url: str,
    update_tag: int,
) -> None:
    """
    Load container images into the graph.
    """
    load(
        neo4j_session,
        GitLabContainerImageSchema(),
        images,
        batch_size=GITLAB_CONTAINER_IMAGE_BATCH_SIZE,
        lastupdated=update_tag,
        org_id=org_id,
        gitlab_url=gitlab_url,
    )


@timeit
def cleanup_container_images(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    """
    Clean up stale container images using the GraphJob framework.
    """
    GraphJob.from_node_schema(GitLabContainerImageSchema(), common_job_parameters).run(
        neo4j_session
    )


@timeit
def load_container_image_layers(
    neo4j_session: neo4j.Session,
    layers: list[dict[str, Any]],
    org_id: int,
    gitlab_url: str,
    update_tag: int,
) -> None:
    """
    Load container image layers into the graph.
    """
    load(
        neo4j_session,
        GitLabContainerImageLayerNodeSchema(),
        layers,
        batch_size=GITLAB_CONTAINER_IMAGE_LAYER_BATCH_SIZE,
        lastupdated=update_tag,
        org_id=org_id,
        gitlab_url=gitlab_url,
    )
    load(
        neo4j_session,
        GitLabContainerImageLayerNextRelSchema(),
        build_next_layer_rows(layers),
        batch_size=GITLAB_CONTAINER_IMAGE_LAYER_REL_BATCH_SIZE,
        lastupdated=update_tag,
    )


@timeit
def cleanup_container_image_layers(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    """
    Clean up stale container image layers using the GraphJob framework.
    """
    GraphJob.from_node_schema(
        GitLabContainerImageLayerSchema(), common_job_parameters
    ).run(neo4j_session)


def _get_manifest_list_digests(
    neo4j_session: neo4j.Session,
    org_id: int,
    gitlab_url: str,
    digests: set[str],
) -> set[str]:
    """
    Return the subset of ``digests`` the graph records as manifest lists.

    Callers use this to keep manifest lists out of the skip set. A manifest list
    carries no layers of its own, so it should never be reported as having a
    complete layer closure, but skipping one would drop the child walk that
    discovers its platform images. Enforcing that here keeps the guarantee local
    to this module instead of resting on how the shared layer-closure query
    happens to treat images without layers.
    """
    if not digests:
        return set()

    query = """
    MATCH (org:GitLabOrganization {id: $org_id, gitlab_url: $gitlab_url})
          -[:RESOURCE]->(img:GitLabContainerImage)
    WHERE img.digest IN $digests
      AND (img.type = 'manifest_list' OR img.child_image_digests IS NOT NULL)
    RETURN img.digest
    """
    values = neo4j_session.execute_read(
        read_list_of_values_tx,
        query,
        digests=sorted(digests),
        org_id=org_id,
        gitlab_url=gitlab_url,
    )
    return {str(value) for value in values if value}


@timeit
def sync_container_images(
    neo4j_session: neo4j.Session,
    gitlab_url: str,
    token: str,
    org_id: int,
    repositories: list[dict[str, Any]],
    update_tag: int,
    common_job_parameters: dict[str, Any],
    tags_by_repository: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Sync GitLab container images for an organization.

    Returns attestation-discovery manifests and manifest lists. Cached images
    remain in the discovery set without being sent through image/layer transforms.

    ``tags_by_repository`` is the tag-sync output grouped by repository location;
    see get_container_images for how it removes the per-tag manifest fetch.
    """
    all_raw_manifests: list[dict[str, Any]] = []
    all_attestation_manifests: list[dict[str, Any]] = []
    all_manifest_lists: list[dict[str, Any]] = []
    complete_digests = get_complete_layer_digests(
        neo4j_session,
        GITLAB_LAYER_GRAPH,
        None,
        {"id": org_id, "gitlab_url": gitlab_url},
        min_label_provenance_version=LABEL_PROVENANCE_VERSION,
    )
    manifest_list_digests = _get_manifest_list_digests(
        neo4j_session,
        org_id,
        gitlab_url,
        complete_digests,
    )
    if manifest_list_digests:
        logger.warning(
            "Excluding %d manifest list digest(s) from the GitLab image skip set: "
            "skipping a manifest list would drop its platform images.",
            len(manifest_list_digests),
        )
        complete_digests -= manifest_list_digests

    observed_and_skipped: set[str] = set()
    if complete_digests:
        logger.info(
            "Skipping manifest/config fetches for %d already-enriched GitLab digests",
            len(complete_digests),
        )
    total_repositories = len(repositories)
    total_batches = (
        total_repositories + GITLAB_CONTAINER_REPOSITORY_BATCH_SIZE - 1
    ) // GITLAB_CONTAINER_REPOSITORY_BATCH_SIZE

    for batch_number, repo_batch in enumerate(
        batch(repositories, size=GITLAB_CONTAINER_REPOSITORY_BATCH_SIZE),
        start=1,
    ):
        logger.info(
            "Processing GitLab container image batch %d/%d (%d repositories)",
            batch_number,
            total_batches,
            len(repo_batch),
        )
        skipped_attestation_manifests: list[dict[str, Any]] = []
        raw_manifests, manifest_lists = get_container_images(
            gitlab_url,
            token,
            repo_batch,
            skip_digests=complete_digests,
            observed_and_skipped=observed_and_skipped,
            skipped_attestation_manifests=skipped_attestation_manifests,
            tags_by_repository=tags_by_repository,
        )
        all_raw_manifests.extend(raw_manifests)
        all_attestation_manifests.extend(raw_manifests)
        all_attestation_manifests.extend(skipped_attestation_manifests)
        all_manifest_lists.extend(manifest_lists)

        # Transform and load each repository chunk immediately so large orgs do
        # not accumulate one all-or-nothing write payload in memory.
        images = transform_container_images(raw_manifests)
        layers = transform_container_image_layers(raw_manifests)

        # Load layers FIRST so they exist when image relationships are created.
        load_container_image_layers(
            neo4j_session,
            layers,
            org_id,
            gitlab_url,
            update_tag,
        )
        load_container_images(
            neo4j_session,
            images,
            org_id,
            gitlab_url,
            update_tag,
        )

    if total_repositories == 0:
        logger.info("No GitLab container repositories found for %s", org_id)

    refresh_layer_closures(
        neo4j_session,
        GITLAB_LAYER_GRAPH,
        observed_and_skipped,
        {"id": org_id, "gitlab_url": gitlab_url},
        update_tag,
    )
    cleanup_container_image_layers(neo4j_session, common_job_parameters)
    cleanup_container_images(neo4j_session, common_job_parameters)
    return all_attestation_manifests, all_manifest_lists
