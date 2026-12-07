import logging

import neo4j

from cartography.config import Config
from cartography.intel.fivetran.governance import sync
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_fivetran_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not (
        config.fivetran_account_id
        and config.fivetran_api_key
        and config.fivetran_api_secret
    ):
        logger.info(
            "Fivetran account ID or API credentials not configured - skipping module"
        )
        return
    sync(
        neo4j_session,
        config.fivetran_account_id,
        config.fivetran_api_key,
        config.fivetran_api_secret,
        config.update_tag,
    )
