import logging

import neo4j

import cartography.intel.cursor.apikeyevents
import cartography.intel.cursor.team
import cartography.intel.cursor.users
from cartography.config import Config
from cartography.intel.cursor.util import build_session
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def start_cursor_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of Cursor data. Otherwise warn
    and exit.

    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.cursor_api_key:
        logger.info(
            "Cursor import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    api_session = build_session(config.cursor_api_key)
    team_id = cartography.intel.cursor.team.sync(
        neo4j_session,
        api_session,
        config.update_tag,
    )
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "TEAM_ID": team_id,
    }

    # Users load before events so that PERFORMED edges find their users.
    users = cartography.intel.cursor.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
    )
    cartography.intel.cursor.apikeyevents.sync(
        neo4j_session,
        api_session,
        users,
        common_job_parameters,
    )
