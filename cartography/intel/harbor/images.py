import logging
from collections.abc import Iterable
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.sboms import find_sbom_digest
from cartography.intel.harbor.util import is_not_found
from cartography.intel.harbor.util import optional_time
from cartography.intel.supply_chain import extract_provenance_from_oci_config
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
) -> list[dict[str, Any]]:
    """
    Return the images and manifest lists of one repository, or an empty list when
    the repository was deleted after Cartography listed it.
    """
    try:
        return [
            artifact
            for page in client.list_artifacts(
                project_name,
                repository_name,
                with_accessories,
            )
            for artifact in page
            if _is_image_or_manifest_list(artifact)
        ]
    except requests.HTTPError as e:
        if not is_not_found(e):
            raise
        logger.warning(
            "Harbor repository %s/%s is gone; skipping its images.",
            project_name,
            repository_name,
        )
        return []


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


def transform_images(
    registry_id: str,
    artifacts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Return one row for each artifact of one repository. Platform images come
    before manifest lists, so that `CONTAINS_IMAGE` finds them.
    """
    # Harbor reports the variant only on the manifest list's reference.
    variants = {
        reference["child_digest"]: (reference.get("platform") or {}).get("variant")
        for artifact in artifacts
        for reference in artifact.get("references") or []
    }
    images: list[dict[str, Any]] = []
    for artifact in artifacts:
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
            image["type"] = "manifest_list"
            image["child_image_digests"] = [
                reference["child_digest"]
                for reference in artifact.get("references") or []
                if not _is_attestation(reference)
            ]
        else:
            # `extra_attrs` holds the fields that Harbor keeps from the image
            # config, in the config's own layout.
            config = artifact.get("extra_attrs") or {}
            image.update(
                {
                    "type": "image",
                    "architecture": config.get("architecture") or None,
                    "os": config.get("os") or None,
                    "variant": variants.get(digest) or None,
                    "created": optional_time(config.get("created")),
                    **extract_provenance_from_oci_config(
                        config,
                        artifact.get("annotations"),
                    ),
                },
            )
        images.append(image)
    return sorted(images, key=lambda image: image["type"])


def transform_tags(
    registry_id: str,
    artifacts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "uri": f"{registry_id}/{artifact['repository_name']}:{tag['name']}",
            "name": tag["name"],
            "repository_uri": f"{registry_id}/{artifact['repository_name']}",
            "digest": artifact["digest"],
            "immutable": tag.get("immutable"),
            "push_time": optional_time(tag.get("push_time")),
            "pull_time": optional_time(tag.get("pull_time")),
        }
        for artifact in artifacts
        for tag in artifact.get("tags") or []
    ]


def select_image_rows(
    images: Iterable[dict[str, Any]],
    seen_digests: set[str],
    scanned_digests: set[str],
) -> list[dict[str, Any]]:
    """
    Return one row per digest. The same digest can be in several repositories,
    and only some of their projects may have a scan result for it, so a row with
    a result replaces an earlier one without.
    """
    selected: list[dict[str, Any]] = []
    for image in images:
        digest = image["digest"]
        has_result = image.get("scan_status") == SCAN_SUCCEEDED
        if digest in seen_digests and (not has_result or digest in scanned_digests):
            continue
        seen_digests.add(digest)
        if has_result:
            scanned_digests.add(digest)
        selected.append(image)
    return selected


@timeit
def load_images(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        HarborImageSchema(),
        images,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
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
