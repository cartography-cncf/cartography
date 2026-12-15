import base64
import logging
from typing import Any

import neo4j
import requests

from cartography.analysis.ontology.analysis import SUPPLY_CHAIN_SOURCE_FILE
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.graph.job import GraphJob
from cartography.intel.github.util import call_github_rest_api
from cartography.intel.github.util import get_retry_sleep_seconds_for_http_error
from cartography.intel.github.util import github_org_url
from cartography.intel.github.util import rest_api_base_url
from cartography.intel.supply_chain import ContainerImage
from cartography.intel.supply_chain import convert_layer_history_records
from cartography.intel.supply_chain import DOCKERFILE_MATCH_ELIGIBILITY
from cartography.intel.supply_chain import get_unmatched_gcp_images_with_history
from cartography.intel.supply_chain import get_unmatched_scaleway_images_with_history
from cartography.intel.supply_chain import match_images_to_dockerfiles
from cartography.intel.supply_chain import parse_dockerfile_info
from cartography.intel.supply_chain import transform_matches_for_matchlink
from cartography.models.github.packaged_matchlink import (
    GitHubRepoDockerfilePackagedFromMatchLink,
)
from cartography.models.github.packaged_matchlink import (
    GitHubRepoPackageOwnerPackagedFromMatchLink,
)
from cartography.models.github.packaged_matchlink import (
    GitHubRepoProvenancePackagedFromMatchLink,
)
from cartography.models.github.packaged_matchlink import (
    ImagePackagedByWorkflowMatchLink,
)
from cartography.util import run_analysis_job
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)

_DEFAULT_IMAGE_LIMIT: int | None = None
_DEFAULT_MIN_MATCH_CONFIDENCE: float = 0.5

# Confidence applied to the package-owner fallback (GHCR HAS_PACKAGE -> repo).
# The link is deterministic (one repo per package per the GitHub API) but the
# repo isn't guaranteed to be the build source — it's the repo that owns the
# package, which usually but not always matches the build source.
_PACKAGE_OWNER_FALLBACK_CONFIDENCE: float = 0.6


def _get_unmatched_ghcr_image_owner_repos(
    neo4j_session: neo4j.Session,
    org_url: str,
    update_tag: int,
) -> list[dict[str, Any]]:
    """
    Return ``[{image_digest, repo_url}, ...]`` for every GHCR image of the
    organization at ``org_url`` that has no ``PACKAGED_FROM`` relationship after the
    higher-confidence steps ran, but whose owning ``GitHubPackage`` has a
    single ``HAS_PACKAGE`` link back to a ``GitHubRepository``.
    """
    # Filter on the generic ``Image`` label so manifest lists (multi-arch
    # indexes) are excluded — only platform-specific images claim a build repo.
    # Match against PACKAGED_FROM relationships from THIS run only (lastupdated
    # = update_tag); stale rels from previous runs must not block the fallback,
    # they will be reaped by the cleanup that runs after this step.
    query = """
    MATCH (org:GitHubOrganization {id: $org_url})-[:RESOURCE]->(img:GitHubContainerImage)
    WHERE img:Image
      AND NOT exists((img)-[:PACKAGED_FROM {lastupdated: $update_tag}]->())
    MATCH (pkg:GitHubPackage)-[:HAS_IMAGE]->(img)
    MATCH (repo:GitHubRepository)-[:HAS_PACKAGE]->(pkg)
    WITH img, collect(DISTINCT repo.id) AS repo_ids
    WHERE size(repo_ids) = 1
    RETURN img.digest AS image_digest, repo_ids[0] AS repo_url
    """
    result = neo4j_session.execute_read(
        read_list_of_dicts_tx, query, org_url=org_url, update_tag=update_tag
    )
    return [
        {"image_digest": record["image_digest"], "repo_url": record["repo_url"]}
        for record in result
        if record["image_digest"] and record["repo_url"]
    ]


@timeit
def get_unmatched_container_images_with_history(
    neo4j_session: neo4j.Session,
    org_url: str,
    update_tag: int,
    limit: int | None = None,
) -> list[ContainerImage]:
    """
    Query container images not yet matched by provenance in this sync iteration.

    Uses the generic ontology labels (Image, ImageTag, ImageLayer, ContainerRegistry)
    which work across different registries (ECR, GCR, etc.).

    Returns one image per registry repository (preferring 'latest' tag, then most recently pushed).
    Excludes images that:
    - Already have a PACKAGED_FROM created in this sync iteration (by provenance matching)
    - Already claimed by a different GitHub organization (prevents cross-org duplication
      and cleanup issues when orgs don't run at the same time)
    - Have a provenance PACKAGED_FROM, or a source_uri naming a known repository

    :param neo4j_session: Neo4j session
    :param org_url: The GitHub organization's URL, which scopes its PACKAGED_FROM links
    :param update_tag: The current sync update tag
    :param limit: Optional limit on number of images to return
    :return: List of ContainerImage objects with layer history populated
    """
    query = (
        """
        // A tag names a multi-platform image's manifest list, one hop above its images.
        MATCH (img:Image)<-[:CONTAINS_IMAGE*0..1]-()<-[:IMAGE]-(repo_img:ImageTag)<-[:REPO_IMAGE]-(repo:ContainerRegistry)
        WHERE img.layer_diff_ids IS NOT NULL
          AND size(img.layer_diff_ids) > 0
          AND NOT exists((img)-[:PACKAGED_FROM {lastupdated: $update_tag}]->())
"""
        + DOCKERFILE_MATCH_ELIGIBILITY
        + """
          AND (
              NOT exists((img)-[:PACKAGED_FROM {_sub_resource_label: 'GitHubOrganization'}]->())
              OR exists((img)-[:PACKAGED_FROM {_sub_resource_id: $org_url}]->())
          )
        // Retain one candidate per repository; DESC timestamps put nulls first.
        WITH repo, max([
            CASE WHEN repo_img.tag = 'latest' THEN 1 ELSE 0 END,
            repo_img.image_pushed_at IS NULL,
            repo_img.image_pushed_at,
            // A multi-platform tag ties on its platform images; pick one by a
            // stable property, not node order, so the link doesn't move between syncs.
            coalesce(img.architecture = 'amd64', false),
            coalesce(img.digest, ''),
            img, repo_img
        ]) AS selected
        WITH repo, selected[5] AS img, selected[6] AS repo_img
    """
    )

    if limit is not None:
        query += f"        ORDER BY coalesce(repo.uri, img.digest)\n        LIMIT {int(limit)}\n"

    query += """
        // Aggregate one image at a time, including when no limit is set.
        CALL {
            WITH img
            UNWIND range(0, size(img.layer_diff_ids) - 1) AS idx
            WITH img.layer_diff_ids[idx] AS diff_id, idx
            OPTIONAL MATCH (layer:ImageLayer {id: diff_id})
            WITH idx, {
                diff_id: diff_id,
                history: layer.history,
                is_empty: layer.is_empty
            } AS layer_info
            ORDER BY idx
            RETURN collect(layer_info) AS layer_history
        }
        RETURN
            img.digest AS digest,
            repo_img.uri AS uri,
            repo.uri AS repo_uri,
            repo.name AS repo_name,
            repo_img.tag AS tag,
            img.layer_diff_ids AS layer_diff_ids,
            img.type AS type,
            img.architecture AS architecture,
            img.os AS os,
            layer_history
    """

    result = neo4j_session.execute_read(
        read_list_of_dicts_tx, query, update_tag=update_tag, org_url=org_url
    )
    images = []

    for record in result:
        layer_history = convert_layer_history_records(record["layer_history"])

        images.append(
            ContainerImage(
                digest=record["digest"],
                uri=record["uri"] or "",
                registry_id=record["repo_uri"] or None,
                display_name=record["repo_name"] or None,
                tag=record["tag"],
                layer_diff_ids=record["layer_diff_ids"] or [],
                image_type=record["type"],
                architecture=record["architecture"],
                os=record["os"],
                layer_history=layer_history,
            )
        )

    logger.info(
        "Found %d container images with layer history (one per repository)",
        len(images),
    )
    return images


@timeit
def search_dockerfiles_in_org(
    token: str,
    org: str,
    base_url: str = "https://api.github.com",
) -> list[dict[str, Any]]:
    """
    Search for all Dockerfile-related files in an organization using GitHub Code Search API.

    This performs a single org-wide search instead of per-repo queries, which is more
    efficient and reduces API rate limit consumption.

    The search is case-insensitive and matches files containing "dockerfile" in the name.
    This includes: Dockerfile, dockerfile, DOCKERFILE, Dockerfile.*, *.dockerfile, etc.

    :param token: The GitHub API token
    :param org: The organization name
    :param base_url: The base URL for the GitHub API
    :return: List of file items from the search results (with pagination)
    """
    query = f"filename:dockerfile org:{org}"

    all_items: list[dict[str, Any]] = []
    page = 1
    max_pages = 10  # GitHub limits to 1000 results (10 pages * 100 per_page)

    while page <= max_pages:
        params = {
            "q": query,
            "per_page": 100,
            "page": page,
        }

        try:
            response = call_github_rest_api("/search/code", token, base_url, params)
            items: list[dict[str, Any]] = response.get("items", [])
            all_items.extend(items)

            # Check if there are more pages
            total_count = response.get("total_count", 0)
            if len(all_items) >= total_count or len(items) < 100:
                break

            page += 1

        except requests.exceptions.HTTPError as e:
            status = e.response.status_code if e.response is not None else None
            if status == 422:
                logger.debug(
                    "Search validation error for org %s (may have no results): %s",
                    org,
                    status,
                )
                break
            # A 403 or 404 that is not a rate limit means the credential lacks the
            # contents permission or a proxy blocks code search. Rate limits and
            # outages still propagate so they never look like an empty org.
            if (
                status in (403, 404)
                and get_retry_sleep_seconds_for_http_error(e, 1) is None
            ):
                logger.warning(
                    "Skipping Dockerfile search for org %s: GitHub code search "
                    "returned HTTP %s. The credential may lack the contents "
                    "permission, or a proxy blocks code search.",
                    org,
                    status,
                )
                return []
            raise

    logger.info("Found %d dockerfile(s) in org %s", len(all_items), org)
    return all_items


def get_file_content(
    token: str,
    owner: str,
    repo: str,
    path: str,
    ref: str = "HEAD",
    base_url: str = "https://api.github.com",
) -> str | None:
    """
    Download the content of a file from a GitHub repository using the Contents API.

    :param token: The GitHub API token
    :param owner: The repository owner
    :param repo: The repository name
    :param path: The path to the file within the repository
    :param ref: The git reference (branch, tag, or commit SHA) to get the file from
    :param base_url: The base URL for the GitHub API
    :return: The file content as a string, or None if retrieval fails
    """
    endpoint = f"/repos/{owner}/{repo}/contents/{path}"
    params = {"ref": ref}

    try:
        response = call_github_rest_api(endpoint, token, base_url, params)

        # The content is base64 encoded
        if response.get("encoding") == "base64":
            content_b64 = response.get("content", "")
            # GitHub returns content with newlines for readability, remove them
            content_b64 = content_b64.replace("\n", "")
            content = base64.b64decode(content_b64).decode("utf-8")
            return content

        # If not base64 encoded, try to get raw content
        return response.get("content")

    except requests.exceptions.HTTPError as e:
        # 404: File not found, 403: No access, 422: Validation error
        # Note: 429 (rate limit) should propagate to trigger retry/failure
        if e.response is not None and e.response.status_code in (403, 404, 422):
            logger.debug(
                "Cannot fetch file %s/%s/%s: %d",
                owner,
                repo,
                path,
                e.response.status_code,
            )
            return None
        raise


def _extract_repo_info(
    repo: dict[str, Any],
) -> tuple[str | None, str | None, str | None]:
    """Extract owner, repo_name, and repo_url from a repository dict."""
    owner = None
    repo_name = None
    repo_url = None

    if isinstance(repo.get("owner"), dict):
        owner = repo["owner"].get("login")
    elif "nameWithOwner" in repo:
        name_with_owner = repo["nameWithOwner"]
        if "/" in name_with_owner:
            owner = name_with_owner.split("/")[0]

    repo_name = repo.get("name")
    repo_url = repo.get("url")

    return owner, repo_name, repo_url


def _build_dockerfile_info(
    item: dict[str, Any],
    content: str,
    repo_url: str | None,
    full_name: str,
) -> dict[str, Any] | None:
    """Build dockerfile info dict with parsed content."""
    path = item.get("path", "")

    info = parse_dockerfile_info(content, path, full_name)
    if info is None:
        return None
    info["repo_url"] = repo_url
    info["repo_name"] = full_name
    info["sha"] = item.get("sha")
    info["html_url"] = item.get("html_url")
    # Used by the shared matching algorithm
    info["source_repo_id"] = repo_url
    return info


@timeit
def get_dockerfiles_for_repos(
    token: str,
    repos: list[dict[str, Any]],
    org: str,
    base_url: str = "https://api.github.com",
) -> list[dict[str, Any]]:
    """
    Search and download Dockerfiles for a list of repositories using org-wide search.

    :param token: The GitHub API token
    :param repos: List of repository dictionaries (from GitHub API or transformed data)
    :param org: Organization name for org-wide search
    :param base_url: The base URL for the GitHub API
    :return: List of dictionaries containing repo info, file path, and content
    """
    if not repos:
        return []

    repo_info_map: dict[str, tuple[str, str, str | None]] = {}

    for repo in repos:
        owner, repo_name, repo_url = _extract_repo_info(repo)
        if not owner or not repo_name:
            continue
        full_name = f"{owner}/{repo_name}"
        repo_info_map[full_name] = (owner, repo_name, repo_url)

    if not repo_info_map:
        logger.warning("No valid repositories found")
        return []

    dockerfile_items = search_dockerfiles_in_org(token, org, base_url)

    items_by_repo: dict[str, list[dict[str, Any]]] = {}
    for item in dockerfile_items:
        repo_info = item.get("repository", {})
        full_name = repo_info.get("full_name", "")
        if full_name in repo_info_map:
            items_by_repo.setdefault(full_name, []).append(item)

    all_dockerfiles: list[dict[str, Any]] = []
    for full_name, items in items_by_repo.items():
        owner, repo_name, repo_url = repo_info_map[full_name]
        for item in items:
            path = item.get("path")
            if not path:
                continue
            content = get_file_content(token, owner, repo_name, path, base_url=base_url)
            if content:
                dockerfile_info = _build_dockerfile_info(
                    item, content, repo_url, full_name
                )
                if dockerfile_info is not None:
                    all_dockerfiles.append(dockerfile_info)

    logger.info(
        "Retrieved %d dockerfile(s) from %d repositories",
        len(all_dockerfiles),
        len(repo_info_map),
    )
    return all_dockerfiles


def migrate_login_scoped_links(
    neo4j_session: neo4j.Session,
    organization: str,
    org_url: str,
) -> None:
    # DEPRECATED: moves the PACKAGED_BY and PACKAGED_FROM links that earlier versions
    # scoped by the organization's login. Remove in v1.0.0.
    run_analysis_job(
        "github_supply_chain_scope_migration.json",
        neo4j_session,
        {
            "ORGANIZATION": organization,
            "org_url": org_url,
            "host_url": org_url.rsplit("/", 1)[0] + "/",
        },
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    token: str,
    api_url: str,
    organization: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    repos: list[dict[str, Any]],
    workflows: list[dict[str, Any]] | None = None,
    image_limit: int | None = _DEFAULT_IMAGE_LIMIT,
    min_match_confidence: float = _DEFAULT_MIN_MATCH_CONFIDENCE,
    org_url: str | None = None,
) -> None:
    """
    Sync supply chain relationships for a GitHub organization.

    Uses a four-stage matching approach:
    1. PACKAGED_BY: Workflow provenance (Image -> GitHubWorkflow)
    2. PACKAGED_FROM (provenance): SLSA provenance-based matching (100% confidence)
    3. PACKAGED_FROM (dockerfile): Dockerfile command matching for unmatched images
    4. PACKAGED_FROM (package_owner_repo): For any GHCR image still without a
       PACKAGED_FROM, link it to the repo that owns its GitHubPackage when the
       HAS_PACKAGE relation is unique. Lower confidence than the previous
       stages but deterministic (one repo per package per the GitHub API).

    Only images without an existing PACKAGED_FROM relationship go through the
    expensive Dockerfile analysis step.

    :param neo4j_session: Neo4j session for querying container images
    :param token: The GitHub API token
    :param api_url: The GitHub API URL (typically the GraphQL endpoint)
    :param organization: The GitHub organization name
    :param update_tag: The update timestamp tag
    :param common_job_parameters: Common job parameters
    :param repos: List of repository dictionaries to search for Dockerfiles
    :param workflows: List of workflow dicts (with repo_url and path) from actions sync
    :param image_limit: Optional limit on number of images to process
    :param min_match_confidence: Minimum confidence threshold for matches (default: 0.5)
    """
    logger.info("Starting supply chain sync for %s", organization)

    base_url = rest_api_base_url(api_url)
    # The links are scoped by the organization's URL, since github.com and a GitHub
    # Enterprise server can each have an organization with the same login.
    org_url = org_url or github_org_url(api_url, organization)
    migrate_login_scoped_links(neo4j_session, organization, org_url)

    # 1. PACKAGED_BY matchlinks (workflow provenance — no pre-query needed)
    workflow_data = [
        {"repo_url": wf["repo_url"], "workflow_path": wf["path"]}
        for wf in (workflows or [])
        if wf.get("repo_url") and wf.get("path")
    ]
    if workflow_data:
        logger.info("Matching PACKAGED_BY for %d workflows", len(workflow_data))
        load_matchlinks(
            neo4j_session,
            ImagePackagedByWorkflowMatchLink(),
            workflow_data,
            lastupdated=update_tag,
            _sub_resource_label="GitHubOrganization",
            _sub_resource_id=org_url,
        )

    # 2. PACKAGED_FROM matchlinks (SLSA provenance — no pre-query needed)
    repo_urls = [repo["url"] for repo in repos if repo.get("url")]
    provenance_data = [
        {
            "repo_url": url,
            "match_method": "provenance",
            "dockerfile_path": None,
            "confidence": 1.0,
            "matched_commands": 0,
            "total_commands": 0,
            "command_similarity": 1.0,
        }
        for url in repo_urls
    ]
    if provenance_data:
        logger.info(
            "Loading provenance PACKAGED_FROM for %d repos",
            len(provenance_data),
        )
        load_matchlinks(
            neo4j_session,
            GitHubRepoProvenancePackagedFromMatchLink(),
            provenance_data,
            lastupdated=update_tag,
            _sub_resource_label="GitHubOrganization",
            _sub_resource_id=org_url,
        )

    # 3. Get images WITHOUT existing PACKAGED_FROM for dockerfile analysis
    unmatched = get_unmatched_container_images_with_history(
        neo4j_session,
        org_url,
        update_tag,
        limit=image_limit,
    )
    remaining_limit = (
        None if image_limit is None else max(image_limit - len(unmatched), 0)
    )
    if remaining_limit != 0:
        unmatched += get_unmatched_gcp_images_with_history(
            neo4j_session,
            sub_resource_label="GitHubOrganization",
            sub_resource_id=org_url,
            update_tag=update_tag,
            limit=remaining_limit,
        )
    remaining_limit = (
        None if image_limit is None else max(image_limit - len(unmatched), 0)
    )
    if remaining_limit != 0:
        unmatched += get_unmatched_scaleway_images_with_history(
            neo4j_session,
            sub_resource_label="GitHubOrganization",
            sub_resource_id=org_url,
            update_tag=update_tag,
            limit=remaining_limit,
        )

    # 4. Dockerfile analysis (only for unmatched images)
    if unmatched:
        dockerfiles = get_dockerfiles_for_repos(token, repos, organization, base_url)
        if dockerfiles:
            matches = match_images_to_dockerfiles(
                unmatched,
                dockerfiles,
                min_confidence=min_match_confidence,
            )
            if matches:
                matchlink_data = transform_matches_for_matchlink(
                    matches,
                    "repo_url",
                )
                if matchlink_data:
                    logger.info(
                        "Loading %d dockerfile-based PACKAGED_FROM relationships",
                        len(matchlink_data),
                    )
                    load_matchlinks(
                        neo4j_session,
                        GitHubRepoDockerfilePackagedFromMatchLink(),
                        matchlink_data,
                        lastupdated=update_tag,
                        _sub_resource_label="GitHubOrganization",
                        _sub_resource_id=org_url,
                    )

    # 5. PACKAGED_FROM (package-owner fallback): GHCR images still without a
    # PACKAGED_FROM after steps 1-4 inherit the repo that owns their package.
    package_owner_data = _get_unmatched_ghcr_image_owner_repos(
        neo4j_session,
        org_url,
        update_tag,
    )
    if package_owner_data:
        for entry in package_owner_data:
            entry.update(
                match_method="package_owner_repo",
                dockerfile_path=None,
                confidence=_PACKAGE_OWNER_FALLBACK_CONFIDENCE,
                matched_commands=0,
                total_commands=0,
                command_similarity=0.0,
            )
        logger.info(
            "Loading %d package-owner PACKAGED_FROM relationships",
            len(package_owner_data),
        )
        load_matchlinks(
            neo4j_session,
            GitHubRepoPackageOwnerPackagedFromMatchLink(),
            package_owner_data,
            lastupdated=update_tag,
            _sub_resource_label="GitHubOrganization",
            _sub_resource_id=org_url,
        )

    # 6. Cleanup stale relationships
    GraphJob.from_matchlink(
        ImagePackagedByWorkflowMatchLink(),
        "GitHubOrganization",
        org_url,
        update_tag,
    ).run(neo4j_session)

    GraphJob.from_matchlink(
        GitHubRepoProvenancePackagedFromMatchLink(),
        "GitHubOrganization",
        org_url,
        update_tag,
    ).run(neo4j_session)

    GraphJob.from_matchlink(
        GitHubRepoDockerfilePackagedFromMatchLink(),
        "GitHubOrganization",
        org_url,
        update_tag,
    ).run(neo4j_session)

    GraphJob.from_matchlink(
        GitHubRepoPackageOwnerPackagedFromMatchLink(),
        "GitHubOrganization",
        org_url,
        update_tag,
    ).run(neo4j_session)

    # 7. Enrich PACKAGED_FROM with source_file from Image provenance
    run_typed_analysis_job(
        SUPPLY_CHAIN_SOURCE_FILE,
        neo4j_session,
        common_job_parameters,
    )

    logger.info("Completed supply chain sync for %s", organization)
