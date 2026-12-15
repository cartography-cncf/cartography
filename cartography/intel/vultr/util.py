import logging
from collections.abc import Iterator
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

VULTR_API_BASE_URL = "https://api.vultr.com/v2"
_TIMEOUT = (60, 60)
# The Vultr API caps `per_page` at 500.
_PER_PAGE = 500


def build_session(api_key: str) -> requests.Session:
    """
    Return a requests session that authenticates to the Vultr API.

    Vultr rate-limits API keys and answers 429 when a key exceeds the limit, so
    idempotent GETs are retried with backoff.
    """
    session = requests.Session()
    retry_policy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry_policy))
    session.headers.update({"Authorization": f"Bearer {api_key}"})
    return session


def raise_for_status(response: requests.Response) -> None:
    """
    Raise for an error status, keeping Vultr's error text in the message.

    Vultr explains refusals in the body, for example `Unauthorized IP address:
    203.0.113.7` when the key's API access control does not list the caller.
    `raise_for_status()` alone reports only `401 Client Error: Unauthorized`.
    """
    try:
        response.raise_for_status()
    except requests.HTTPError as error:
        try:
            detail = response.json().get("error")
        except ValueError:
            detail = None
        if not detail:
            raise
        raise requests.HTTPError(f"{error} ({detail})", response=response) from error


def get_object(
    session: requests.Session,
    path: str,
    result_key: str,
    base_url: str = VULTR_API_BASE_URL,
) -> dict[str, Any]:
    """Fetch a single, unpaginated object such as `GET /account`."""
    response = session.get(f"{base_url}{path}", timeout=_TIMEOUT)
    raise_for_status(response)
    return response.json()[result_key]


def get_paginated(
    session: requests.Session,
    path: str,
    result_key: str,
    base_url: str = VULTR_API_BASE_URL,
) -> Iterator[list[dict[str, Any]]]:
    """
    Yield each page of a cursor-paginated Vultr list endpoint.

    Every Vultr list response carries `meta.links.next`, an opaque cursor that is
    empty on the last page. See https://www.vultr.com/api/#section/Introduction/Meta-and-Pagination.
    """
    params: dict[str, Any] = {"per_page": _PER_PAGE}
    seen_cursors: set[str] = set()
    while True:
        response = session.get(
            f"{base_url}{path}",
            params=params,
            timeout=_TIMEOUT,
        )
        raise_for_status(response)
        body = response.json()
        yield body[result_key]
        next_cursor = (body.get("meta") or {}).get("links", {}).get("next")
        if not next_cursor:
            return
        if next_cursor in seen_cursors:
            raise RuntimeError(
                f"Vultr returned the cursor of an earlier page again for {path}; "
                "stopping instead of looping.",
            )
        seen_cursors.add(next_cursor)
        params["cursor"] = next_cursor


def is_permission_error(error: requests.HTTPError) -> bool:
    """
    Return True when Vultr refused one resource type for lack of permission.

    A Vultr sub-user's API key carries only the permissions granted to that
    user, so a read-only key can get `403` for one resource type and `200` for
    the others. A `401` is not a permission error: it means the key is invalid
    or the caller's IP is not in the key's API access control, which fails
    every request, so the sync must fail rather than keep stale data.
    """
    return error.response is not None and error.response.status_code == 403


def empty_to_none(value: Any) -> Any:
    """Vultr returns empty strings for unset string fields; store those as null."""
    if value == "":
        return None
    return value
