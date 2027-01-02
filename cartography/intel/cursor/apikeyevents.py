import logging
from collections import Counter
from collections.abc import Generator
from collections.abc import Iterable
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.cursor.util import get_audit_log_pages
from cartography.models.cursor.apikeyevent import CursorAPIKeyEventSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

EVENT_TYPES = ["user_api_key", "team_api_key", "api_key", "service_account"]
# Every fine-grained key expires within a year, so a year of events covers the
# creation of each one that can still work.
LOOKBACK = timedelta(days=365)
# The audit log rejects a longer date range in one request.
MAX_WINDOW = timedelta(days=30)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    users: list[dict[str, Any]],
    common_job_parameters: dict[str, Any],
) -> None:
    team_id = common_job_parameters["TEAM_ID"]
    user_ids_by_email = map_user_ids_by_email(users)
    load_events(
        neo4j_session,
        (
            event
            for page in get(api_session)
            for event in transform(page, team_id, user_ids_by_email)
        ),
        team_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


def get(
    api_session: requests.Session,
) -> Generator[list[dict[str, Any]], None, None]:
    end = datetime.now(timezone.utc)
    window_start = end - LOOKBACK
    while window_start < end:
        window_end = min(window_start + MAX_WINDOW, end)
        yield from get_audit_log_pages(
            api_session,
            EVENT_TYPES,
            int(window_start.timestamp() * 1000),
            int(window_end.timestamp() * 1000),
        )
        window_start = window_end


def map_user_ids_by_email(users: list[dict[str, Any]]) -> dict[str, str]:
    # A new member can take over the email of a removed one, so an email that two
    # members share identifies neither.
    counts = Counter(user["email"].lower() for user in users)
    return {
        user["email"].lower(): user["id"]
        for user in users
        if counts[user["email"].lower()] == 1
    }


def transform(
    events: list[dict[str, Any]],
    team_id: str,
    user_ids_by_email: dict[str, str],
) -> list[dict[str, Any]]:
    result = []
    for event in events:
        details = event.get("event_data") or {}
        # `service_account` also reports spend limit changes, which grant no access.
        if details.get("action") == "set_spend_limit":
            continue
        actor = event.get("user_email")
        # Older events name their actor only by email.
        user_node_id = (
            f"{team_id}/{event['user_id']}"
            if event.get("user_id")
            else user_ids_by_email.get((actor or "").lower())
        )
        # Cursor sends these fields for personal and team keys but doesn't document
        # them. Events from before about November 2026 don't have them.
        expires_at = (details.get("lifecycle") or {}).get("expires_at")
        result.append(
            {
                "id": f"{team_id}/{event['event_id']}",
                "event_id": event["event_id"],
                "event_type": event["event_type"],
                "action": details.get("action"),
                "timestamp": datetime.fromisoformat(event["timestamp"]),
                "actor": actor,
                "ip_address": event.get("ip_address"),
                "application_type": event.get("application_type") or None,
                "api_key_id": details.get("api_key_id") or None,
                "api_key_name": details.get("api_key_name") or None,
                "api_key_expires_at": (
                    datetime.fromisoformat(expires_at) if expires_at else None
                ),
                "service_account_id": details.get("service_account_id") or None,
                "service_account_name": details.get("service_account_name") or None,
                "user_node_id": user_node_id,
            }
        )
    return result


@timeit
def load_events(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    team_id: str,
    update_tag: int,
) -> None:
    logger.info("Loading Cursor API key events for team %s", team_id)
    load(
        neo4j_session,
        CursorAPIKeyEventSchema(),
        data,
        lastupdated=update_tag,
        TEAM_ID=team_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(CursorAPIKeyEventSchema(), common_job_parameters).run(
        neo4j_session,
    )
