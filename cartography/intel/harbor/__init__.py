import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.config import Config
from cartography.intel.harbor import images
from cartography.intel.harbor import projects
from cartography.intel.harbor import repositories
from cartography.intel.harbor import sboms
from cartography.intel.harbor import vulnerabilities
from cartography.intel.harbor.client import HarborClient
from cartography.models.harbor.registry import HarborRegistrySchema
from cartography.util import batch
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Bound inventory writes and flush report rows between individual reports.
WRITE_BATCH_SIZE = 5000
# Images whose SBOM and report are fetched at the same time, and so the number of
# images whose documents are held in memory.
FETCH_WORKERS = 5


@timeit
def start_harbor_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.harbor_url:
        logger.info("Harbor import is not configured - skipping this module.")
        return

    client = HarborClient(
        config.harbor_url,
        config.harbor_username,
        config.harbor_password,
    )
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "REGISTRY_ID": client.registry_id,
    }
    sync(
        neo4j_session,
        client,
        config.update_tag,
        common_job_parameters,
        sync_sboms=config.harbor_sync_sboms,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: HarborClient,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    sync_sboms: bool = False,
) -> None:
    registry_id = client.registry_id
    info = client.get_system_info()
    load(
        neo4j_session,
        HarborRegistrySchema(),
        [
            {
                "id": registry_id,
                "url": client.base_url,
                "version": info.get("harbor_version"),
                "auth_mode": info.get("auth_mode"),
            },
        ],
        lastupdated=update_tag,
    )
    project_names = projects.sync(neo4j_session, client, update_tag)
    repository_names = repositories.sync(
        neo4j_session,
        client,
        project_names,
        update_tag,
    )
    image_count = _sync_images(
        neo4j_session,
        client,
        repository_names,
        update_tag,
        sync_sboms,
    )

    run_analysis_job(
        "harbor_finding_ontology_rating_migration.json",
        neo4j_session,
        common_job_parameters,
    )

    # Every read succeeded, so what was not seen is gone from Harbor.
    vulnerabilities.cleanup(neo4j_session, common_job_parameters)
    images.cleanup(neo4j_session, common_job_parameters)
    repositories.cleanup(neo4j_session, common_job_parameters)
    projects.cleanup(neo4j_session, common_job_parameters)
    logger.info(
        "Synced %d images from %d repositories in Harbor %s",
        image_count,
        len(repository_names),
        registry_id,
    )


def _sync_images(
    neo4j_session: neo4j.Session,
    client: HarborClient,
    repository_names: list[tuple[str, str]],
    update_tag: int,
    sync_sboms: bool,
) -> int:
    """
    Load the images, tags, and vulnerability reports of every repository, and
    return the number of distinct images.
    """
    registry_id = client.registry_id
    seen_digests: set[str] = set()
    scanned_digests: set[str] = set()
    pending_digests: set[str] = set()
    # Where to read the report and the SBOM of each image digest. A digest can be in
    # several repositories, and each of the two can be in a different one, so they
    # are read only after every repository is listed.
    report_sources: dict[str, tuple[str, str]] = {}
    sbom_sources: dict[str, tuple[str, str, str]] = {}

    image_rows: list[dict[str, Any]] = []
    repository_image_rows: list[dict[str, Any]] = []
    tag_rows: list[dict[str, Any]] = []

    def flush() -> None:
        images.load_images(neo4j_session, image_rows, registry_id, update_tag)
        images.load_repository_images(
            neo4j_session,
            repository_image_rows,
            registry_id,
            update_tag,
        )
        images.load_tags(neo4j_session, tag_rows, registry_id, update_tag)
        for rows in (image_rows, repository_image_rows, tag_rows):
            rows.clear()

    for project_name, repository_name in repository_names:
        for artifact in images.get(client, project_name, repository_name, sync_sboms):
            image = images.transform_image(registry_id, artifact)
            repository_image_rows.append(image)
            if images.should_load_image(image, seen_digests, scanned_digests):
                image_rows.append(image)
            if len(repository_image_rows) == WRITE_BATCH_SIZE:
                flush()

            for tag in images.transform_tags(registry_id, artifact):
                tag_rows.append(tag)
                if len(tag_rows) == WRITE_BATCH_SIZE:
                    flush()

            # A manifest list's report only merges those of its platform images.
            if image["type"] != "image":
                continue
            digest = image["digest"]
            if image.get("scan_status") == images.SCAN_SUCCEEDED:
                report_sources.setdefault(digest, (project_name, repository_name))
            else:
                pending_digests.add(digest)
            if image["sbom_digest"]:
                sbom_sources.setdefault(
                    digest,
                    (project_name, repository_name, image["sbom_digest"]),
                )
    flush()
    images.load_manifest_references(
        neo4j_session,
        registry_id,
        update_tag,
        WRITE_BATCH_SIZE,
    )

    pending_digests -= report_sources.keys()
    pending_digests |= _sync_reports(
        neo4j_session,
        client,
        report_sources,
        sbom_sources,
        update_tag,
    )
    vulnerabilities.refresh(
        neo4j_session,
        registry_id,
        pending_digests,
        update_tag,
    )
    return len(seen_digests)


def _sync_reports(
    neo4j_session: neo4j.Session,
    client: HarborClient,
    report_sources: dict[str, tuple[str, str]],
    sbom_sources: dict[str, tuple[str, str, str]],
    update_tag: int,
) -> set[str]:
    """
    Load the SBOM and the vulnerability report of each image. Return the digests
    whose report Harbor turned out not to have.
    """
    missing_reports: set[str] = set()
    findings: list[dict[str, Any]] = []
    packages: list[dict[str, Any]] = []
    fixes: list[dict[str, Any]] = []

    def flush() -> None:
        vulnerabilities.load_vulnerabilities(
            neo4j_session,
            findings,
            packages,
            fixes,
            client.registry_id,
            update_tag,
        )
        for rows in (findings, packages, fixes):
            rows.clear()

    def fetch(digest: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        sbom = report = None
        if digest in sbom_sources:
            sbom = sboms.get(client, *sbom_sources[digest])
        if digest in report_sources:
            report = vulnerabilities.get(client, *report_sources[digest], digest)
        return sbom, report

    # A dict keeps the order and drops the duplicates.
    all_digests = {**report_sources, **sbom_sources}
    with ThreadPoolExecutor(max_workers=FETCH_WORKERS) as executor:
        for digests in batch(all_digests, size=FETCH_WORKERS):
            # Only the requests run in threads. The Neo4j session isn't thread-safe.
            for digest, (sbom, report) in zip(digests, executor.map(fetch, digests)):
                image_id = f"{client.registry_id}@{digest}"
                sbom_packages: list[dict[str, Any]] = []
                if sbom is not None:
                    sbom_packages = sboms.transform(client.registry_id, sbom)
                elif digest in sbom_sources:
                    sbom_packages = sboms.get_last_known_packages(
                        neo4j_session,
                        image_id,
                    )
                packages.extend(
                    {**package, "image_id": image_id} for package in sbom_packages
                )
                if report is not None:
                    image_findings, image_packages, image_fixes = (
                        vulnerabilities.transform(
                            client.registry_id,
                            image_id,
                            report,
                            sboms.index_by_name_and_version(sbom_packages),
                        )
                    )
                    findings.extend(image_findings)
                    packages.extend(image_packages)
                    fixes.extend(image_fixes)
                elif digest in report_sources:
                    missing_reports.add(digest)
                if len(packages) >= WRITE_BATCH_SIZE:
                    flush()
    flush()
    return missing_reports
