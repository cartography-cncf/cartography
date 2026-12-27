import logging
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import run_autocommit_query_with_retry
from cartography.graph.job import GraphJob
from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.sboms import find_sbom_digest
from cartography.intel.harbor.util import is_not_found
from cartography.intel.harbor.util import optional_time
from cartography.intel.supply_chain import extract_provenance_from_oci_config
from cartography.models.core.relationships import OtherRelationships
from cartography.models.harbor.image import HarborImageSchema
from cartography.models.harbor.image import HarborRepositoryToImageMatchLink
from cartography.models.harbor.tag import HarborImageTagSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

SCAN_SUCCEEDED = "Success"

_MANIFEST_LIST_MEDIA_TYPES = frozenset(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
    ],
)
_IMAGE_CONFIG_MEDIA_TYPES = frozenset(
    [
        "application/vnd.oci.image.config.v1+json",
        "application/vnd.docker.container.image.v1+json",
    ],
)


def get(
    client: HarborClient,
    project_name: str,
    repository_name: str,
    with_accessories: bool = False,
) -> Iterator[dict[str, Any]]:
    """
    Stream the images and manifest lists of one repository.
    """
    has_page = False
    try:
        for page in client.list_artifacts(
            project_name, repository_name, with_accessories
        ):
            has_page = True
            yield from (
                artifact for artifact in page if _is_image_or_manifest_list(artifact)
            )
    except requests.HTTPError as e:
        # Once pages have been ingested, a failed listing must skip stale-data cleanup.
        if has_page or not is_not_found(e):
            raise
        logger.warning(
            "Harbor repository %s/%s is gone; skipping its images.",
            project_name,
            repository_name,
        )


def _is_manifest_list(artifact: dict[str, Any]) -> bool:
    return artifact.get("manifest_media_type") in _MANIFEST_LIST_MEDIA_TYPES


def _is_image_or_manifest_list(artifact: dict[str, Any]) -> bool:
    if artifact.get("type") != "IMAGE":
        return False
    if _is_manifest_list(artifact):
        return True
    # BuildKit attestations can carry an image config, with an unknown platform.
    return (
        artifact.get("media_type") in _IMAGE_CONFIG_MEDIA_TYPES
        and (artifact.get("extra_attrs") or {}).get("os") != "unknown"
    )


def _is_attestation(reference: dict[str, Any]) -> bool:
    annotations = reference.get("annotations") or {}
    platform = reference.get("platform") or {}
    return (
        annotations.get("vnd.docker.reference.type") == "attestation-manifest"
        or platform.get("os") == "unknown"
    )


def _transform_scan_overview(artifact: dict[str, Any]) -> dict[str, Any]:
    # The overview maps the report type to its summary, and holds one entry.
    overview = next(iter((artifact.get("scan_overview") or {}).values()), None)
    if not overview:
        return {}
    scanner = overview.get("scanner") or {}
    summary = overview.get("summary") or {}
    return {
        "scan_status": overview.get("scan_status"),
        "scan_severity": overview.get("severity"),
        "scan_completed_at": optional_time(overview.get("end_time")),
        "scanner_name": scanner.get("name"),
        "scanner_version": scanner.get("version"),
        "vulnerability_count": summary.get("total"),
        "fixable_vulnerability_count": summary.get("fixable"),
    }


def transform_image(
    registry_id: str,
    artifact: dict[str, Any],
) -> dict[str, Any]:
    """Return an image or manifest list row."""
    digest = artifact["digest"]
    image: dict[str, Any] = {
        "id": f"{registry_id}@{digest}",
        "digest": digest,
        "uri": f"{registry_id}/{artifact['repository_name']}",
        "repository_uri": f"{registry_id}/{artifact['repository_name']}",
        "media_type": artifact.get("manifest_media_type"),
        "size": artifact.get("size"),
        "push_time": optional_time(artifact.get("push_time")),
        "pull_time": optional_time(artifact.get("pull_time")),
        "labels": [label["name"] for label in artifact.get("labels") or []],
        "sbom_digest": find_sbom_digest(artifact),
        **_transform_scan_overview(artifact),
    }
    if _is_manifest_list(artifact):
        references = [
            reference
            for reference in artifact.get("references") or []
            if not _is_attestation(reference)
        ]
        image["type"] = "manifest_list"
        image["child_image_digests"] = [ref["child_digest"] for ref in references]
        image["child_image_variants"] = [
            (ref.get("platform") or {}).get("variant") or "" for ref in references
        ]
        return image

    # `extra_attrs` holds the fields that Harbor keeps from the image config.
    config = artifact.get("extra_attrs") or {}
    image.update(
        {
            "type": "image",
            "architecture": config.get("architecture") or None,
            "os": config.get("os") or None,
            "created": optional_time(config.get("created")),
            **extract_provenance_from_oci_config(config, artifact.get("annotations")),
        },
    )
    return image


def transform_tags(
    registry_id: str,
    artifact: dict[str, Any],
) -> Iterator[dict[str, Any]]:
    for tag in artifact.get("tags") or []:
        yield {
            "uri": f"{registry_id}/{artifact['repository_name']}:{tag['name']}",
            "name": tag["name"],
            "repository_uri": f"{registry_id}/{artifact['repository_name']}",
            "digest": artifact["digest"],
            "immutable": tag.get("immutable"),
            "push_time": optional_time(tag.get("push_time")),
            "pull_time": optional_time(tag.get("pull_time")),
        }


def should_load_image(
    image: dict[str, Any],
    seen_digests: set[str],
    scanned_digests: set[str],
) -> bool:
    """
    Prefer the first row for each digest that has a scan result. The same digest
    can appear in several repositories with different scan availability.
    """
    digest = image["digest"]
    has_result = image.get("scan_status") == SCAN_SUCCEEDED
    if digest in seen_digests and (not has_result or digest in scanned_digests):
        return False
    seen_digests.add(digest)
    if has_result:
        scanned_digests.add(digest)
    return True


@timeit
def load_images(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        # Some children may arrive on later pages or in other repositories.
        replace(HarborImageSchema(), other_relationships=OtherRelationships([])),
        images,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


@timeit
def load_manifest_references(
    neo4j_session: neo4j.Session,
    registry_id: str,
    update_tag: int,
    batch_size: int,
) -> None:
    """Link both endpoints after loading the inventory and set platform variants."""
    # Harbor reports a platform's variant on the manifest list's reference.
    run_autocommit_query_with_retry(
        neo4j_session,
        """
        MATCH (registry:HarborRegistry {id: $REGISTRY_ID})-[:RESOURCE]->
            (manifest:HarborImage:ImageManifestList {lastupdated: $UPDATE_TAG})
        UNWIND range(0, size(manifest.child_image_digests) - 1) AS child_index
        WITH manifest, manifest.child_image_digests[child_index] AS digest,
            manifest.child_image_variants[child_index] AS reported_variant
        MATCH (child:HarborImage {id: $REGISTRY_ID + '@' + digest, lastupdated: $UPDATE_TAG})
        WITH manifest, child, CASE WHEN child:Image AND reported_variant <> '' THEN reported_variant END AS variant
        CALL (manifest, child, variant) {
            MERGE (manifest)-[r:CONTAINS_IMAGE]->(child)
            ON CREATE SET r.firstseen = timestamp()
            SET r.lastupdated = $UPDATE_TAG,
                child.variant = coalesce(child.variant, variant),
                child._ont_variant = coalesce(child._ont_variant, variant)
        } IN TRANSACTIONS OF $BATCH_SIZE ROWS
        """,
        {
            "REGISTRY_ID": registry_id,
            "UPDATE_TAG": update_tag,
            "BATCH_SIZE": batch_size,
        },
    )


@timeit
def load_repository_images(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load_matchlinks(
        neo4j_session,
        HarborRepositoryToImageMatchLink(),
        images,
        lastupdated=update_tag,
        _sub_resource_label="HarborRegistry",
        _sub_resource_id=registry_id,
    )


@timeit
def load_tags(
    neo4j_session: neo4j.Session,
    tags: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        HarborImageTagSchema(),
        tags,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(HarborImageTagSchema(), common_job_parameters).run(
        neo4j_session,
    )
    GraphJob.from_node_schema(HarborImageSchema(), common_job_parameters).run(
        neo4j_session,
    )
    GraphJob.from_matchlink(
        HarborRepositoryToImageMatchLink(),
        "HarborRegistry",
        common_job_parameters["REGISTRY_ID"],
        common_job_parameters["UPDATE_TAG"],
    ).run(neo4j_session)
