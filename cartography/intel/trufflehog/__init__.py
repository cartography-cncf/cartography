import logging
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


@timeit
def sync_trufflehog_from_report_reader(
    neo4j_session: neo4j.Session,
    reader: ReportReader,
    update_tag: int,
    common_job_parameters: dict[str, Any],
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

    unread_reports = 0
    for ref in refs:
        try:
            results = iter_report_results(read_text_report(reader, ref), ref.uri)
            load_findings(
                neo4j_session,
                transform_findings(results, ref.uri),
                update_tag,
            )
        except (ObjectStoreError, TruffleHogReportError) as exc:
            logger.error("Failed to read TruffleHog report %s: %s", ref.uri, exc)
            unread_reports += 1
            continue
        stat_handler.incr("trufflehog_reports_processed")

    # Cleanup is unscoped, so a report that could not be read would delete the
    # findings of its image from a previous run.
    if unread_reports:
        logger.warning(
            "Skipping TruffleHog cleanup because %d report(s) could not be read.",
            unread_reports,
        )
        return

    cleanup(neo4j_session, common_job_parameters)


@timeit
def start_trufflehog_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.trufflehog_source:
        logger.info(
            "TruffleHog configuration not provided. Skipping TruffleHog ingestion.",
        )
        return

    source = parse_report_source(config.trufflehog_source)
    common_job_parameters = {"UPDATE_TAG": config.update_tag}
    with build_report_reader_for_source(source, config=config) as reader:
        sync_trufflehog_from_report_reader(
            neo4j_session,
            reader,
            config.update_tag,
            common_job_parameters,
        )
