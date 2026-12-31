from collections.abc import Generator
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

from cartography.util import DEFAULT_HTTP_TIMEOUT

BASE_URL = "https://api.cursor.com"
AUDIT_LOG_PAGE_SIZE = 500


def build_session(api_key: str) -> requests.Session:
    session = requests.Session()
    # Cursor allows 20 requests per minute on each endpoint and answers 429 with
    # a Retry-After header, which urllib3 honors.
    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry_policy))
    session.auth = (api_key, "")
    return session


def get_json(
    api_session: requests.Session,
    path: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    response = api_session.get(
        f"{BASE_URL}{path}",
        params=params,
        timeout=DEFAULT_HTTP_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def get_audit_log_pages(
    api_session: requests.Session,
    event_types: list[str],
    start_ms: int,
    end_ms: int,
) -> Generator[list[dict[str, Any]], None, None]:
    """Yield each page of audit log events between two Unix times in milliseconds."""
    page = 1
    while True:
        body = get_json(
            api_session,
            "/teams/audit-logs",
            {
                "eventTypes": ",".join(event_types),
                "startTime": start_ms,
                "endTime": end_ms,
                "page": page,
                "pageSize": AUDIT_LOG_PAGE_SIZE,
            },
        )
        yield body["events"]
        if not body["pagination"]["hasNextPage"]:
            return
        page += 1
