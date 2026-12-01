import hashlib
import json
import logging
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.graph.statement import GraphStatement
from cartography.models.trufflehog.finding import TruffleHogFindingSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# ExtraData is free-form per detector, so only keys known to hold display-safe
# metadata are kept. Anything else could carry part of the credential.
_EXTRA_DATA_FIELDS = ("account", "arn", "resource_type", "rotation_guide")
_CLEANUP_BATCH_SIZE = 1000


def parse_report(text: str, source: str) -> list[dict[str, Any]]:
    """Parse a report written by `trufflehog --json`: one result object per line."""
    results: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            result = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Line {line_number} of {source} is not valid JSON",
            ) from exc
        if not isinstance(result, dict) or "DetectorName" not in result:
            raise ValueError(
                f"Line {line_number} of {source} is not a TruffleHog result",
            )
        results.append(result)
    return results


def _finding_id(location: tuple[str, ...], occurrence: int) -> str:
    material = "\x1f".join((*location, str(occurrence)))
    return hashlib.sha256(material.encode()).hexdigest()


def transform_findings(
    results: list[dict[str, Any]],
    source: str,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    # The ID takes nothing from the secret itself, which would let a graph
    # reader confirm a guessed low-entropy password. Secrets that share every
    # displayed field are told apart by their order in the report instead; if
    # that order changes between runs, the twins only trade IDs.
    occurrences: dict[tuple[str, ...], int] = {}
    skipped = 0
    for result in results:
        docker = (result.get("SourceMetadata") or {}).get("Data", {}).get("Docker")
        # TruffleHog records the digest in `tag` only when the image was
        # scanned by digest. A tag reference cannot be matched to one image.
        image_digest = (docker or {}).get("tag") or ""
        if not image_digest.startswith("sha256:"):
            skipped += 1
            continue

        detector_name = result["DetectorName"]
        decoder_name = result.get("DecoderName") or ""
        file_path = docker.get("file") or ""
        layer_digest = docker.get("layer") or ""
        redacted = result.get("Redacted") or None
        extra_data = result.get("ExtraData") or {}
        location = (
            image_digest,
            layer_digest,
            file_path,
            detector_name,
            decoder_name,
            redacted or "",
        )
        occurrence = occurrences.get(location, 0)
        occurrences[location] = occurrence + 1

        findings.append(
            {
                "id": _finding_id(location, occurrence),
                "title": f"{detector_name} credential",
                "detector_name": detector_name,
                "detector_type": result.get("DetectorType"),
                "detector_description": result.get("DetectorDescription"),
                "decoder_name": decoder_name or None,
                "verified": bool(result.get("Verified")),
                "verification_error": result.get("VerificationError") or None,
                "redacted": redacted,
                "file_path": file_path or None,
                "layer_digest": layer_digest or None,
                "image_digest": image_digest,
                "image": docker.get("image") or None,
                "aws_access_key_id": redacted if detector_name == "AWS" else None,
                "is_canary": extra_data.get("is_canary") == "true",
                **{field: extra_data.get(field) for field in _EXTRA_DATA_FIELDS},
            },
        )
    if skipped:
        logger.warning(
            "Skipped %d TruffleHog result(s) in %s that were not from an image scanned by digest",
            skipped,
            source,
        )
    return findings


@timeit
def load_findings(
    neo4j_session: neo4j.Session,
    findings: list[dict[str, Any]],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        TruffleHogFindingSchema(),
        findings,
        lastupdated=update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    image_digests: set[str],
    update_tag: int,
) -> None:
    """
    Delete stale TruffleHog findings for the images reported in this run, and
    findings whose image has left the graph.

    `GraphJob.from_node_schema()` can scope cleanup only to a sub-resource, and
    TruffleHogFinding has none, so its cleanup would delete the findings of
    every image that went unreported, including one whose scan failed. These
    statements scope to the reported image digests instead, following
    `cleanup_zizmor_findings`. An empty report names no digest, so its image's
    findings stay until the image leaves the graph.
    """
    GraphJob(
        "Cleanup TruffleHog findings",
        [
            GraphStatement(
                """
                UNWIND $IMAGE_DIGESTS AS digest
                MATCH (n:TruffleHogFinding {image_digest: digest})
                WHERE n.lastupdated <> $UPDATE_TAG
                WITH n LIMIT $LIMIT_SIZE
                DETACH DELETE n
                """,
                {"IMAGE_DIGESTS": sorted(image_digests), "UPDATE_TAG": update_tag},
                iterative=True,
                iterationsize=_CLEANUP_BATCH_SIZE,
            ),
            GraphStatement(
                """
                MATCH (n:TruffleHogFinding)
                WHERE n.lastupdated <> $UPDATE_TAG
                  AND NOT (n)-[:AFFECTS]->(:Image)
                WITH n LIMIT $LIMIT_SIZE
                DETACH DELETE n
                """,
                {"UPDATE_TAG": update_tag},
                iterative=True,
                iterationsize=_CLEANUP_BATCH_SIZE,
            ),
        ],
        "trufflehog_cleanup",
    ).run(neo4j_session)
