import logging

import neo4j

from cartography.config import Config
from cartography.intel.fivetran.governance import sync
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_fivetran_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    account_id = config.fivetran_account_id
    api_key = config.fivetran_api_key
    api_secret = config.fivetran_api_secret
    if not any((account_id, api_key, api_secret)):
        logger.info("Fivetran is not configured - skipping module")
        return
    if not (account_id and api_key and api_secret):
        raise ValueError("Fivetran requires an account ID, API key, and API secret")
    sync(neo4j_session, account_id, api_key, api_secret, config.update_tag)
