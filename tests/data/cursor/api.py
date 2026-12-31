"""An in-memory Cursor Admin API, shaped like the documented responses."""

from datetime import datetime
from typing import Any
from unittest.mock import MagicMock

MAX_RANGE_MS = 30 * 24 * 60 * 60 * 1000


class FakeCursorAPI:
    def __init__(
        self,
        team_id: int,
        members: list[dict[str, Any]],
        events: list[dict[str, Any]],
        page_size: int = 500,
    ) -> None:
        self.team_id = team_id
        self.members = members
        self.events = events
        self.page_size = page_size

    def get(
        self, url: str, params: dict[str, Any] | None = None, **_: Any
    ) -> MagicMock:
        responses = {
            "https://api.cursor.com/teams/members": lambda: {
                "teamMembers": self.members
            },
            "https://api.cursor.com/teams/audit-logs": lambda: self._audit_logs(
                params or {}
            ),
        }
        body = responses[url]()
        return MagicMock(json=MagicMock(return_value=body))

    def _audit_logs(self, params: dict[str, Any]) -> dict[str, Any]:
        events = self.events
        if "startTime" in params:
            assert params["endTime"] - params["startTime"] <= MAX_RANGE_MS
            events = [
                event
                for event in events
                if params["startTime"]
                <= datetime.fromisoformat(event["timestamp"]).timestamp() * 1000
                < params["endTime"]
                and event["event_type"] in params["eventTypes"].split(",")
            ]
        page = params.get("page", 1)
        size = min(self.page_size, params["pageSize"])
        return {
            "events": events[(page - 1) * size : page * size],
            "pagination": {"page": page, "hasNextPage": page * size < len(events)},
            "params": {"teamId": self.team_id},
        }


def member(
    user_id: str, email: str, role: str = "member", removed: bool = False
) -> dict[str, Any]:
    return {
        "id": user_id,
        "name": email.split("@")[0],
        "email": email,
        "role": role,
        "isRemoved": removed,
    }


def event(
    event_id: str,
    event_type: str,
    timestamp: datetime,
    actor: str,
    **event_data: Any,
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "timestamp": timestamp.isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "ip_address": "203.0.113.42",
        "user_email": actor,
        "event_type": event_type,
        "application_type": "cursor",
        "event_data": event_data,
    }
