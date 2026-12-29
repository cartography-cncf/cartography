import logging

import neo4j

import cartography.intel.insightvm.assets
import cartography.intel.insightvm.findings
import cartography.intel.insightvm.vulnerabilities
from cartography.config import Config
from cartography.intel.insightvm.util import console_id
from cartography.intel.insightvm.util import insightvm_session
from cartography.stats import get_stats_client
from cartography.util import merge_module_sync_metadata
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)


@timeit
def start_insightvm_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    Sync assets, vulnerability definitions, and per-asset findings from one
    InsightVM Security Console (API v3).
    """
    if (
        not config.insightvm_url
        or not config.insightvm_username
        or not config.insightvm_password
    ):
        logger.info(
            "InsightVM import is not configured - skipping this module. "
            "Set the console URL, username, and password to enable."
        )
        return
    if not config.update_tag:
        logger.error("Cartography update tag not provided.")
        return

    tenant_id = console_id(config.insightvm_url, config.insightvm_tenant_id)
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "INSIGHTVM_CONSOLE_ID": tenant_id,
    }
    session = insightvm_session(config.insightvm_username, config.insightvm_password)
    verify = config.insightvm_verify_tls

    asset_ids = cartography.intel.insightvm.assets.sync_assets(
        neo4j_session,
        session,
        config.insightvm_url,
        tenant_id,
        config.update_tag,
        verify=verify,
    )
    cartography.intel.insightvm.vulnerabilities.sync_vulnerabilities(
        neo4j_session,
        session,
        config.insightvm_url,
        tenant_id,
        config.update_tag,
        verify=verify,
    )
    cartography.intel.insightvm.findings.sync_findings(
        neo4j_session,
        session,
        config.insightvm_url,
        tenant_id,
        config.update_tag,
        asset_ids,
        verify=verify,
    )

    # Cleanup runs only after every collection loaded. A failed read raises
    # before this point, so a partial sync does not delete last-known data.
    cartography.intel.insightvm.findings.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.insightvm.vulnerabilities.cleanup(
        neo4j_session,
        common_job_parameters,
    )
    cartography.intel.insightvm.assets.cleanup(neo4j_session, common_job_parameters)

    merge_module_sync_metadata(
        neo4j_session,
        group_type="InsightVMConsole",
        group_id=tenant_id,
        synced_type="InsightVMData",
        update_tag=config.update_tag,
        stat_handler=stat_handler,
    )
