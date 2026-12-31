import logging
import re
from typing import Any
from urllib.parse import urlparse

import boto3
from neo4j import Session

from cartography.client.core.tx import read_list_of_values_tx
from cartography.config import Config
from cartography.intel.common.object_store import filter_report_refs
from cartography.intel.common.object_store import LocalReportReader
from cartography.intel.common.object_store import ObjectStoreError
from cartography.intel.common.object_store import read_json_report
from cartography.intel.common.object_store import ReportReader
from cartography.intel.common.object_store import S3BucketReader
from cartography.intel.common.report_reader_builder import (
    build_report_reader_for_source,
)
from cartography.intel.common.report_source import parse_report_source
from cartography.intel.trivy.scanner import cleanup
from cartography.intel.trivy.scanner import cleanup_filesystem_snapshot_relationships
from cartography.intel.trivy.scanner import cleanup_image_relationships
from cartography.intel.trivy.scanner import sync_single_filesystem_snapshot
from cartography.intel.trivy.scanner import sync_single_image
from cartography.stats import get_stats_client
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client("trivy.scanner")


def _get_image_digests(neo4j_session: Session) -> set[str]:
    """
    Return the digest of every ontology Image. Trivy findings and packages attach
    to an Image by digest, so a report whose digest is in this set has a target
    in the graph whichever registry module loaded it.
    """
    return set(
        neo4j_session.execute_read(
            read_list_of_values_tx,
            """
            MATCH (img:Image)
            WHERE img._ont_digest IS NOT NULL
            RETURN DISTINCT img._ont_digest
            """,
        )
    )


def _get_report_image_digest(metadata: dict[str, Any]) -> str | None:
    """Return the digest an image report attaches to, from its first RepoDigest."""
    repo_digests = metadata.get("RepoDigests") or []
    if not repo_digests:
        return None
    _, _, digest = repo_digests[0].partition("@")
    return digest.strip() or None


def _normalize_repository(value: str) -> str:
    repository = value.strip().rstrip("/")
    if repository.endswith(".git"):
        repository = repository[:-4]

    if "://" in repository:
        repository = urlparse(repository).path
    elif repository.startswith("git@") and ":" in repository:
        repository = repository.split(":", 1)[1]

    return repository.strip("/").lower()


def _get_filesystem_scan_targets(
    neo4j_session: Session,
) -> dict[tuple[str, str, str | None], list[str]]:
    """Return source repository, revision, and root mapped to snapshot IDs."""
    result = neo4j_session.run(
        """
        MATCH (snapshot:FilesystemSnapshot)
        WHERE snapshot.source_repo IS NOT NULL
          AND snapshot.source_revision IS NOT NULL
        RETURN snapshot.id AS id,
               snapshot.source_repo AS repository,
               snapshot.source_revision AS revision,
               snapshot.root_directory AS root_directory
        """,
    )
    targets: dict[tuple[str, str, str | None], list[str]] = {}
    for record in result:
        repository = _normalize_repository(record["repository"])
        revision = record["revision"].lower()
        root_directory = (record["root_directory"] or "").strip("/") or None
        targets.setdefault((repository, revision, root_directory), []).append(
            record["id"]
        )
    return targets


def _get_rootfs_scan_targets(neo4j_session: Session) -> dict[str, bool]:
    """Return root filesystem targets on compute instances and whether each has scan data."""
    result = neo4j_session.run(
        """
        MATCH (:ComputeInstance)-[:SCANNED_AS]->(snapshot:FilesystemSnapshot)
        WHERE snapshot._ont_kind = "rootfs"
        RETURN DISTINCT snapshot.id AS id,
               EXISTS { (snapshot)<-[:AFFECTS|DEPLOYED]-() } AS scanned
        """,
    )
    return {record["id"]: record["scanned"] for record in result}


def _prepare_trivy_data(
    trivy_data: dict[str, Any],
    image_digests: set[str],
    filesystem_targets: dict[tuple[str, str, str | None], list[str]],
    rootfs_targets: set[str],
    source: str,
) -> tuple[dict[str, Any], str | None, list[str]] | None:
    """
    Return the report and its matching image or filesystem snapshot targets.
    """

    metadata = trivy_data.get("Metadata") or {}
    artifact_type = trivy_data.get("ArtifactType")
    if artifact_type == "vm":
        # ArtifactName identifies a temporary disk snapshot. The scan producer
        # must stamp the stable graph target ID before publishing the report.
        snapshot_id = (
            metadata.get("FilesystemSnapshotId") if isinstance(metadata, dict) else None
        )
        if not isinstance(snapshot_id, str) or not snapshot_id:
            logger.warning(
                "Skipping Trivy VM report %s: Metadata.FilesystemSnapshotId "
                "must be a non-empty string.",
                source,
            )
            return None
        if snapshot_id not in rootfs_targets:
            logger.warning(
                "Skipping Trivy VM report %s: no rootfs scan target %s "
                "attached to a ComputeInstance was found in the graph.",
                source,
                snapshot_id,
            )
            return None
        return trivy_data, None, [snapshot_id]

    image_digest = _get_report_image_digest(metadata)
    if image_digest in image_digests:
        artifact_name = (trivy_data.get("ArtifactName") or "").strip()
        return trivy_data, artifact_name or image_digest, []
    if artifact_type == "container_image" and image_digest is None:
        logger.warning(
            "Skipping Trivy image report %s: Metadata.RepoDigests has no digest "
            "to match an image by.",
            source,
        )
        return None

    repo_url = metadata.get("RepoURL")
    revision = metadata.get("Commit")
    root_directory = metadata.get("RootDirectory")
    if (
        artifact_type in {"filesystem", "repository"}
        and isinstance(repo_url, str)
        and isinstance(revision, str)
        and re.fullmatch(r"[0-9a-fA-F]{40}", revision)
    ):
        repository_key = _normalize_repository(repo_url)
        revision_key = revision.lower()
        if isinstance(root_directory, str):
            root_key = root_directory.strip("/") or None
            snapshot_ids = filesystem_targets.get(
                (repository_key, revision_key, root_key),
                [],
            )
        else:
            # Reports without a root predate this discriminator and represent
            # the whole repository, so retain the existing broad match.
            snapshot_ids = [
                snapshot_id
                for (repository, commit, _), ids in filesystem_targets.items()
                if repository == repository_key and commit == revision_key
                for snapshot_id in ids
            ]
        if snapshot_ids:
            return trivy_data, None, snapshot_ids

    logger.debug(
        "Skipping Trivy results for %s because no matching scan target was found in the graph",
        source,
    )
    return None


@timeit
def sync_trivy_from_report_reader(
    neo4j_session: Session,
    reader: ReportReader,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    """
    Sync Trivy reports for container images, source filesystems, and VM root filesystems.

    Args:
        neo4j_session: Neo4j session for database operations
        reader: Reader for listing and fetching reports
        update_tag: Update tag for tracking
        common_job_parameters: Common job parameters for cleanup
    """
    logger.info("Using Trivy scan results from %s", reader.source_uri)

    image_digests = _get_image_digests(neo4j_session)
    filesystem_targets = _get_filesystem_scan_targets(neo4j_session)
    rootfs_targets = _get_rootfs_scan_targets(neo4j_session)
    json_files = filter_report_refs(
        reader.list_reports(),
        suffix=".json",
    )

    if len(json_files) == 0:
        logger.error(
            f"Trivy sync was configured, but there are no json scan results in {reader.source_uri}. "
            "Skipping Trivy sync to avoid potential data loss. "
            "Please check the configured source. We expect the json files to be named "
            "`<image_uri>.json` and to be in the configured report source. If the source is "
            "a folder, it MUST end with a trailing slash '/'. "
        )
        raise ValueError("No json scan results found in report source.")

    logger.info("Processing %d Trivy result files from report source", len(json_files))
    failed_report_count = 0
    processed_reports = 0
    processed_source_reports = 0
    processed_rootfs_reports = 0
    processed_image_reports = 0
    for ref in json_files:
        logger.debug(
            "Reading scan results from report source: %s",
            ref.uri,
        )
        try:
            trivy_data = read_json_report(reader, ref)
        except ObjectStoreError as exc:
            logger.error("Failed to read Trivy data from %s: %s", ref.uri, exc)
            failed_report_count += 1
            continue

        prepared = _prepare_trivy_data(
            trivy_data,
            image_digests=image_digests,
            filesystem_targets=filesystem_targets,
            rootfs_targets=set(rootfs_targets),
            source=ref.uri,
        )
        if prepared is None:
            continue

        prepared_data, image_ref, filesystem_snapshot_ids = prepared
        if image_ref:
            sync_single_image(
                neo4j_session,
                prepared_data,
                image_ref,
                update_tag,
            )
            processed_image_reports += 1
        else:
            sync_single_filesystem_snapshot(
                neo4j_session,
                prepared_data,
                filesystem_snapshot_ids,
                ref.uri,
                update_tag,
            )
            if prepared_data.get("ArtifactType") == "vm":
                processed_rootfs_reports += 1
            else:
                processed_source_reports += 1
        processed_reports += 1

    if failed_report_count:
        logger.warning(
            "Skipping Trivy cleanup because %d report(s) failed to read or parse.",
            failed_report_count,
        )
        return

    if processed_reports == 0:
        logger.warning(
            "Skipping Trivy cleanup because no reports were ingested.",
        )
        return

    source_snapshot_ids = sorted(
        snapshot_id for ids in filesystem_targets.values() for snapshot_id in ids
    )
    scanned_rootfs_ids = sorted(
        snapshot_id for snapshot_id, scanned in rootfs_targets.items() if scanned
    )
    # Results for a report family absent from this batch were not re-checked, so
    # they are kept rather than treated as stale.
    keep_images = bool(image_digests) and processed_image_reports == 0
    keep_sources = bool(source_snapshot_ids) and processed_source_reports == 0
    keep_rootfs = bool(scanned_rootfs_ids) and processed_rootfs_reports == 0
    if not (keep_images or keep_sources or keep_rootfs):
        cleanup(neo4j_session, common_job_parameters)
        return

    logger.warning(
        "Limiting Trivy cleanup to report types in this batch. Preserving "
        "image results: %s, source filesystem results: %s, VM results: %s.",
        keep_images,
        keep_sources,
        keep_rootfs,
    )
    if not keep_images:
        cleanup_image_relationships(neo4j_session, update_tag)
    if not (keep_sources or keep_rootfs):
        cleanup_filesystem_snapshot_relationships(neo4j_session, update_tag)
        return
    snapshot_ids = scanned_rootfs_ids if keep_sources else source_snapshot_ids
    if not (keep_sources and keep_rootfs) and snapshot_ids:
        cleanup_filesystem_snapshot_relationships(
            neo4j_session,
            update_tag,
            snapshot_ids=snapshot_ids,
        )


@timeit
def sync_trivy_from_s3(
    neo4j_session: Session,
    trivy_s3_bucket: str,
    trivy_s3_prefix: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    boto3_session: boto3.Session,
) -> None:
    # DEPRECATED: sync_trivy_from_s3() will be removed in v1.0.0.
    with S3BucketReader(
        boto3_session,
        trivy_s3_bucket,
        trivy_s3_prefix,
    ) as reader:
        sync_trivy_from_report_reader(
            neo4j_session,
            reader=reader,
            update_tag=update_tag,
            common_job_parameters=common_job_parameters,
        )


@timeit
def sync_trivy_from_dir(
    neo4j_session: Session,
    results_dir: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    """Sync Trivy scan results from local files for container images (ECR, GCP, and GitLab)."""
    # DEPRECATED: sync_trivy_from_dir() will be removed in v1.0.0.
    sync_trivy_from_report_reader(
        neo4j_session,
        LocalReportReader(results_dir),
        update_tag,
        common_job_parameters,
    )


@timeit
def start_trivy_ingestion(neo4j_session: Session, config: Config) -> None:
    """Start Trivy scan ingestion from cloud object stores or local files.

    Args:
        neo4j_session: Neo4j session for database operations
        config: Configuration object containing S3 or directory paths
    """
    if not config.trivy_source:
        logger.info("Trivy configuration not provided. Skipping Trivy ingestion.")
        return

    source = parse_report_source(config.trivy_source)
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
    }
    with build_report_reader_for_source(
        source,
        config=config,
    ) as reader:
        sync_trivy_from_report_reader(
            neo4j_session,
            reader=reader,
            update_tag=config.update_tag,
            common_job_parameters=common_job_parameters,
        )

    # Support other Trivy resource types here e.g. if Google Cloud has images.
