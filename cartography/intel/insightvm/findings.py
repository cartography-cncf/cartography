import logging
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.insightvm.util import iter_resources
from cartography.models.insightvm.finding import InsightVMFindingSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


def transform_findings(
    findings: list[dict],
    console_id: str,
    asset_id: str,
) -> list[dict[str, Any]]:
    asset_node_id = f"{console_id}/{asset_id}"
    result = []
    for finding in findings:
        vuln_id = finding["id"]
        result.append(
            {
                "id": f"{console_id}/{asset_id}/{vuln_id}",
                "vulnerability_id": vuln_id,
                "asset_node_id": asset_node_id,
                "vulnerability_node_id": f"{console_id}/{vuln_id}",
                "status": finding.get("status"),
                "since": finding.get("since"),
                "instances": finding.get("instances"),
            }
        )
    return result


@timeit
def sync_findings(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    base_url: str,
    console_id: str,
    update_tag: int,
    asset_ids: list[str],
    *,
    verify: bool,
) -> None:
    def records() -> Iterator[dict[str, Any]]:
        count = 0
        for asset_id in asset_ids:
            for page in iter_resources(
                session,
                base_url,
                f"/api/3/assets/{asset_id}/vulnerabilities",
                verify=verify,
            ):
                transformed = transform_findings(page, console_id, asset_id)
                count += len(transformed)
                yield from transformed
        logger.info(
            "Loaded %d InsightVM findings for console %s.",
            count,
            console_id,
        )

    load(
        neo4j_session,
        InsightVMFindingSchema(),
        records(),
        lastupdated=update_tag,
        INSIGHTVM_CONSOLE_ID=console_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(InsightVMFindingSchema(), common_job_parameters).run(
        neo4j_session
    )
