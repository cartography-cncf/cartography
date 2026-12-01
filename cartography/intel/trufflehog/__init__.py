import logging
from collections.abc import Iterator
from typing import Any

import neo4j

from cartography.config import Config
from cartography.intel.common.object_store import filter_report_refs
from cartography.intel.common.object_store import ObjectStoreError
from cartography.intel.common.object_store import read_text_report
from cartography.intel.common.object_store import ReportReader
from cartography.intel.common.report_reader_builder import (
    build_report_reader_for_source,
)
from cartography.intel.common.report_source import parse_report_source
from cartography.intel.trufflehog.findings import cleanup
from cartography.intel.trufflehog.findings import iter_report_results
from cartography.intel.trufflehog.findings import load_findings
from cartography.intel.trufflehog.findings import transform_findings
from cartography.intel.trufflehog.findings import TruffleHogReportError
from cartography.stats import get_stats_client
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)

_REPORT_SUFFIXES = (".json", ".jsonl")


def _noting_digests(
    findings: Iterator[dict[str, Any]],
    digests: set[str],
) -> Iterator[dict[str, Any]]:
    for finding in findings:
        digests.add(finding["image_digest"])
        yield finding


@timeit
def sync_trufflehog_from_report_reader(
    neo4j_session: neo4j.Session,
    reader: ReportReader,
    update_tag: int,
) -> None:
    logger.info("Using TruffleHog results from %s", reader.source_uri)

    refs = filter_report_refs(
        reader.list_reports(),
        predicate=lambda ref: ref.name.endswith(_REPORT_SUFFIXES),
    )
    if not refs:
        logger.warning(
            "TruffleHog sync was configured, but no reports were found in %s",
            reader.source_uri,
        )
        return

    reported_digests: set[str] = set()
    for ref in refs:
        report_digests: set[str] = set()
        try:
            results = iter_report_results(read_text_report(reader, ref), ref.uri)
            load_findings(
                neo4j_session,
                _noting_digests(transform_findings(results, ref.uri), report_digests),
                update_tag,
            )
        except (ObjectStoreError, TruffleHogReportError) as exc:
            # Findings loaded before the bad line stay; the image is left out of
            # cleanup, so the findings of earlier runs stay too.
            logger.error("Failed to read TruffleHog report %s: %s", ref.uri, exc)
            continue
        reported_digests |= report_digests
        stat_handler.incr("trufflehog_reports_processed")

    cleanup(neo4j_session, reported_digests, update_tag)


@timeit
def start_trufflehog_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.trufflehog_source:
        logger.info(
            "TruffleHog configuration not provided. Skipping TruffleHog ingestion.",
        )
        return

    source = parse_report_source(config.trufflehog_source)
    with build_report_reader_for_source(source, config=config) as reader:
        sync_trufflehog_from_report_reader(neo4j_session, reader, config.update_tag)
