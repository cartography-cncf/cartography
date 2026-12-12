import logging

import neo4j

from cartography.config import Config
from cartography.intel.snipeit import asset
from cartography.intel.snipeit import user
from cartography.intel.snipeit.util import snipeit_scoped_id
from cartography.stats import get_stats_client
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)


def migrate_legacy_tenant(
    neo4j_session: neo4j.Session,
    legacy_tenant_id: str,
    tenant_id: str,
) -> None:
    # DEPRECATED: renames the tenant node that earlier versions keyed on --snipeit-tenant-id
    # alone. Remove in v1.0.0.
    run_analysis_job(
        "snipeit_tenant_id_migration.json",
        neo4j_session,
        {"LEGACY_TENANT_ID": legacy_tenant_id, "TENANT_ID": tenant_id},
    )


@timeit
def start_snipeit_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if (
        config.snipeit_base_uri is None
        or config.snipeit_token is None
        or config.snipeit_tenant_id is None
    ):
        logger.warning(
            "Required parameter(s) missing. Skipping sync.",
        )
        return

    # Two Snipe-IT servers can be configured with the same tenant id, so the tenant node
    # is keyed on the server too, and one server's cleanup never reaches the other's.
    tenant_id = snipeit_scoped_id(
        config.snipeit_base_uri, "tenants", config.snipeit_tenant_id
    )
    migrate_legacy_tenant(neo4j_session, config.snipeit_tenant_id, tenant_id)
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "TENANT_ID": tenant_id,
    }

    # Ingest SnipeIT users and assets
    user.sync(
        neo4j_session,
        common_job_parameters,
        config.snipeit_base_uri,
        config.snipeit_token,
    )
    asset.sync(
        neo4j_session,
        common_job_parameters,
        config.snipeit_base_uri,
        config.snipeit_token,
    )
