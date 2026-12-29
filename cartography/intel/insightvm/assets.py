import logging
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.insightvm.util import iter_resources
from cartography.models.insightvm.asset import InsightVMAssetSchema
from cartography.models.insightvm.console import InsightVMConsoleSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


def transform_assets(assets: list[dict], console_id: str) -> list[dict[str, Any]]:
    result = []
    for asset in assets:
        asset_id = str(asset["id"])
        counts = asset.get("vulnerabilities") or {}
        fingerprint = asset.get("osFingerprint") or {}
        result.append(
            {
                "id": f"{console_id}/{asset_id}",
                "asset_id": asset_id,
                "host_name": asset.get("hostName"),
                "ip": asset.get("ip"),
                "mac": asset.get("mac"),
                "os": asset.get("os"),
                "os_product": fingerprint.get("product"),
                "os_version": fingerprint.get("version"),
                "os_architecture": fingerprint.get("architecture"),
                "risk_score": asset.get("riskScore"),
                "assessed_for_vulnerabilities": asset.get("assessedForVulnerabilities"),
                "vulnerabilities_critical": counts.get("critical"),
                "vulnerabilities_severe": counts.get("severe"),
                "vulnerabilities_moderate": counts.get("moderate"),
                "vulnerabilities_total": counts.get("total"),
                "vulnerability_exploits": counts.get("exploits"),
            }
        )
    return result


@timeit
def sync_assets(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    base_url: str,
    console_id: str,
    update_tag: int,
    *,
    verify: bool,
) -> list[str]:
    """
    Load every asset page, and return the console asset ids.

    Only the ids are kept. Finding sync uses them to request each asset's
    vulnerabilities without holding the asset payloads again.
    """
    asset_ids: list[str] = []

    def records() -> Iterator[dict[str, Any]]:
        for page in iter_resources(
            session,
            base_url,
            "/api/3/assets",
            verify=verify,
        ):
            transformed = transform_assets(page, console_id)
            asset_ids.extend(item["asset_id"] for item in transformed)
            yield from transformed

    load(
        neo4j_session,
        InsightVMConsoleSchema(),
        [{"id": console_id}],
        lastupdated=update_tag,
    )
    load(
        neo4j_session,
        InsightVMAssetSchema(),
        records(),
        lastupdated=update_tag,
        INSIGHTVM_CONSOLE_ID=console_id,
    )
    logger.info(
        "Loaded %d InsightVM assets for console %s.", len(asset_ids), console_id
    )
    return asset_ids


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(InsightVMAssetSchema(), common_job_parameters).run(
        neo4j_session
    )
