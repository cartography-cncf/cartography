"""
GitHub Container Image Attestations Intelligence Module.

Pulls SLSA attestations for image digests via the GitHub Attestations API
and uses the parsed payload to enrich each image with ``source_uri``,
``source_revision`` and ``source_file``. The supply-chain matcher then
relies on those properties to draw ``PACKAGED_FROM`` edges back to the
``GitHubRepository`` that built the image.

Cross-run de-duplication: a digest is skipped when its image already holds the
``source_uri`` of one of its attestations — a previous sync already enriched it.
"""

import base64
import binascii
import json
import logging
from typing import Any
from urllib.parse import quote
from urllib.parse import urlsplit

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.github.container_images import get_ghcr_enriched_attestations
from cartography.graph.job import GraphJob
from cartography.intel.github.util import fetch_all_rest_api_pages
from cartography.intel.github.util import rest_api_base_url
from cartography.intel.supply_chain import normalize_vcs_url
from cartography.models.github.container_image_attestations import (
    GitHubContainerImageAttestationSchema,
)
from cartography.models.github.container_images import (
    GitHubContainerImageProvenanceSchema,
)
from cartography.util import DEFAULT_HTTP_TIMEOUT
from cartography.util import timeit

logger = logging.getLogger(__name__)

# A sigstore bundle is a few KB; the cap stops a corrupt length header from
# allocating gigabytes.
_BUNDLE_MAX_BYTES = 16 * 1024 * 1024


def _digests_from_manifests(raw_manifests: list[dict[str, Any]]) -> list[str]:
    seen: set[str] = set()
    digests: list[str] = []
    for manifest in raw_manifests:
        digest = manifest.get("_digest")
        if digest and digest not in seen:
            seen.add(digest)
            digests.append(digest)
    return digests


def _decode_dsse_payload(envelope: dict[str, Any]) -> dict[str, Any] | None:
    """Decode the in-toto statement carried in a DSSE envelope, if possible."""
    payload_b64 = envelope.get("payload")
    if not isinstance(payload_b64, str):
        return None
    try:
        decoded = base64.b64decode(payload_b64).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError) as exc:
        logger.debug("Failed to base64-decode DSSE payload: %s", exc)
        return None
    try:
        result = json.loads(decoded)
    except json.JSONDecodeError as exc:
        logger.debug("Failed to JSON-decode DSSE payload: %s", exc)
        return None
    return result if isinstance(result, dict) else None


def _snappy_decompress(data: bytes) -> bytes:
    """
    Decode raw Snappy, the format of the bundles GitHub serves at
    ``bundle_url``. The format is described at
    https://github.com/google/snappy/blob/main/format_description.txt.
    Raise ``ValueError`` if the data is malformed or the output would exceed
    ``_BUNDLE_MAX_BYTES``.
    """
    # The header is the output length as a little-endian base-128 varint.
    length = 0
    pos = 0
    for shift in range(0, 35, 7):
        if pos >= len(data):
            raise ValueError("Snappy data ends inside its length header")
        byte = data[pos]
        pos += 1
        length |= (byte & 0x7F) << shift
        if byte < 0x80:
            break
    else:
        raise ValueError("Snappy length header is longer than 5 bytes")
    if length > _BUNDLE_MAX_BYTES:
        raise ValueError("Snappy output would exceed the bundle size cap")

    out = bytearray()
    while pos < len(data):
        tag = data[pos]
        pos += 1
        kind = tag & 0x03
        # A literal of 61 or more bytes stores its length in 1 to 4 extra
        # bytes. A copy stores its offset in 1, 2, or 4 extra bytes.
        if kind == 0:
            extra = max((tag >> 2) - 59, 0)
        else:
            extra = (0, 1, 2, 4)[kind]
        if pos + extra > len(data):
            raise ValueError("Snappy data ends inside an element")
        value = int.from_bytes(data[pos : pos + extra], "little")
        pos += extra

        if kind == 0:
            size = (value if extra else tag >> 2) + 1
            if pos + size > len(data):
                raise ValueError("Snappy data ends inside a literal")
            out += data[pos : pos + size]
            pos += size
        else:
            if kind == 1:
                size = 4 + ((tag >> 2) & 0x07)
                offset = ((tag >> 5) << 8) | value
            else:
                size = (tag >> 2) + 1
                offset = value
            if not 0 < offset <= len(out):
                raise ValueError("Snappy copy points outside the output")
            start = len(out) - offset
            if size <= offset:
                out += out[start : start + size]
            else:
                # The copy overlaps its own output, which repeats the last
                # `offset` bytes.
                out += (out[start:] * (size // offset + 1))[:size]
        if len(out) > length:
            raise ValueError("Snappy output is longer than its header says")

    if len(out) != length:
        raise ValueError("Snappy output is shorter than its header says")
    return bytes(out)


def _fetch_bundle(bundle_url: str) -> dict[str, Any] | None:
    """
    Download the snappy-compressed sigstore bundle GitHub serves at
    ``bundle_url``. The URL is pre-signed storage, so it gets no GitHub token,
    and it is never logged because its query string is the signature.
    """
    try:
        response = requests.get(bundle_url, timeout=DEFAULT_HTTP_TIMEOUT)
        response.raise_for_status()
        bundle = json.loads(_snappy_decompress(response.content))
    except (requests.RequestException, ValueError, RecursionError) as exc:
        logger.warning(
            "Skipping a GitHub attestation whose bundle could not be fetched "
            "or decoded: %s",
            type(exc).__name__,
        )
        return None
    return bundle if isinstance(bundle, dict) else None


def _normalize_source_uri(uri: str | None) -> str | None:
    """
    Return the repository URL a SLSA source URI names, so it can equal
    ``GitHubRepository.id``. ``git+https://github.com/acme/api.git@refs/heads/main``
    and ``git+ssh://git@github.com/acme/api.git@refs/heads/main`` both become
    ``https://github.com/acme/api``. A URI that names no repository, such as
    ``pkg:docker/python@3.12``, is returned as-is.
    """
    if not uri:
        return uri
    if uri.startswith("git+"):
        parts = urlsplit(uri[len("git+") :])
        uri = parts._replace(path=parts.path.partition("@")[0]).geturl()
    if uri.startswith("ssh://"):
        parts = urlsplit(uri)
        uri = f"https://{parts.hostname}{parts.path}"
    if uri.startswith(("https://", "http://", "git@")):
        return normalize_vcs_url(uri)
    return uri


def _extract_provenance(statement: dict[str, Any]) -> dict[str, str | None]:
    """
    Pull source URI / revision / file out of a SLSA in-toto statement.

    Supports SLSA Provenance v1 (predicate.buildDefinition.externalParameters)
    and the older v0.2 layout (predicate.invocation.configSource). Falls back
    to ``None`` for fields we can't resolve.
    """
    predicate = statement.get("predicate") or {}
    source_uri: str | None = None
    source_revision: str | None = None
    source_file: str | None = None

    build_def = predicate.get("buildDefinition") or {}

    # Resolved dependencies carry the actual commit SHA — preferred over the ref.
    resolved_deps = build_def.get("resolvedDependencies") or []
    if isinstance(resolved_deps, list) and resolved_deps:
        first = resolved_deps[0]
        if isinstance(first, dict):
            source_uri = first.get("uri") or source_uri
            digest = first.get("digest") or {}
            if isinstance(digest, dict):
                source_revision = (
                    digest.get("gitCommit") or digest.get("sha1") or source_revision
                )

    external = build_def.get("externalParameters") or {}
    if isinstance(external, dict):
        workflow = external.get("workflow") or {}
        if isinstance(workflow, dict):
            # The workflow.repository is the cleaner human-friendly URL.
            source_uri = workflow.get("repository") or source_uri
            source_revision = source_revision or workflow.get("ref")
            source_file = workflow.get("path") or source_file

    invocation = predicate.get("invocation") or {}
    if isinstance(invocation, dict):
        config_source = invocation.get("configSource") or {}
        if isinstance(config_source, dict):
            source_uri = source_uri or config_source.get("uri")
            digest = config_source.get("digest") or {}
            if isinstance(digest, dict) and not source_revision:
                source_revision = digest.get("sha1") or digest.get("gitCommit")
            source_file = source_file or config_source.get("entryPoint")

    return {
        "source_uri": _normalize_source_uri(source_uri),
        "source_revision": source_revision,
        "source_file": source_file,
    }


def _attestations_endpoint(organization: str, digest: str) -> str:
    # 100 is the documented per_page max for this endpoint.
    return (
        f"/orgs/{quote(organization)}/attestations/{quote(digest, safe='')}"
        f"?per_page=100"
    )


@timeit
def get_attestations_for_digest(
    token: Any,
    api_url: str,
    organization: str,
    digest: str,
) -> list[dict[str, Any]]:
    """Fetch attestations for one image digest, paginated.

    Per the GitHub Attestations REST API, a 404 on
    ``/orgs/{org}/attestations/{digest}`` is the documented response when the
    digest has no attestations (it is *not* an error). The shared paginated
    helper already converts 404 to ``[]``; every other HTTP error propagates
    so the sync aborts before cleanup runs and existing attestation nodes
    are not silently purged.
    """
    base_url = rest_api_base_url(api_url)
    endpoint = _attestations_endpoint(organization, digest)
    attestations = fetch_all_rest_api_pages(
        token,
        base_url,
        endpoint,
        result_key="attestations",
    )
    for attestation in attestations:
        if not attestation.get("bundle") and attestation.get("bundle_url"):
            attestation["bundle"] = _fetch_bundle(attestation["bundle_url"])
    return attestations


def transform_attestations(
    organization: str,
    attestations_by_digest: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Build (attestation_rows, image_provenance_rows). Each attestation produces
    a ``GitHubContainerImageAttestation`` node; the most informative one per
    digest also populates the provenance enrichment row used by
    ``GitHubContainerImageProvenanceSchema``.

    An attestation without a bundle, inline or fetched from ``bundle_url``, is
    skipped so the graph holds no row without extractable provenance.
    """
    attestation_rows: list[dict[str, Any]] = []
    provenance_by_digest: dict[str, dict[str, Any]] = {}

    for digest, attestations in attestations_by_digest.items():
        for idx, attestation in enumerate(attestations):
            bundle = attestation.get("bundle")
            if not bundle:
                continue
            envelope = bundle.get("dsseEnvelope") or {}
            if not isinstance(envelope, dict):
                continue
            statement = _decode_dsse_payload(envelope) or {}
            predicate_type = statement.get("predicateType") or attestation.get(
                "predicate_type",
            )
            provenance = _extract_provenance(statement)

            row_id = f"{organization}:{digest}:{predicate_type or 'unknown'}:{idx}"
            attestation_rows.append(
                {
                    "id": row_id,
                    "bundle_id": attestation.get("id"),
                    "predicate_type": predicate_type,
                    "attests_digest": digest,
                    "source_uri": provenance["source_uri"],
                    "source_revision": provenance["source_revision"],
                    "source_file": provenance["source_file"],
                },
            )

            existing = provenance_by_digest.get(digest)
            # Prefer the first attestation that yields a usable source_uri.
            if existing is None or (
                not existing.get("source_uri") and provenance["source_uri"]
            ):
                provenance_by_digest[digest] = {
                    "digest": digest,
                    "source_uri": provenance["source_uri"],
                    "source_revision": provenance["source_revision"],
                    "source_file": provenance["source_file"],
                    "parent_image_uri": None,
                    "parent_image_digest": None,
                }

    # A row without a source would null the source an image label already set.
    return attestation_rows, [
        provenance
        for provenance in provenance_by_digest.values()
        if provenance["source_uri"]
    ]


@timeit
def load_attestations(
    neo4j_session: neo4j.Session,
    rows: list[dict[str, Any]],
    org_url: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        GitHubContainerImageAttestationSchema(),
        rows,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_image_provenance(
    neo4j_session: neo4j.Session,
    rows: list[dict[str, Any]],
    org_url: str,
    update_tag: int,
) -> None:
    if not rows:
        return
    load(
        neo4j_session,
        GitHubContainerImageProvenanceSchema(),
        rows,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def cleanup_attestations(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        GitHubContainerImageAttestationSchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def sync_container_image_attestations(
    neo4j_session: neo4j.Session,
    token: Any,
    api_url: str,
    organization: str,
    raw_manifests: list[dict[str, Any]],
    update_tag: int,
    common_job_parameters: dict[str, Any],
    additional_observed_digests: set[str] | None = None,
) -> None:
    """
    Sync attestations for every digest seen this run.

    ``additional_observed_digests`` carries digests that the container-images
    sync observed in the GHCR versions API but skipped via cross-run dedup —
    they are still live in GHCR even though their manifest was not re-fetched,
    so we must refresh ``lastupdated`` on their attestation nodes too.
    """
    org_url = f"https://github.com/{organization}"
    digests = list(_digests_from_manifests(raw_manifests))
    if additional_observed_digests:
        seen = set(digests)
        for d in additional_observed_digests:
            if d not in seen:
                digests.append(d)
                seen.add(d)
    enriched_attestations = get_ghcr_enriched_attestations(neo4j_session, org_url)
    skip = {row["attests_digest"] for row in enriched_attestations}

    attestations_by_digest: dict[str, list[dict[str, Any]]] = {}
    observed_and_skipped: set[str] = set()
    bundle_fetch_failed = False
    for digest in digests:
        if digest in skip:
            observed_and_skipped.add(digest)
            continue
        attestations = get_attestations_for_digest(
            token,
            api_url,
            organization,
            digest,
        )
        if attestations:
            attestations_by_digest[digest] = attestations
        bundle_fetch_failed |= any(
            not att.get("bundle") and att.get("bundle_url") for att in attestations
        )

    attestation_rows, provenance_rows = transform_attestations(
        organization,
        attestations_by_digest,
    )
    if attestation_rows:
        logger.info(
            "Loading %d GHCR attestation nodes for %s",
            len(attestation_rows),
            organization,
        )
        load_attestations(neo4j_session, attestation_rows, org_url, update_tag)
    if provenance_rows:
        load_image_provenance(neo4j_session, provenance_rows, org_url, update_tag)

    # Reload the stored attestations of digests skipped via cross-run dedup;
    # otherwise cleanup reaps the still-live attestation nodes.
    load_attestations(
        neo4j_session,
        [
            row
            for row in enriched_attestations
            if row["attests_digest"] in observed_and_skipped
        ],
        org_url,
        update_tag,
    )

    if bundle_fetch_failed:
        # The attestations behind a failed download may still be stored, and
        # cleanup would delete them as if GitHub no longer served them.
        logger.warning(
            "Skipping GHCR attestation cleanup for %s: a bundle download failed.",
            organization,
        )
        return
    cleanup_params = dict(common_job_parameters)
    cleanup_params["org_url"] = org_url
    cleanup_attestations(neo4j_session, cleanup_params)
