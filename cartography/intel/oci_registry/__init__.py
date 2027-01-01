import logging
from typing import Any

import neo4j
from requests import HTTPError

from cartography.client.core.tx import load
from cartography.config import Config
from cartography.helpers import batch
from cartography.intel.oci_registry import images
from cartography.intel.oci_registry import repositories
from cartography.intel.oci_registry import tags
from cartography.intel.oci_registry.client import OCIRegistryAuthenticationError
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.models.oci_registry.registry import OCIRegistrySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Tags, manifests, and configs are read and written one batch of repositories at
# a time, so a large registry never holds every manifest in memory at once.
REPOSITORY_BATCH_SIZE = 100


def _skippable_status(error: HTTPError) -> int | None:
    response = error.response
    if response is None or isinstance(error, OCIRegistryAuthenticationError):
        return None
    if response.status_code in (401, 403, 404):
        return response.status_code
    if response.status_code == 400:
        try:
            body = response.json()
        except ValueError:
            return None
        errors = body.get("errors") if isinstance(body, dict) else None
        if (
            isinstance(errors, list)
            and errors
            and all(
                isinstance(item, dict) and item.get("code") == "NAME_INVALID"
                for item in errors
            )
        ):
            return response.status_code
    return None


@timeit
def start_oci_registry_ingestion(
    neo4j_session: neo4j.Session,
    config: Config,
) -> None:
    if not config.oci_registry_url:
        logger.info("OCI registry import is not configured - skipping this module.")
        return

    client = OCIRegistryClient(
        config.oci_registry_url,
        config.oci_registry_username,
        config.oci_registry_password,
    )
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "REGISTRY_ID": client.registry_id,
    }
    sync(
        neo4j_session,
        client,
        config.oci_registry_repositories,
        config.update_tag,
        common_job_parameters,
        allow_partial=config.oci_registry_allow_partial,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: OCIRegistryClient,
    configured_repositories: list[str] | None,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    *,
    allow_partial: bool = False,
) -> None:
    registry_id = client.registry_id
    load(
        neo4j_session,
        OCIRegistrySchema(),
        [{"id": registry_id, "url": client.base_url}],
        lastupdated=update_tag,
    )
    repository_names = repositories.sync(
        neo4j_session,
        client,
        configured_repositories,
        update_tag,
        defer_writes=allow_partial,
    )

    skip_digests = images.get_complete_digests(neo4j_session, registry_id)
    seen_digests: set[str] = set()
    observed_and_skipped: set[str] = set()
    skipped_repositories = 0
    for repository_batch in batch(repository_names, size=REPOSITORY_BATCH_SIZE):
        raw_tags: list[dict[str, Any]] = []
        manifests: list[dict[str, Any]] = []
        readable_repositories = []
        for repository in repository_batch:
            if allow_partial and not repositories.is_valid_name(repository):
                logger.warning(
                    "Skipping invalid OCI repository name %r in %s.",
                    repository,
                    registry_id,
                )
                skipped_repositories += 1
                continue
            try:
                repository_tags = tags.get(client, repository)
                repository_manifests = images.get_manifests(
                    client,
                    repository,
                    (tag["digest"] for tag in repository_tags),
                    skip_digests,
                    seen_digests,
                    observed_and_skipped,
                )
            except HTTPError as exc:
                if not allow_partial or (status := _skippable_status(exc)) is None:
                    raise
                logger.warning(
                    "Skipping unreadable OCI repository %s/%s (HTTP %s).",
                    registry_id,
                    repository,
                    status,
                )
                skipped_repositories += 1
                continue
            manifests.extend(repository_manifests)
            raw_tags.extend(repository_tags)
            readable_repositories.append(repository)
        if not readable_repositories:
            continue
        if allow_partial:
            repositories.load_repositories(
                neo4j_session,
                repositories.transform(registry_id, readable_repositories),
                registry_id,
                update_tag,
            )
        images.load_images_and_layers(
            neo4j_session,
            images.transform_images(registry_id, manifests),
            images.transform_layers(registry_id, manifests),
            registry_id,
            update_tag,
        )
        # A tag on a Helm chart or another non-image artifact has no image to
        # point to, so only tags on images and manifest lists are recorded.
        tags.load_tags(
            neo4j_session,
            tags.transform(
                registry_id,
                [tag for tag in raw_tags if tag["digest"] in seen_digests],
            ),
            registry_id,
            update_tag,
        )

    synced_repositories = len(repository_names) - skipped_repositories
    if skipped_repositories and not synced_repositories:
        raise RuntimeError(
            f"No repositories could be synced in OCI registry {registry_id}. "
            "Check the repository names and credentials. Skipping cleanup.",
        )

    images.refresh_skipped(
        neo4j_session,
        registry_id,
        observed_and_skipped,
        update_tag,
    )
    if skipped_repositories:
        logger.warning(
            "OCI registry %s inventory is partial. Skipping cleanup because %d repositories could not be synced.",
            registry_id,
            skipped_repositories,
        )
    else:
        tags.cleanup(neo4j_session, common_job_parameters)
        images.cleanup(neo4j_session, common_job_parameters)
        repositories.cleanup(neo4j_session, common_job_parameters)
    logger.info(
        "Synced %d images from %d repositories in OCI registry %s",
        len(seen_digests),
        synced_repositories,
        registry_id,
    )
