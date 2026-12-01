import logging

import neo4j

import cartography.intel.snyk.issues
import cartography.intel.snyk.orgs
import cartography.intel.snyk.projects
import cartography.intel.snyk.targets
from cartography.config import Config
from cartography.intel.snyk.util import build_session
from cartography.intel.snyk.util import DEFAULT_BASE_URL
from cartography.stats import get_stats_client
from cartography.util import merge_module_sync_metadata
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)


@timeit
def start_snyk_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    Sync one Snyk organization: its targets, projects, and issues.
    """
    if not config.snyk_api_key or not config.snyk_org_id:
        logger.info(
            "Snyk import is not configured - skipping this module. "
            "Set the API token and organization id to enable."
        )
        return
    if not config.update_tag:
        logger.error("Cartography update tag not provided.")
        return

    base_url = config.snyk_base_url or DEFAULT_BASE_URL
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "ORG_ID": config.snyk_org_id,
    }
    session = build_session(config.snyk_api_key)

    cartography.intel.snyk.orgs.sync(
        neo4j_session,
        session,
        base_url,
        config.snyk_org_id,
        config.update_tag,
        common_job_parameters,
    )
    org_id = common_job_parameters["ORG_ID"]
    cartography.intel.snyk.targets.sync(
        neo4j_session,
        session,
        base_url,
        org_id,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.snyk.projects.sync(
        neo4j_session,
        session,
        base_url,
        org_id,
        config.update_tag,
        common_job_parameters,
    )
    cartography.intel.snyk.issues.sync(
        neo4j_session,
        session,
        base_url,
        org_id,
        config.update_tag,
        common_job_parameters,
    )

    # Cleanup runs only after every collection loaded. A failed read raises
    # before this point, so a partial sync does not delete last-known data.
    cartography.intel.snyk.issues.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.snyk.projects.cleanup(neo4j_session, common_job_parameters)
    cartography.intel.snyk.targets.cleanup(neo4j_session, common_job_parameters)

    merge_module_sync_metadata(
        neo4j_session,
        group_type="SnykOrg",
        group_id=org_id,
        synced_type="SnykData",
        update_tag=config.update_tag,
        stat_handler=stat_handler,
    )
