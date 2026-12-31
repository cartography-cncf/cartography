import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.cursor.util import get_json
from cartography.models.cursor.user import CursorUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: dict[str, Any],
) -> list[dict[str, Any]]:
    team_id = common_job_parameters["TEAM_ID"]
    users = transform(get(api_session), team_id)
    load_users(neo4j_session, users, team_id, common_job_parameters["UPDATE_TAG"])
    cleanup(neo4j_session, common_job_parameters)
    return users


@timeit
def get(api_session: requests.Session) -> list[dict[str, Any]]:
    return get_json(api_session, "/teams/members")["teamMembers"]


def transform(members: list[dict[str, Any]], team_id: str) -> list[dict[str, Any]]:
    # Cursor user IDs are global, but a role and removal belong to one team, so
    # each team holds its own CursorUser node for the user.
    return [
        {
            "id": f"{team_id}/{member['id']}",
            "user_id": member["id"],
            "email": member["email"],
            "name": member.get("name"),
            "role": member.get("role"),
            "is_removed": member.get("isRemoved"),
        }
        for member in members
    ]


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    team_id: str,
    update_tag: int,
) -> None:
    logger.info("Loading %d Cursor users for team %s", len(data), team_id)
    load(
        neo4j_session,
        CursorUserSchema(),
        data,
        lastupdated=update_tag,
        TEAM_ID=team_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(CursorUserSchema(), common_job_parameters).run(
        neo4j_session,
    )
