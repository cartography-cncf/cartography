import logging
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.insightvm.util import iter_resources
from cartography.models.insightvm.vulnerability import InsightVMVulnerabilitySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


def transform_vulnerabilities(
    vulnerabilities: list[dict],
    console_id: str,
) -> list[dict[str, Any]]:
    result = []
    for vulnerability in vulnerabilities:
        vuln_id = vulnerability["id"]
        cvss = vulnerability.get("cvss") or {}
        v3 = cvss.get("v3") or {}
        result.append(
            {
                "id": f"{console_id}/{vuln_id}",
                "vulnerability_id": vuln_id,
                "title": vulnerability.get("title"),
                "severity": vulnerability.get("severity"),
                "severity_score": vulnerability.get("severityScore"),
                "cvss_v3_score": v3.get("score"),
                "risk_score": vulnerability.get("riskScore"),
                "published": vulnerability.get("published"),
                "cve_ids": vulnerability.get("cves") or [],
            }
        )
    return result


@timeit
def sync_vulnerabilities(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    base_url: str,
    console_id: str,
    update_tag: int,
    *,
    verify: bool,
) -> None:
    def records() -> Iterator[dict[str, Any]]:
        count = 0
        for page in iter_resources(
            session,
            base_url,
            "/api/3/vulnerabilities",
            verify=verify,
        ):
            transformed = transform_vulnerabilities(page, console_id)
            count += len(transformed)
            yield from transformed
        logger.info(
            "Loaded %d InsightVM vulnerabilities for console %s.",
            count,
            console_id,
        )

    load(
        neo4j_session,
        InsightVMVulnerabilitySchema(),
        records(),
        lastupdated=update_tag,
        INSIGHTVM_CONSOLE_ID=console_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        InsightVMVulnerabilitySchema(),
        common_job_parameters,
    ).run(neo4j_session)
