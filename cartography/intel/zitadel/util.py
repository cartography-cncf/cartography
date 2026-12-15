from collections.abc import Iterator
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

from cartography.util import DEFAULT_HTTP_TIMEOUT

_PAGE_SIZE = 100


def build_session(token: str) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            # Required by the Connect protocol paths of the v2 services.
            "Connect-Protocol-Version": "1",
        }
    )
    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        # Every call is a read-only list or get sent as POST, so a retry is safe.
        allowed_methods=["POST"],
        # Let raise_for_status() report the last response.
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_policy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def post(
    api_session: requests.Session,
    base_url: str,
    path: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    response = api_session.post(
        f"{base_url}{path}", json=body, timeout=DEFAULT_HTTP_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def search(
    api_session: requests.Session,
    base_url: str,
    path: str,
    list_field: str,
    body: dict[str, Any] | None = None,
    pagination_field: str = "pagination",
) -> Iterator[list[dict[str, Any]]]:
    """Yield the pages of a ZITADEL v2 list call.

    Most v2 list calls page with a `pagination` object. The user and
    organization searches still use a `query` object with the same `offset`,
    `limit`, and `asc` fields, so the caller names the field.
    """
    offset = 0
    while True:
        payload = dict(body or {})
        payload[pagination_field] = {
            "offset": str(offset),
            "limit": _PAGE_SIZE,
            "asc": True,
        }
        page = post(api_session, base_url, path, payload).get(list_field, [])
        yield page
        if len(page) < _PAGE_SIZE:
            return
        offset += len(page)


def scoped_id(instance_id: str, *parts: str) -> str:
    """Build a node ID that stays unique across ZITADEL instances.

    ZITADEL resource IDs are unique within one installation only, and a graph
    can hold several self-hosted installations.
    """
    return "/".join((instance_id, *parts))
