import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.cursor.util import get_json
from cartography.models.cursor.team import CursorTeamSchema
from cartography.util import timeit


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    update_tag: int,
) -> str:
    team_id = get_team_id(api_session)
    load(
        neo4j_session,
        CursorTeamSchema(),
        [{"id": team_id}],
        lastupdated=update_tag,
    )
    return team_id


@timeit
def get_team_id(api_session: requests.Session) -> str:
    # The Admin API has no endpoint that describes the key's own team. The audit
    # log echoes the team it was queried for.
    body = get_json(api_session, "/teams/audit-logs", {"pageSize": 1})
    return str(body["params"]["teamId"])
