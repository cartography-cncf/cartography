"""
A fake Cursor Admin API.

The response shapes were recorded from the live API on 2026-12-31. Every name,
email, ID, and IP address is made up.
"""

import json
from datetime import datetime
from typing import Any
from urllib.parse import parse_qs
from urllib.parse import urlsplit

import requests
from requests.auth import _basic_auth_str

API_KEY = "grok_test"
MAX_RANGE_MS = 30 * 24 * 60 * 60 * 1000
MAX_PAGE_SIZE = 500

# `event_data` for a key that Cursor created when a member set up a personal
# machine. Personal and team key events from before November 2026 hold only `action`.
PERSONAL_KEY_CREATED = {
    "action": "create",
    "api_key_id": "10000001",
    "api_key_name": "cursor-agent-worker-homers-laptop",
    "key_id": "",
    "key_type": "",
    "lifecycle": {
        "actor_type": "user",
        "created_at": "2026-12-09T03:56:49.889Z",
        "key_type": "personal",
        "masked_key_suffix": "0001",
        "name": "cursor-agent-worker-homers-laptop",
        "owner_id": "200000001",
        "owner_type": "user",
        "reason": "",
        "scopes": [],
    },
    "user_email": "homer@example.com",
    "user_id": "",
}
TEAM_KEY_CREATED = {
    "action": "create",
    "api_key_id": "0123456789abcdef0123456789abcdef",
    "api_key_name": "reporting",
    "lifecycle": {
        "actor_type": "user",
        "created_at": "2026-12-31T09:02:43.664Z",
        "expires_at": "2027-01-30T09:02:43.008Z",
        "key_type": "team",
        "masked_key_suffix": "0002",
        "name": "reporting",
        "owner_id": "1000001",
        "owner_type": "team",
        "reason": "",
        "scopes": ["team.members.read", "team.audit_logs.read"],
    },
    "service_account_id": "",
}


class FakeCursorAPI:
    def __init__(
        self,
        team_id: int,
        members: list[dict[str, Any]],
        events: list[dict[str, Any]],
        page_size: int = MAX_PAGE_SIZE,
        audit_logs_allowed: bool = True,
    ) -> None:
        self.team_id = team_id
        self.members = members
        self.events = events
        self.page_size = page_size
        self.audit_logs_allowed = audit_logs_allowed

    def handle(
        self, request: requests.PreparedRequest
    ) -> tuple[int, dict[str, str], str]:
        """Answer a request the way `responses.add_callback` expects."""
        url = urlsplit(str(request.url))
        params = {name: values[0] for name, values in parse_qs(url.query).items()}
        if request.headers.get("Authorization") != _basic_auth_str(API_KEY, ""):
            status, body = _error(401, "Not authenticated")
        elif url.path == "/teams/members":
            status, body = 200, {"teamMembers": self.members}
        elif not self.audit_logs_allowed:
            status, body = _error(403, "Not allowed")
        else:
            status, body = self._audit_logs(params)
        return status, {"Content-Type": "application/json"}, json.dumps(body)

    def _audit_logs(self, params: dict[str, str]) -> tuple[int, dict[str, Any]]:
        if int(params["pageSize"]) > MAX_PAGE_SIZE:
            return _error(400, "Too big: expected number to be <=500")
        events = self.events
        start, end = int(params.get("startTime", 0)), int(params.get("endTime", 0))
        if end:
            if end - start > MAX_RANGE_MS:
                return _error(400, "Date range cannot exceed 30 days")
            events = [
                event
                for event in events
                if start
                <= datetime.fromisoformat(event["timestamp"]).timestamp() * 1000
                < end
                and event["event_type"] in params["eventTypes"].split(",")
            ]
        page = int(params.get("page", 1))
        size = min(self.page_size, int(params["pageSize"]))
        return 200, {
            "events": events[(page - 1) * size : page * size],
            "pagination": {
                "page": page,
                "pageSize": size,
                "totalCount": len(events),
                "totalPages": -(-len(events) // size),
                "hasNextPage": page * size < len(events),
                "hasPreviousPage": page > 1,
            },
            "params": {"teamId": self.team_id, "startDate": start, "endDate": end},
        }


def _error(status: int, message: str) -> tuple[int, dict[str, Any]]:
    return status, {"code": "error", "message": message}


def member(
    user_id: str, email: str, role: str = "member", removed: bool = False
) -> dict[str, Any]:
    return {
        "name": email.split("@")[0],
        "email": email,
        "id": user_id,
        "role": role,
        "isRemoved": removed,
    }


def event(
    event_id: str,
    event_type: str,
    timestamp: datetime,
    actor: str,
    actor_user_id: str = "",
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
        "actor_api_key_kind": "",
        "actor_api_key_id": "",
        "actor_api_key_name": "",
        "actor_delegated_user_email": "",
        "user_id": actor_user_id,
        "client_type": "",
        "client_version": "",
        "client_os": "",
        "client_os_version": "",
        "client_device_type": "",
        "client_user_agent": "",
        "cloud_agent_run_id": "",
        "agent_session": False,
        "via_actor_kind": "",
        "via_actor_id": "",
        "via_actor_display": "",
        "event_data": event_data,
    }
