"""
ECR Image Layers module - fetches and syncs detailed container image layer information.

This is separate from the main ECR module to allow independent execution since layer
fetching can be significantly slower than basic ECR repository/image syncing.
"""

import asyncio
import json
import logging
import re
from collections.abc import Callable
from typing import Any
from typing import Optional

import aioboto3
import httpx
import neo4j
from botocore.exceptions import ClientError
from types_aiobotocore_ecr import ECRClient

from cartography.client.core.tx import load
from cartography.intel.aws.util.botocore_config import create_aioboto3_client
from cartography.intel.container_arch import normalize_architecture
from cartography.intel.container_image_layers import build_next_layer_rows
from cartography.intel.container_image_layers import ContainerImageLayerGraphShape
from cartography.intel.container_image_layers import get_complete_layer_digests
from cartography.intel.container_image_layers import partition_layer_fetches
from cartography.intel.container_image_layers import refresh_layer_closures
from cartography.intel.supply_chain import extract_container_parent_image
from cartography.intel.supply_chain import extract_image_source_provenance
from cartography.intel.supply_chain import extract_provenance_from_oci_config
from cartography.intel.supply_chain import extract_workflow_path_from_ref
from cartography.intel.supply_chain import label_provenance_is_current
from cartography.intel.supply_chain import LABEL_PROVENANCE_VERSION
from cartography.models.aws.ecr.image import ECRImageHasLayerRelSchema
from cartography.models.aws.ecr.image import ECRImageLayerEnrichmentSchema
from cartography.models.aws.ecr.image_layer import ECRImageLayerHeadRelSchema
from cartography.models.aws.ecr.image_layer import ECRImageLayerNextRelSchema
from cartography.models.aws.ecr.image_layer import ECRImageLayerNodeSchema
from cartography.models.aws.ecr.image_layer import ECRImageLayerTailRelSchema
from cartography.util import run_scoped_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)

ECR_LAYER_GRAPH = ContainerImageLayerGraphShape(
    image_label="AWSECRImage",
    layer_label="AWSECRImageLayer",
    scope_label="AWSAccount",
    scope_properties=("id",),
    has_next=True,
)


class ECRLayerFetchTransientError(Exception):
    """Raised when a transient ECR/image-blob fetch failure should skip one image."""


EMPTY_LAYER_DIFF_ID = (
    "sha256:5f70bf18a086007016e948b04aed3b82103a36bea41755b6cddfaf10ace3c6ef"
)

# Keep per-transaction memory low; each node record can carry large layer metadata.
ECR_LAYER_BATCH_SIZE = 200
# Matchlink rows are simple source/target pairs, so use larger batches while
# keeping relationship transactions bounded and predictable.
ECR_LAYER_REL_BATCH_SIZE = 1000

# ECR manifest media types
ECR_DOCKER_INDEX_MT = "application/vnd.docker.distribution.manifest.list.v2+json"
ECR_DOCKER_MANIFEST_MT = "application/vnd.docker.distribution.manifest.v2+json"
ECR_OCI_INDEX_MT = "application/vnd.oci.image.index.v1+json"
ECR_OCI_MANIFEST_MT = "application/vnd.oci.image.manifest.v1+json"

ALL_ACCEPTED = [
    ECR_OCI_INDEX_MT,
    ECR_DOCKER_INDEX_MT,
    ECR_OCI_MANIFEST_MT,
    ECR_DOCKER_MANIFEST_MT,
]

INDEX_MEDIA_TYPES = {ECR_OCI_INDEX_MT, ECR_DOCKER_INDEX_MT}
INDEX_MEDIA_TYPES_LOWER = {mt.lower() for mt in INDEX_MEDIA_TYPES}

# Media types that should be skipped when processing manifests
SKIP_CONFIG_MEDIA_TYPE_FRAGMENTS = {"buildkit", "attestation", "in-toto"}
RETRYABLE_HTTP_STATUS_CODES = {429, 500, 502, 503, 504}
RETRYABLE_ECR_ERROR_CODES = {
    "InternalFailure",
    "InternalServerException",
    "RequestLimitExceeded",
    "RequestThrottled",
    "RequestTimeout",
    "RequestTimeoutException",
    "ServerException",
    "ServiceUnavailable",
    "ServiceUnavailableException",
    "Throttling",
    "ThrottlingException",
    "TooManyRequestsException",
}
# Error codes that mean the current credentials can no longer sign requests. Retrying
# against the same session is pointless, but minting a fresh session can recover: STS
# temporary credentials report expiry as ExpiredTokenException (ExpiredToken on some
# services), SigV4 clock skew reports RequestExpired, and InvalidClientTokenId means the
# access key ID itself is no longer recognized.
CREDENTIAL_REFRESH_ERROR_CODES = {
    "ExpiredToken",
    "ExpiredTokenException",
    "InvalidClientTokenId",
    "RequestExpired",
}
RETRYABLE_HTTPX_EXCEPTIONS = (
    httpx.ConnectError,
    httpx.PoolTimeout,
    httpx.ReadError,
    httpx.ReadTimeout,
    httpx.RemoteProtocolError,
    httpx.TimeoutException,
    httpx.WriteError,
    httpx.WriteTimeout,
)
MAX_BLOB_DOWNLOAD_ATTEMPTS = 3
# Waiting for a free connection in the local pool is queueing, not a registry
# failure, so it has no timeout and never burns a download attempt.
BLOB_DOWNLOAD_TIMEOUT = httpx.Timeout(30.0, pool=None)
CIRCLECI_LABEL_SOURCE_URI = "CIRCLE_REPOSITORY_URL"
CIRCLECI_LABEL_SOURCE_REVISION = "CIRCLE_SHA1"
CIRCLECI_LABEL_SOURCE_FILE = "DOCKERFILE"
# CodeBuild exposes these to every build but never writes them onto the image; a
# buildspec can pass them through, e.g. --label CODEBUILD_SOURCE_REPO_URL=...
CODEBUILD_LABEL_SOURCE_URI = "CODEBUILD_SOURCE_REPO_URL"
CODEBUILD_LABEL_SOURCE_REVISION = "CODEBUILD_RESOLVED_SOURCE_VERSION"
ATTESTATION_PROVENANCE_FIELD = "_from_attestation"


def _get_config_labels(config_json: dict[str, Any]) -> dict[str, Any]:
    config = config_json.get("config") or config_json.get("Config") or {}
    labels = config.get("Labels") or config.get("labels") or {}
    return labels if isinstance(labels, dict) else {}


def _get_label_value(labels: dict[str, Any], label_name: str) -> str | None:
    expected = label_name.lower()
    matching_values: list[str] = []
    matching_nonempty_keys: list[str] = []
    for key, value in labels.items():
        final_segment = str(key).rsplit(".", 1)[-1].lower()
        if final_segment != expected:
            continue
        if value is None:
            continue
        value_str = str(value).strip()
        if value_str:
            matching_values.append(value_str)
            matching_nonempty_keys.append(str(key))

    if len(matching_nonempty_keys) > 1:
        logger.warning(
            "Skipping ambiguous CI image label %s because multiple label keys matched by suffix: %s",
            label_name,
            ", ".join(matching_nonempty_keys),
        )
        return None

    return matching_values[0] if matching_values else None


def _normalize_git_repository_url(url: str) -> str:
    url = url.strip()

    github_ssh_match = re.fullmatch(r"git@github\.com:(?P<path>.+)", url)
    if github_ssh_match:
        url = f"https://github.com/{github_ssh_match.group('path')}"
    else:
        github_ssh_url_match = re.fullmatch(r"ssh://git@github\.com/(?P<path>.+)", url)
        if github_ssh_url_match:
            url = f"https://github.com/{github_ssh_url_match.group('path')}"

    if url.endswith(".git"):
        url = url[:-4]
    return url.rstrip("/")


def _extract_label_provenance(
    labels: dict[str, Any],
    source_uri_label: str,
    source_revision_label: str,
) -> dict[str, str]:
    provenance: dict[str, str] = {}
    source_uri = _get_label_value(labels, source_uri_label)
    if source_uri:
        provenance["source_uri"] = _normalize_git_repository_url(source_uri)

    source_revision = _get_label_value(labels, source_revision_label)
    if source_revision:
        provenance["source_revision"] = source_revision

    if provenance:
        source_file = _get_label_value(labels, CIRCLECI_LABEL_SOURCE_FILE)
        if source_file:
            provenance["source_file"] = source_file

    return provenance


def _extract_circleci_label_provenance(config_json: dict[str, Any]) -> dict[str, str]:
    return _extract_label_provenance(
        _get_config_labels(config_json),
        CIRCLECI_LABEL_SOURCE_URI,
        CIRCLECI_LABEL_SOURCE_REVISION,
    )


def _extract_codebuild_label_provenance(config_json: dict[str, Any]) -> dict[str, str]:
    return _extract_label_provenance(
        _get_config_labels(config_json),
        CODEBUILD_LABEL_SOURCE_URI,
        CODEBUILD_LABEL_SOURCE_REVISION,
    )


def _extract_config_label_provenance(config_json: dict[str, Any]) -> dict[str, str]:
    return (
        _extract_circleci_label_provenance(config_json)
        or _extract_codebuild_label_provenance(config_json)
        or extract_provenance_from_oci_config(config_json)
    )


def _mark_attestation_provenance(provenance: dict[str, Any]) -> dict[str, Any]:
    return {**provenance, ATTESTATION_PROVENANCE_FIELD: True}


def _merge_provenance(
    provenance_by_key: dict[str, dict[str, Any]],
    key: str,
    incoming: dict[str, Any],
    *,
    fallback: bool,
) -> None:
    if not incoming:
        return

    existing = provenance_by_key.setdefault(key, {})
    for field, value in incoming.items():
        if fallback and existing.get(field):
            continue
        existing[field] = value


def _is_retryable_aws_client_error(error: ClientError) -> bool:
    error_code = error.response.get("Error", {}).get("Code", "")
    status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return (
        error_code in RETRYABLE_ECR_ERROR_CODES
        or status_code in RETRYABLE_HTTP_STATUS_CODES
    )


def _is_retryable_http_error(error: httpx.HTTPError) -> bool:
    if isinstance(error, RETRYABLE_HTTPX_EXCEPTIONS):
        return True
    if isinstance(error, httpx.HTTPStatusError) and error.response is not None:
        return error.response.status_code in RETRYABLE_HTTP_STATUS_CODES
    return False


def _safe_http_error_for_log(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.HTTPStatusError) and error.response is not None:
        return f"{error.__class__.__name__}(status_code={error.response.status_code})"
    return f"{error.__class__.__name__}: {error}"


def extract_repo_uri_from_image_uri(image_uri: str) -> str:
    """
    Extract repository URI from image URI by removing tag or digest.

    Examples:
        "repo@sha256:digest" -> "repo"
        "repo:tag" -> "repo"
        "repo" -> "repo"
    """
    if "@sha256:" in image_uri:
        return image_uri.split("@", 1)[0]
    elif ":" in image_uri:
        return image_uri.rsplit(":", 1)[0]
    else:
        return image_uri


def extract_platform_from_manifest(manifest_ref: dict) -> str:
    """Extract platform string from manifest reference."""
    platform_info = manifest_ref.get("platform", {})
    return _format_platform(
        platform_info.get("os"),
        platform_info.get("architecture"),
        platform_info.get("variant"),
    )


def _format_platform(
    os_name: Optional[str],
    architecture: Optional[str],
    variant: Optional[str] = None,
) -> str:
    components = [os_name or "unknown", architecture or "unknown"]
    if variant:
        components.append(variant)
    return "/".join(components)


TRANSIENT_BATCH_GET_IMAGE_FAILURE_CODES = frozenset(
    {"UpstreamTooManyRequests", "UpstreamUnavailable"},
)


async def batch_get_manifest(
    ecr_client: ECRClient, repo: str, image_ref: str, accepted_media_types: list[str]
) -> tuple[dict, str]:
    """Get image manifest using batch_get_image API."""
    try:
        resp = await ecr_client.batch_get_image(
            repositoryName=repo,
            imageIds=(
                [{"imageDigest": image_ref}]
                if image_ref.startswith("sha256:")
                else [{"imageTag": image_ref}]
            ),
            acceptedMediaTypes=accepted_media_types,
        )
    except ClientError as error:
        error_code = error.response.get("Error", {}).get("Code", "")
        # The image or its repository can be deleted after it was listed.
        if error_code in {"ImageNotFoundException", "RepositoryNotFoundException"}:
            logger.warning(
                "Image %s:%s not found while fetching manifest: %s",
                repo,
                image_ref,
                error_code,
            )
            return {}, ""
        if error_code in {"AccessDenied", "AccessDeniedException"}:
            logger.warning(
                "Skipping manifest fetch for %s:%s due to %s (missing ecr:BatchGetImage permission)",
                repo,
                image_ref,
                error_code,
            )
            return {}, ""
        if _is_retryable_aws_client_error(error):
            logger.warning(
                "Transient AWS error fetching manifest for %s:%s: %s",
                repo,
                image_ref,
                error_code or error,
            )
            raise ECRLayerFetchTransientError(
                f"Transient manifest fetch failure for {repo}:{image_ref}"
            ) from error
        # Fail loudly on unexpected, non-retryable AWS errors
        logger.error(
            "Failed to get manifest for %s:%s due to AWS error %s",
            repo,
            image_ref,
            error_code,
        )
        raise
    except Exception:
        logger.exception(
            "Unexpected error fetching manifest for %s:%s", repo, image_ref
        )
        raise

    if not resp.get("images"):
        failure_codes = {
            failure.get("failureCode") for failure in resp.get("failures") or []
        }
        # BatchGetImage reports per-image failures in a successful response. A
        # pull-through cache's upstream throttling or outage is worth a retry; an
        # empty read would otherwise let the parent manifest list count as read.
        if failure_codes & TRANSIENT_BATCH_GET_IMAGE_FAILURE_CODES:
            raise ECRLayerFetchTransientError(
                f"Transient manifest fetch failure for {repo}:{image_ref}: "
                f"{sorted(code for code in failure_codes if code)}"
            )
        logger.warning(f"No image found for {repo}:{image_ref}")
        return {}, ""

    manifest_json = json.loads(resp["images"][0]["imageManifest"])
    media_type = resp["images"][0].get("imageManifestMediaType", "")
    return manifest_json, media_type


async def get_blob_json_via_presigned(
    ecr_client: ECRClient,
    repo: str,
    digest: str,
    http_client: httpx.AsyncClient,
) -> dict:
    """Download and parse JSON blob using presigned URL."""
    try:
        url_response = await ecr_client.get_download_url_for_layer(
            repositoryName=repo,
            layerDigest=digest,
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "RepositoryNotFoundException":
            logger.warning(
                "Repository %s was deleted before layer %s was read", repo, digest
            )
            return {}
        if _is_retryable_aws_client_error(error):
            logger.warning(
                "Transient AWS error requesting blob download URL for layer %s in repo %s: %s",
                digest,
                repo,
                error.response.get("Error", {}).get("Code", "unknown"),
            )
            raise ECRLayerFetchTransientError(
                f"Transient download URL failure for {repo}@{digest}"
            ) from error
        logger.error(
            "Failed to request download URL for layer %s in repo %s: %s",
            digest,
            repo,
            error.response.get("Error", {}).get("Code", "unknown"),
        )
        raise

    url = url_response["downloadUrl"]
    last_error: httpx.HTTPError | None = None
    for attempt in range(1, MAX_BLOB_DOWNLOAD_ATTEMPTS + 1):
        try:
            response = await http_client.get(url, timeout=BLOB_DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as error:
            last_error = error
            if attempt < MAX_BLOB_DOWNLOAD_ATTEMPTS and _is_retryable_http_error(error):
                logger.warning(
                    "Retrying blob download for %s in repo %s after transient HTTP error on attempt %d/%d: %s",
                    digest,
                    repo,
                    attempt,
                    MAX_BLOB_DOWNLOAD_ATTEMPTS,
                    _safe_http_error_for_log(error),
                )
                await asyncio.sleep(2 ** (attempt - 1))
                continue
            if _is_retryable_http_error(error):
                logger.warning(
                    "Exhausted blob download retries for %s in repo %s after transient HTTP error: %s",
                    digest,
                    repo,
                    _safe_http_error_for_log(error),
                )
                raise ECRLayerFetchTransientError(
                    f"Transient blob download failure for {repo}@{digest}"
                ) from error
            logger.error(
                "HTTP error downloading blob %s for repo %s: %s",
                digest,
                repo,
                _safe_http_error_for_log(error),
            )
            raise

    raise ECRLayerFetchTransientError(
        f"Transient blob download failure for {repo}@{digest}"
    ) from last_error


async def _extract_provenance_from_attestation(
    ecr_client: ECRClient,
    repo_name: str,
    attestation_manifest_digest: str,
    http_client: httpx.AsyncClient,
) -> Optional[dict[str, Any]]:
    """
    Extract provenance information from an in-toto SLSA attestation.

    This function fetches an attestation manifest, downloads its in-toto layer,
    and extracts:
    - Parent image reference from materials
    - Source repository info from VCS metadata
    - Build invocation info from environment

    :param ecr_client: ECR client for fetching manifests and layers
    :param repo_name: ECR repository name
    :param attestation_manifest_digest: Digest of the attestation manifest
    :param http_client: HTTP client for downloading blobs
    :return: Dict with provenance data, or None if no provenance found

    Raises:
        Exception: If there's an error fetching or parsing the attestation
    """
    attestation_manifest, _ = await batch_get_manifest(
        ecr_client,
        repo_name,
        attestation_manifest_digest,
        [ECR_OCI_MANIFEST_MT, ECR_DOCKER_MANIFEST_MT],
    )

    if not attestation_manifest:
        logger.debug(
            "No attestation manifest found for digest %s in repo %s",
            attestation_manifest_digest,
            repo_name,
        )
        return None

    # Get the in-toto layer from the attestation manifest
    layers = attestation_manifest.get("layers", [])
    intoto_layer = next(
        (layer for layer in layers if "in-toto" in layer.get("mediaType", "").lower()),
        None,
    )

    if not intoto_layer:
        logger.debug(
            "No in-toto layer found in attestation manifest %s",
            attestation_manifest_digest,
        )
        return None

    # Download the in-toto attestation blob
    intoto_digest = intoto_layer.get("digest")
    if not intoto_digest:
        logger.debug("No digest found for in-toto layer")
        return None

    attestation_blob = await get_blob_json_via_presigned(
        ecr_client,
        repo_name,
        intoto_digest,
        http_client,
    )

    if not attestation_blob:
        logger.debug("Failed to download attestation blob")
        return None

    predicate = attestation_blob.get("predicate", {})
    result: dict[str, Any] = {}

    result.update(extract_container_parent_image(predicate))

    result.update(extract_image_source_provenance(predicate))

    # Prefer GitHub Actions env vars when present, otherwise fall back to the
    # SLSA v1 builder URL.
    invocation = predicate.get("invocation", {})
    environment = invocation.get("environment", {})

    if environment.get("github_repository"):
        server_url = environment.get("github_server_url", "https://github.com").rstrip(
            "/"
        )
        result["invocation_uri"] = f"{server_url}/{environment['github_repository']}"
    if environment.get("github_workflow_ref"):
        workflow_path = extract_workflow_path_from_ref(
            environment["github_workflow_ref"]
        )
        if workflow_path:
            result["invocation_workflow"] = workflow_path
    if environment.get("github_run_number"):
        result["invocation_run_number"] = environment["github_run_number"]

    if "invocation_uri" not in result:
        run_details = predicate.get("runDetails", {})
        builder_id = run_details.get("builder", {}).get("id", "")
        if "github.com" in builder_id and "/actions/runs/" in builder_id:
            parts = builder_id.split("/actions/runs/")
            if len(parts) == 2:
                result["invocation_uri"] = parts[0]

    if not result:
        logger.debug(
            "No provenance data found in attestation %s",
            attestation_manifest_digest,
        )
        return None

    return result


async def _diff_ids_for_manifest(
    ecr_client: ECRClient,
    repo_name: str,
    manifest_doc: dict[str, Any],
    http_client: httpx.AsyncClient,
    platform_hint: Optional[str],
) -> tuple[dict[str, list[str]], dict[str, str], dict[str, str]]:
    """
    Extract diff_ids and history from a manifest's config blob.

    Returns:
        - dict mapping platform to list of diff_ids
        - dict mapping diff_id to history command (created_by)
        - dict containing label-derived source provenance, if present
    """
    config = manifest_doc.get("config", {})
    config_media_type = config.get("mediaType", "").lower()

    # Skip certain media types
    if any(
        skip_fragment in config_media_type
        for skip_fragment in SKIP_CONFIG_MEDIA_TYPE_FRAGMENTS
    ):
        return {}, {}, {}

    layers = manifest_doc.get("layers", [])
    if layers and all(
        "in-toto" in layer.get("mediaType", "").lower() for layer in layers
    ):
        return {}, {}, {}

    cfg_digest = config.get("digest")
    if not cfg_digest:
        return {}, {}, {}

    cfg_json = await get_blob_json_via_presigned(
        ecr_client,
        repo_name,
        cfg_digest,
        http_client,
    )
    if not cfg_json:
        return {}, {}, {}

    label_provenance = _extract_config_label_provenance(cfg_json)

    # Docker API uses inconsistent casing - check for known variations
    rootfs = cfg_json.get("rootfs") or cfg_json.get("RootFS") or {}
    diff_ids = rootfs.get("diff_ids") or rootfs.get("DiffIDs") or []
    if not diff_ids:
        return {}, {}, label_provenance

    # Extract history and map to diff_ids
    # History entries with empty_layer=true don't have corresponding diff_ids
    history_list = cfg_json.get("history") or cfg_json.get("History") or []
    history_by_diff_id: dict[str, str] = {}

    diff_id_index = 0
    for hist_entry in history_list:
        hist_entry = hist_entry or {}
        is_empty_layer = hist_entry.get("empty_layer", False)
        if not is_empty_layer and diff_id_index < len(diff_ids):
            created_by = hist_entry.get("created_by", "")
            if created_by:
                history_by_diff_id[diff_ids[diff_id_index]] = created_by
            diff_id_index += 1

    if platform_hint:
        platform = platform_hint
    else:
        # Docker API uses inconsistent casing for platform components
        platform = _format_platform(
            cfg_json.get("os") or cfg_json.get("OS"),
            cfg_json.get("architecture") or cfg_json.get("Architecture"),
            cfg_json.get("variant") or cfg_json.get("Variant"),
        )

    return {platform: diff_ids}, history_by_diff_id, label_provenance


def _drop_foreign_source_path(membership: dict[str, Any]) -> None:
    """
    A label's folder URL describes the label's repository. When an attestation or
    CI label names a different repository as the source, the folder is dropped.
    """
    path_uri = membership.get("source_path_uri")
    if path_uri and not path_uri.startswith(f"{membership.get('source_uri')}/"):
        membership["source_path_uri"] = None


def _apply_provenance_to_membership(
    membership: dict[str, Any],
    provenance: dict[str, Any],
) -> None:
    for field in (
        "parent_image_uri",
        "parent_image_digest",
        "source_uri",
        "source_path_uri",
        "source_revision",
        "invocation_uri",
        "invocation_workflow",
        "invocation_run_number",
        "source_file",
    ):
        if provenance.get(field):
            membership[field] = provenance[field]
    _drop_foreign_source_path(membership)
    if provenance.get(ATTESTATION_PROVENANCE_FIELD):
        membership["from_attestation"] = True
        membership["confidence"] = "explicit"


def _read_manifest_lists(
    existing_properties: dict[str, dict[str, Any]],
    complete_digests: set[str],
) -> set[str]:
    """
    A manifest list never gets a layer closure, so the completeness check cannot skip
    it. Its digest is immutable, and the provenance its attestations carry is already
    stored on its children once it has been read at the current version. The stamp is
    on the shared image node, so a list is skipped only while every child is complete
    for this account too; a child fetched again needs its list's attestation
    provenance, which outranks the child's config labels.
    """
    return {
        digest
        for digest, properties in existing_properties.items()
        if properties.get("type") == "manifest_list"
        and properties.get("label_provenance_version")
        and set(properties.get("child_image_digests") or []) <= complete_digests
    }


def load_manifest_list_read_stamps(
    neo4j_session: neo4j.Session,
    read_digests: set[str],
    enriched_digests: set[str],
    existing_properties: dict[str, dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    """
    Stamp manifest lists read in this sync whose child images all have layers. A list
    whose child failed to enrich stays unstamped so the next sync reads it again.
    """
    stamps = [
        {
            **existing_properties[digest],
            "imageDigest": digest,
            "label_provenance_version": LABEL_PROVENANCE_VERSION,
        }
        for digest in read_digests
        if existing_properties[digest].get("type") == "manifest_list"
        and set(existing_properties[digest].get("child_image_digests") or [])
        <= enriched_digests
    ]
    if not stamps:
        return
    load(
        neo4j_session,
        ECRImageLayerEnrichmentSchema(),
        stamps,
        batch_size=ECR_LAYER_BATCH_SIZE,
        lastupdated=aws_update_tag,
        Region=region,
        AWS_ID=current_aws_account_id,
    )


def _label_provenance_backfill_candidates(
    skipped_images: list[dict[str, Any]],
    existing_properties: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Pick one repository reference per already-enriched platform image whose config
    labels have not been read at the current version.
    """
    candidates: dict[str, dict[str, Any]] = {}
    for image in skipped_images:
        digest = image["imageDigest"]
        properties = existing_properties[digest]
        if (
            digest not in candidates
            and properties.get("type") == "image"
            and not label_provenance_is_current(
                properties.get("label_provenance_version"),
                properties.get("source_uri"),
                properties.get("source_path_uri"),
            )
        ):
            candidates[digest] = image
    return list(candidates.values())


async def fetch_config_label_provenance_async(
    ecr_client: ECRClient,
    repo_images: list[dict[str, Any]],
    max_concurrent: int = 200,
) -> dict[str, dict[str, str]]:
    """
    Read only the manifest and config blob of each image and return label provenance
    by digest. A digest maps to an empty dict when its config has no source labels;
    digests that could not be read are left out so a later sync retries them.
    """
    if not repo_images:
        return {}
    semaphore = asyncio.Semaphore(max_concurrent)

    async with httpx.AsyncClient(
        limits=httpx.Limits(
            max_connections=max_concurrent,
            max_keepalive_connections=max_concurrent,
        ),
    ) as http_client:

        async def _read(image: dict[str, Any]) -> tuple[str, dict[str, str]] | None:
            digest = image["imageDigest"]
            repo_name = image["repo_uri"].split("/", 1)[1]
            async with semaphore:
                try:
                    manifest, _ = await batch_get_manifest(
                        ecr_client, repo_name, digest, ALL_ACCEPTED
                    )
                    config_digest = (manifest.get("config") or {}).get("digest")
                    if not config_digest:
                        return None
                    config_json = await get_blob_json_via_presigned(
                        ecr_client,
                        repo_name,
                        config_digest,
                        http_client,
                    )
                except ECRLayerFetchTransientError as error:
                    logger.warning(
                        "Deferring label provenance for %s to a later sync: %s",
                        digest,
                        error,
                    )
                    return None
            if not config_json:
                return None
            return digest, _extract_config_label_provenance(config_json)

        tasks = [asyncio.create_task(_read(image)) for image in repo_images]
        try:
            results = await asyncio.gather(*tasks)
        except BaseException:
            # Drain sibling reads before the clients close and the retry reuses this loop.
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
    return dict(result for result in results if result is not None)


def load_label_provenance_backfill(
    neo4j_session: neo4j.Session,
    label_provenance_by_digest: dict[str, dict[str, str]],
    loaded_memberships: list[dict[str, Any]],
    existing_properties: dict[str, dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    """
    Apply config label provenance to already-enriched images. An image that received
    attestation provenance earlier in this sync starts from that membership, and an
    attested source is kept whole: labels rank below attestations.
    """
    if not label_provenance_by_digest:
        return
    loaded_by_digest = {
        membership["imageDigest"]: membership for membership in loaded_memberships
    }
    memberships = []
    for digest, provenance in label_provenance_by_digest.items():
        membership = {
            **loaded_by_digest.get(digest, existing_properties[digest]),
            "imageDigest": digest,
        }
        if not membership.get("source_uri"):
            _apply_provenance_to_membership(membership, provenance)
        elif provenance.get("source_path_uri"):
            membership["source_path_uri"] = provenance["source_path_uri"]
            _drop_foreign_source_path(membership)
        membership["label_provenance_version"] = LABEL_PROVENANCE_VERSION
        memberships.append(membership)
    logger.info(
        "Backfilled image config label provenance for %d ECR images (%d with a source_uri).",
        len(memberships),
        sum(
            1
            for provenance in label_provenance_by_digest.values()
            if provenance.get("source_uri")
        ),
    )
    load(
        neo4j_session,
        ECRImageLayerEnrichmentSchema(),
        memberships,
        batch_size=ECR_LAYER_BATCH_SIZE,
        lastupdated=aws_update_tag,
        Region=region,
        AWS_ID=current_aws_account_id,
    )


def transform_ecr_image_layers(
    image_layers_data: dict[str, dict[str, list[str]]],
    image_digest_map: dict[str, str],
    history_by_diff_id: Optional[dict[str, str]] = None,
    image_attestation_map: Optional[dict[str, dict[str, Any]]] = None,
    existing_properties_map: Optional[dict[str, dict[str, Any]]] = None,
) -> tuple[list[dict], list[dict]]:
    """
    Transform image layer data into format suitable for Neo4j ingestion.
    Creates linked list structure with NEXT relationships and HEAD/TAIL markers.

    :param image_layers_data: Map of image URI to platform to diff_ids
    :param image_digest_map: Map of image URI to image digest
    :param history_by_diff_id: Map of diff_id to history command (created_by)
    :param image_attestation_map: Map of image URI to provenance data
    :param existing_properties_map: Map of image digest to existing AWSECRImage properties (type, architecture, etc.)
    :return: List of layer objects ready for ingestion
    """
    if history_by_diff_id is None:
        history_by_diff_id = {}
    if image_attestation_map is None:
        image_attestation_map = {}
    if existing_properties_map is None:
        existing_properties_map = {}
    layers_by_diff_id: dict[str, dict[str, Any]] = {}
    memberships_by_digest: dict[str, dict[str, Any]] = {}

    for image_uri, platforms in image_layers_data.items():
        # fetch_image_layers_async guarantees every uri in image_layers_data has a digest
        image_digest = image_digest_map[image_uri]

        # Check if this is a manifest list
        is_manifest_list = False
        if image_digest in existing_properties_map:
            image_type = existing_properties_map[image_digest].get("type")
            is_manifest_list = image_type == "manifest_list"

        # Skip creating layer relationships for manifest lists
        if is_manifest_list:
            continue

        ordered_layers_for_image: Optional[list[str]] = None

        for _, diff_ids in platforms.items():
            if not diff_ids:
                continue

            if ordered_layers_for_image is None:
                ordered_layers_for_image = list(diff_ids)

            # Process each layer in the chain
            for i, diff_id in enumerate(diff_ids):
                # Get or create layer
                if diff_id not in layers_by_diff_id:
                    layers_by_diff_id[diff_id] = {
                        "diff_id": diff_id,
                        "is_empty": diff_id == EMPTY_LAYER_DIFF_ID,
                        "next_diff_ids": set(),
                        "head_image_ids": set(),
                        "tail_image_ids": set(),
                    }

                layer = layers_by_diff_id[diff_id]

                # Add NEXT relationship if not the last layer
                if i < len(diff_ids) - 1:
                    layer["next_diff_ids"].add(diff_ids[i + 1])

                # Track which images this layer is HEAD or TAIL of
                if i == 0:
                    layer["head_image_ids"].add(image_digest)
                if i == len(diff_ids) - 1:
                    layer["tail_image_ids"].add(image_digest)

        if ordered_layers_for_image:
            membership: dict[str, Any] = {}

            # Preserve existing AWSECRImage properties (type, architecture, os, variant, etc.)
            if image_digest in existing_properties_map:
                membership.update(existing_properties_map[image_digest])
                if not membership.get("architecture"):
                    platform_values = list(platforms.keys())
                    if len(platform_values) == 1:
                        first_platform = platform_values[0]
                        arch_hint = (
                            first_platform.split("/")[1]
                            if "/" in first_platform
                            else first_platform
                        )
                        normalized_arch = normalize_architecture(arch_hint)
                        if normalized_arch != "unknown":
                            membership["architecture"] = normalized_arch
                    elif len(platform_values) > 1:
                        # Ambiguous platform hints for this digest; avoid arbitrary picks.
                        logger.debug(
                            "Skipping architecture backfill for %s due to multiple platform keys: %s",
                            image_digest,
                            platform_values,
                        )
            membership["layer_diff_ids"] = ordered_layers_for_image
            membership["label_provenance_version"] = LABEL_PROVENANCE_VERSION

            # Add provenance data if available for this image
            if image_uri in image_attestation_map:
                _apply_provenance_to_membership(
                    membership,
                    image_attestation_map[image_uri],
                )

            memberships_by_digest[image_digest] = membership

    # An unchanged child image can be skipped while its parent index is still
    # fetched to discover a newly-published attestation. Preserve the existing
    # layer closure and apply only the new provenance in that case.
    for image_uri, provenance in image_attestation_map.items():
        provenance_digest = image_digest_map.get(image_uri)
        if not provenance_digest or provenance_digest in memberships_by_digest:
            continue
        existing_properties = existing_properties_map.get(provenance_digest, {})
        if existing_properties.get("layer_diff_ids") is None:
            continue
        membership = dict(existing_properties)
        _apply_provenance_to_membership(membership, provenance)
        memberships_by_digest[provenance_digest] = membership

    # Convert sets back to lists for Neo4j ingestion
    layers = []
    for layer in layers_by_diff_id.values():
        diff_id = layer["diff_id"]
        layer_dict: dict[str, Any] = {
            "diff_id": diff_id,
            "is_empty": layer["is_empty"],
        }
        # Add history command if available
        if diff_id in history_by_diff_id:
            layer_dict["history"] = history_by_diff_id[diff_id]
        if layer["next_diff_ids"]:
            layer_dict["next_diff_ids"] = list(layer["next_diff_ids"])
        if layer["head_image_ids"]:
            layer_dict["head_image_ids"] = list(layer["head_image_ids"])
        if layer["tail_image_ids"]:
            layer_dict["tail_image_ids"] = list(layer["tail_image_ids"])
        layers.append(layer_dict)

    # Reconstruct memberships list with imageDigest field
    memberships = [
        {"imageDigest": digest, **membership_data}
        for digest, membership_data in memberships_by_digest.items()
    ]

    return layers, memberships


def _build_image_to_layer_relationships(
    image_layers: list[dict],
    image_id_field: str,
) -> list[dict[str, Any]]:
    return [
        {
            "diff_id": layer["diff_id"],
            image_id_field: [image_id],
        }
        for layer in image_layers
        for image_id in layer.get(image_id_field, [])
    ]


def _build_has_layer_relationships(memberships: list[dict]) -> list[dict[str, Any]]:
    return [
        {
            "imageDigest": membership["imageDigest"],
            "layer_diff_ids": [diff_id],
        }
        for membership in memberships
        for diff_id in membership.get("layer_diff_ids", [])
    ]


@timeit
def load_ecr_image_layers(
    neo4j_session: neo4j.Session,
    image_layers: list[dict],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    """
    Load image layers into Neo4j.

    Load layer nodes separately from NEXT/HEAD/TAIL relationships so each
    transaction handles a bounded amount of node or relationship data.
    """
    logger.info(
        f"Loading {len(image_layers)} image layers for region {region} into graph.",
    )

    load(
        neo4j_session,
        ECRImageLayerNodeSchema(),
        image_layers,
        batch_size=ECR_LAYER_BATCH_SIZE,
        lastupdated=aws_update_tag,
        AWS_ID=current_aws_account_id,
    )

    next_relationships = build_next_layer_rows(image_layers)
    logger.info(
        "Loading %d ECR image layer NEXT relationships for region %s into graph.",
        len(next_relationships),
        region,
    )
    load(
        neo4j_session,
        ECRImageLayerNextRelSchema(),
        next_relationships,
        batch_size=ECR_LAYER_REL_BATCH_SIZE,
        lastupdated=aws_update_tag,
    )

    head_relationships = _build_image_to_layer_relationships(
        image_layers,
        "head_image_ids",
    )
    logger.info(
        "Loading %d ECR image HEAD relationships for region %s into graph.",
        len(head_relationships),
        region,
    )
    load(
        neo4j_session,
        ECRImageLayerHeadRelSchema(),
        head_relationships,
        batch_size=ECR_LAYER_REL_BATCH_SIZE,
        lastupdated=aws_update_tag,
    )

    tail_relationships = _build_image_to_layer_relationships(
        image_layers,
        "tail_image_ids",
    )
    logger.info(
        "Loading %d ECR image TAIL relationships for region %s into graph.",
        len(tail_relationships),
        region,
    )
    load(
        neo4j_session,
        ECRImageLayerTailRelSchema(),
        tail_relationships,
        batch_size=ECR_LAYER_REL_BATCH_SIZE,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecr_image_layer_memberships(
    neo4j_session: neo4j.Session,
    memberships: list[dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    """
    Load image layer memberships into Neo4j.

    Load AWSECRImage layer metadata separately from HAS_LAYER relationships so
    each transaction handles a bounded amount of node or relationship data.
    """
    load(
        neo4j_session,
        ECRImageLayerEnrichmentSchema(),
        memberships,
        batch_size=ECR_LAYER_BATCH_SIZE,
        lastupdated=aws_update_tag,
        Region=region,
        AWS_ID=current_aws_account_id,
    )

    has_layer_relationships = _build_has_layer_relationships(memberships)
    logger.info(
        "Loading %d ECR image HAS_LAYER relationships for region %s into graph.",
        len(has_layer_relationships),
        region,
    )
    load(
        neo4j_session,
        ECRImageHasLayerRelSchema(),
        has_layer_relationships,
        batch_size=ECR_LAYER_REL_BATCH_SIZE,
        lastupdated=aws_update_tag,
    )


async def fetch_image_layers_async(
    ecr_client: ECRClient,
    repo_images_list: list[dict],
    max_concurrent: int = 200,
    skip_digests: set[str] | None = None,
) -> tuple[
    dict[str, dict[str, list[str]]],
    dict[str, str],
    dict[str, str],
    dict[str, dict[str, Any]],
    bool,
    set[str],
]:
    """
    Fetch image layers for ECR images in parallel with caching and non-blocking I/O.

    Returns:
        - image_layers_data: Map of image URI to platform to diff_ids
        - image_digest_map: Map of image URI to image digest
        - history_by_diff_id: Map of diff_id to history command (created_by)
        - image_attestation_map: Map of image URI to provenance data
        - fetch_complete: False when a transient failure dropped an image
        - read_digests: Digests whose manifest was read and fully processed
    """
    image_layers_data: dict[str, dict[str, list[str]]] = {}
    image_digest_map: dict[str, str] = {}
    all_history_by_diff_id: dict[str, str] = {}
    image_attestation_map: dict[str, dict[str, Any]] = {}
    fetch_complete = True
    read_digests: set[str] = set()
    semaphore = asyncio.Semaphore(max_concurrent)
    skip_digests = skip_digests or set()

    # Cache for manifest fetches keyed by (repo_name, imageDigest)
    manifest_cache: dict[tuple[str, str], tuple[dict, str]] = {}
    # Lock for thread-safe cache access
    cache_lock = asyncio.Lock()
    # In-flight requests to coalesce duplicate fetches
    inflight: dict[tuple[str, str], asyncio.Task] = {}

    async def _fetch_and_cache_manifest(
        repo_name: str, digest_or_tag: str, accepted: list[str]
    ) -> tuple[dict, str]:
        """
        Fetch and cache manifest with double-checked locking and in-flight coalescing.
        """
        key = (repo_name, digest_or_tag)

        # Fast path: check cache without lock
        if key in manifest_cache:
            return manifest_cache[key]

        # Check for existing in-flight request
        task = inflight.get(key)
        if task is None:
            # Create new task for this manifest
            async def _do() -> tuple[dict, str]:
                # Fetch without holding the lock
                doc, mt = await batch_get_manifest(
                    ecr_client, repo_name, digest_or_tag, accepted
                )
                # Store result under lock (second check to avoid races)
                async with cache_lock:
                    return manifest_cache.setdefault(key, (doc, mt))

            task = asyncio.create_task(_do())
            inflight[key] = task

        try:
            return await task
        finally:
            # Clean up inflight entry
            inflight.pop(key, None)

    async def fetch_single_image_layers(
        repo_image: dict,
        http_client: httpx.AsyncClient,
    ) -> Optional[
        tuple[
            str,
            str,
            dict[str, list[str]],
            dict[str, str],
            dict[str, dict[str, Any]],
        ]
    ]:
        """
        Fetch layers for a single image and extract provenance if present.

        Returns tuple of (uri, digest, platform_layers, history_by_diff_id, provenance_by_image_uri) where:
        - uri: The image URI
        - digest: The image digest
        - platform_layers: Map of platform to list of layer diff_ids
        - history_by_diff_id: Map of diff_id to history command (created_by)
        - provenance_by_image_uri: Maps image URI to provenance info
        """
        # Caller guarantees these fields exist in every repo_image
        uri = repo_image["uri"]
        digest = repo_image["imageDigest"]
        repo_uri = repo_image["repo_uri"]

        # Extract repository name
        parts = repo_uri.split("/", 1)
        if len(parts) != 2:
            raise ValueError(f"Unexpected ECR repository URI format: {repo_uri}")
        repo_name = parts[1]

        platform_layers: dict[str, list[str]] = {}
        history_by_diff_id: dict[str, str] = {}
        provenance_by_image_uri: dict[str, dict[str, Any]] = {}

        # Each manifest or blob fetch holds one semaphore slot, and the HTTP pool
        # has one connection per slot. A manifest list frees its slot before it
        # fans out, so its children count against the same limit.
        async with semaphore:
            # Get manifest using optimized caching
            doc, media_type = await _fetch_and_cache_manifest(
                repo_name, digest, ALL_ACCEPTED
            )

            if not doc:
                return None

            manifest_media_type = (media_type or doc.get("mediaType", "")).lower()
            is_manifest_list = bool(
                doc.get("manifests") and manifest_media_type in INDEX_MEDIA_TYPES_LOWER
            )
            if not is_manifest_list:
                diff_map, hist_map, label_provenance = await _diff_ids_for_manifest(
                    ecr_client,
                    repo_name,
                    doc,
                    http_client,
                    None,
                )
                platform_layers.update(diff_map)
                history_by_diff_id.update(hist_map)
                if label_provenance:
                    provenance_by_image_uri[uri] = label_provenance

        if is_manifest_list:

            async def _process_child_manifest(
                manifest_ref: dict,
            ) -> tuple[
                dict[str, list[str]],
                dict[str, str],
                Optional[tuple[str, dict[str, str], bool]],
            ]:
                async with semaphore:
                    # Check if this is an attestation manifest
                    if (
                        manifest_ref.get("annotations", {}).get(
                            "vnd.docker.reference.type"
                        )
                        == "attestation-manifest"
                    ):
                        # Extract which child image this attestation is for
                        attests_child_digest = manifest_ref.get("annotations", {}).get(
                            "vnd.docker.reference.digest"
                        )
                        if not attests_child_digest:
                            return {}, {}, None

                        # Extract provenance from attestation (includes parent image and source info)
                        attestation_digest = manifest_ref.get("digest")
                        if attestation_digest:
                            provenance_info = (
                                await _extract_provenance_from_attestation(
                                    ecr_client,
                                    repo_name,
                                    attestation_digest,
                                    http_client,
                                )
                            )
                            if provenance_info:
                                # Return (attests_child_digest, provenance_info, is_fallback) tuple
                                return (
                                    {},
                                    {},
                                    (
                                        attests_child_digest,
                                        _mark_attestation_provenance(provenance_info),
                                        False,
                                    ),
                                )
                        return {}, {}, None

                    child_digest = manifest_ref.get("digest")
                    if not child_digest:
                        return {}, {}, None
                    if child_digest in skip_digests:
                        return {}, {}, None

                    # Use optimized caching for child manifest
                    child_doc, _ = await _fetch_and_cache_manifest(
                        repo_name,
                        child_digest,
                        [ECR_OCI_MANIFEST_MT, ECR_DOCKER_MANIFEST_MT],
                    )
                    if not child_doc:
                        return {}, {}, None

                    platform_hint = extract_platform_from_manifest(manifest_ref)
                    diff_map, history_map, label_provenance = (
                        await _diff_ids_for_manifest(
                            ecr_client,
                            repo_name,
                            child_doc,
                            http_client,
                            platform_hint,
                        )
                    )
                    provenance = (
                        (child_digest, label_provenance, True)
                        if label_provenance
                        else None
                    )
                    return diff_map, history_map, provenance

            # Process all child manifests in parallel
            child_tasks = [
                _process_child_manifest(manifest_ref)
                for manifest_ref in doc.get("manifests", [])
            ]
            child_results = await asyncio.gather(
                *child_tasks,
                return_exceptions=True,
            )

            # Merge results from successful child manifest processing
            # Track provenance by child digest for proper mapping. SLSA
            # attestation data overrides label fallback data for the same field.
            provenance_by_child_digest: dict[str, dict[str, Any]] = {}

            # An unexpected child error fails the sync, so it takes precedence
            # over a transient one, which would only skip this image.
            for result in child_results:
                if isinstance(result, BaseException) and not isinstance(
                    result, ECRLayerFetchTransientError
                ):
                    raise result

            transient_failures = [
                result
                for result in child_results
                if isinstance(result, ECRLayerFetchTransientError)
            ]
            if transient_failures:
                logger.warning(
                    "Discarding partial ECR manifest-list enrichment after "
                    "a child manifest failed: %s",
                    transient_failures[0],
                )
                raise transient_failures[0]

            for result in child_results:
                if isinstance(result, BaseException):
                    raise result
                layer_data, hist_data, provenance_data = result
                if layer_data:
                    platform_layers.update(layer_data)
                if hist_data:
                    history_by_diff_id.update(hist_data)
                if provenance_data:
                    child_digest, provenance_info, is_fallback = provenance_data
                    _merge_provenance(
                        provenance_by_child_digest,
                        child_digest,
                        provenance_info,
                        fallback=is_fallback,
                    )

            for child_digest, provenance_info in provenance_by_child_digest.items():
                provenance_by_image_uri[f"{repo_uri}@{child_digest}"] = provenance_info

        read_digests.add(digest)
        # Return if we found layers or provenance data.
        # Manifest lists may have provenance data without platform_layers.
        if platform_layers or provenance_by_image_uri:
            return (
                uri,
                digest,
                platform_layers,
                history_by_diff_id,
                provenance_by_image_uri,
            )

        return None

    async with httpx.AsyncClient(
        limits=httpx.Limits(
            max_connections=max_concurrent,
            max_keepalive_connections=max_concurrent,
        ),
    ) as http_client:

        async def _fetch_single_image_layers_with_uri(
            repo_image: dict,
        ) -> tuple[
            str,
            Optional[
                tuple[
                    str,
                    str,
                    dict[str, list[str]],
                    dict[str, str],
                    dict[str, dict[str, Any]],
                ]
            ],
        ]:
            try:
                return repo_image["uri"], await fetch_single_image_layers(
                    repo_image,
                    http_client,
                )
            except ECRLayerFetchTransientError as error:
                raise ECRLayerFetchTransientError(
                    f"{repo_image['uri']}: {error}"
                ) from error

        # Create tasks for all images
        tasks = [
            asyncio.create_task(
                _fetch_single_image_layers_with_uri(repo_image),
            )
            for repo_image in repo_images_list
        ]

        # Process with progress logging
        total = len(tasks)
        logger.info(
            f"Fetching layers for {total} images with {max_concurrent} concurrent connections..."
        )

        if not tasks:
            return (
                image_layers_data,
                image_digest_map,
                all_history_by_diff_id,
                image_attestation_map,
                fetch_complete,
                read_digests,
            )

        progress_interval = max(1, min(100, total // 10 or 1))
        completed = 0

        for task in asyncio.as_completed(tasks):
            try:
                _, result = await task
            except ECRLayerFetchTransientError as error:
                fetch_complete = False
                logger.warning(
                    "Skipping ECR layer extraction after transient failures were exhausted: %s",
                    error,
                )
                completed += 1
                if completed % progress_interval == 0 or completed == total:
                    percent = (completed / total) * 100
                    logger.info(
                        "Fetched layer metadata for %d/%d images (%.1f%%)",
                        completed,
                        total,
                        percent,
                    )
                continue
            except BaseException:
                # Drain sibling work before the client closes and the retry reuses this loop.
                for pending_task in tasks:
                    pending_task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise
            completed += 1

            if completed % progress_interval == 0 or completed == total:
                percent = (completed / total) * 100
                logger.info(
                    "Fetched layer metadata for %d/%d images (%.1f%%)",
                    completed,
                    total,
                    percent,
                )

            if result:
                uri, digest, layer_data, history_data, provenance_by_image_uri = result
                if not digest:
                    raise ValueError(f"Empty digest returned for image {uri}")
                image_layers_data[uri] = layer_data
                image_digest_map[uri] = digest
                if history_data:
                    all_history_by_diff_id.update(history_data)
                if provenance_by_image_uri:
                    for image_uri, provenance_info in provenance_by_image_uri.items():
                        _merge_provenance(
                            image_attestation_map,
                            image_uri,
                            provenance_info,
                            fallback=not provenance_info.get(
                                ATTESTATION_PROVENANCE_FIELD,
                            ),
                        )
                        if "@sha256:" in image_uri:
                            image_digest_map[image_uri] = image_uri.rsplit("@", 1)[1]

    logger.info(
        f"Successfully fetched layers for {len(image_layers_data)}/{len(repo_images_list)} images"
    )
    if all_history_by_diff_id:
        logger.info(
            f"Extracted history commands for {len(all_history_by_diff_id)} layers"
        )
    if image_attestation_map:
        logger.info(
            f"Found provenance metadata for {len(image_attestation_map)} images"
        )
    return (
        image_layers_data,
        image_digest_map,
        all_history_by_diff_id,
        image_attestation_map,
        fetch_complete,
        read_digests,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict,
    *,
    fetch_complete: bool = True,
) -> None:
    logger.debug("Running image layer cleanup job.")
    if not fetch_complete:
        logger.warning(
            "Skipping ECR image-layer cleanup because one or more layer fetches "
            "were incomplete.",
        )
        return
    run_scoped_analysis_job(
        "aws_ecr_image_layer_cleanup.json",
        neo4j_session,
        common_job_parameters,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    aioboto3_session: aioboto3.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict,
    *,
    aioboto3_session_factory: Callable[[], aioboto3.Session] | None = None,
) -> None:
    """
    Sync ECR image layers. This fetches detailed layer information for ECR images
    that already exist in the graph.

    Prerequisites: Basic ECR data (repositories and images) must already be loaded
    via the 'ecr' module before running this.

    Layer fetching can be slow for accounts with many container images.
    Credential recovery requires aioboto3_session_factory.
    """

    all_fetches_complete = True
    for region in regions:
        logger.info(
            "Syncing ECR image layers for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )

        # Query for ECR images with all their existing properties to preserve during layer sync
        query = """
        MATCH (img:AWSECRImage)<-[:IMAGE]-(repo_img:AWSECRRepositoryImage)<-[:REPO_IMAGE]-(repo:AWSECRRepository)
        MATCH (repo)<-[:RESOURCE]-(:AWSAccount {id: $AWS_ID})
        WHERE repo.region = $Region
        OPTIONAL MATCH (img)-[built_from:BUILT_FROM]->(parent:AWSECRImage)
        RETURN DISTINCT
            img.digest AS digest,
            repo_img.id AS uri,
            repo.uri AS repo_uri,
            img.type AS type,
            img.architecture AS architecture,
            img.os AS os,
            img.variant AS variant,
            img.attestation_type AS attestation_type,
            img.attests_digest AS attests_digest,
            img.media_type AS media_type,
            img.artifact_media_type AS artifact_media_type,
            img.child_image_digests AS child_image_digests,
            img.layer_diff_ids AS layer_diff_ids,
            img.source_uri AS source_uri,
            img.source_path_uri AS source_path_uri,
            img.source_revision AS source_revision,
            img.source_file AS source_file,
            img.invocation_uri AS invocation_uri,
            img.invocation_workflow AS invocation_workflow,
            img.invocation_run_number AS invocation_run_number,
            img.label_provenance_version AS label_provenance_version,
            parent.digest AS parent_image_digest,
            built_from.parent_image_uri AS parent_image_uri,
            built_from.from_attestation AS from_attestation,
            built_from.confidence AS confidence
        """
        from cartography.client.core.tx import read_list_of_dicts_tx

        ecr_images = neo4j_session.execute_read(
            read_list_of_dicts_tx, query, AWS_ID=current_aws_account_id, Region=region
        )

        # Build repo_images_list and existing_properties map
        repo_images_list = []
        existing_properties = {}
        seen_digests = set()

        for img_data in ecr_images:
            digest = img_data["digest"]
            image_type = img_data.get("type")

            if digest not in seen_digests:
                seen_digests.add(digest)

                # Store existing properties for ALL images to preserve during updates
                existing_properties[digest] = {
                    "type": image_type,
                    "architecture": img_data.get("architecture"),
                    "os": img_data.get("os"),
                    "variant": img_data.get("variant"),
                    "attestation_type": img_data.get("attestation_type"),
                    "attests_digest": img_data.get("attests_digest"),
                    "media_type": img_data.get("media_type"),
                    "artifact_media_type": img_data.get("artifact_media_type"),
                    "child_image_digests": img_data.get("child_image_digests"),
                    "layer_diff_ids": img_data.get("layer_diff_ids"),
                    "source_uri": img_data.get("source_uri"),
                    "source_path_uri": img_data.get("source_path_uri"),
                    "source_revision": img_data.get("source_revision"),
                    "source_file": img_data.get("source_file"),
                    "invocation_uri": img_data.get("invocation_uri"),
                    "invocation_workflow": img_data.get("invocation_workflow"),
                    "invocation_run_number": img_data.get("invocation_run_number"),
                    "label_provenance_version": img_data.get(
                        "label_provenance_version"
                    ),
                    "parent_image_digest": img_data.get("parent_image_digest"),
                    "parent_image_uri": img_data.get("parent_image_uri"),
                    "from_attestation": img_data.get("from_attestation"),
                    "confidence": img_data.get("confidence"),
                }

                repo_uri = img_data["repo_uri"]
                digest_uri = f"{repo_uri}@{digest}"

                # Fetch manifests for:
                # - Platform-specific images (type="image") - to get their layers
                # - Manifest lists (type="manifest_list") - to extract attestation parent image data
                # Skip only attestations since they don't have useful layer or parent data
                if image_type != "attestation":
                    repo_images_list.append(
                        {
                            "imageDigest": digest,
                            "uri": digest_uri,
                            "repo_uri": repo_uri,
                        }
                    )

        logger.info(
            f"Found {len(repo_images_list)} distinct ECR image digests in graph for region {region}"
        )

        complete_digests = get_complete_layer_digests(
            neo4j_session,
            ECR_LAYER_GRAPH,
            (image["imageDigest"] for image in repo_images_list),
            {"id": current_aws_account_id},
        )
        complete_digests |= _read_manifest_lists(existing_properties, complete_digests)
        repo_images_list, skipped_images = partition_layer_fetches(
            repo_images_list,
            complete_digests,
            digest_key="imageDigest",
        )
        skipped_digests = {
            image["imageDigest"] for image in skipped_images if image.get("imageDigest")
        }
        if skipped_digests:
            logger.info(
                "Skipping layer fetches for %d already-enriched ECR digests in %s",
                len(skipped_digests),
                region,
            )
            refresh_layer_closures(
                neo4j_session,
                ECR_LAYER_GRAPH,
                skipped_digests,
                {"id": current_aws_account_id},
                update_tag,
            )

        backfill_images = _label_provenance_backfill_candidates(
            skipped_images,
            existing_properties,
        )
        if backfill_images:
            logger.info(
                "Reading image config labels for %d already-enriched ECR digests in %s",
                len(backfill_images),
                region,
            )

        if not repo_images_list and not backfill_images:
            logger.debug(
                "No ECR image digests need layer fetching in region %s.",
                region,
            )
            continue

        # Fetch and load image layers using async ECR client
        if repo_images_list or backfill_images:
            logger.info(
                f"Starting to fetch layers for {len(repo_images_list)} images..."
            )

            async def _fetch_with_async_client(
                aioboto3_session: aioboto3.Session,
            ) -> tuple[
                dict[str, dict[str, list[str]]],
                dict[str, str],
                dict[str, str],
                dict[str, dict[str, Any]],
                bool,
                set[str],
                dict[str, dict[str, str]],
            ]:
                async with create_aioboto3_client(
                    aioboto3_session, "ecr", region_name=region
                ) as ecr_client:
                    layer_results = await fetch_image_layers_async(
                        ecr_client,
                        repo_images_list,
                        skip_digests=complete_digests,
                    )
                    label_provenance = await fetch_config_label_provenance_async(
                        ecr_client,
                        backfill_images,
                    )
                    return (*layer_results, label_provenance)

            # Use get_event_loop() + run_until_complete() to avoid tearing down loop
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                # No event loop in current thread, create one
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            for attempt in range(2):
                try:
                    (
                        image_layers_data,
                        image_digest_map,
                        history_by_diff_id,
                        image_attestation_map,
                        region_fetch_complete,
                        read_digests,
                        label_provenance_by_digest,
                    ) = loop.run_until_complete(
                        _fetch_with_async_client(aioboto3_session)
                    )
                    all_fetches_complete = (
                        all_fetches_complete and region_fetch_complete
                    )
                    break
                except ClientError as error:
                    error_code = error.response.get("Error", {}).get("Code")
                    if (
                        attempt == 1
                        or error_code not in CREDENTIAL_REFRESH_ERROR_CODES
                        or aioboto3_session_factory is None
                    ):
                        raise
                    logger.warning(
                        "Retrying ECR image layer sync in region %s with a fresh AWS credential chain after credential error %s.",
                        region,
                        error_code,
                    )
                    aioboto3_session = aioboto3_session_factory()

            logger.info(
                f"Successfully fetched layers for {len(image_layers_data)} images"
            )
            layers, memberships = transform_ecr_image_layers(
                image_layers_data,
                image_digest_map,
                history_by_diff_id,
                image_attestation_map,
                existing_properties,
            )
            load_ecr_image_layers(
                neo4j_session,
                layers,
                region,
                current_aws_account_id,
                update_tag,
            )
            load_ecr_image_layer_memberships(
                neo4j_session,
                memberships,
                region,
                current_aws_account_id,
                update_tag,
            )
            load_manifest_list_read_stamps(
                neo4j_session,
                read_digests,
                complete_digests
                | {membership["imageDigest"] for membership in memberships},
                existing_properties,
                region,
                current_aws_account_id,
                update_tag,
            )
            load_label_provenance_backfill(
                neo4j_session,
                label_provenance_by_digest,
                memberships,
                existing_properties,
                region,
                current_aws_account_id,
                update_tag,
            )

    cleanup(
        neo4j_session,
        common_job_parameters,
        fetch_complete=all_fetches_complete,
    )
