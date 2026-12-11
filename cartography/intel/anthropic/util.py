from typing import Any
from urllib.parse import parse_qs
from urllib.parse import urlparse

import requests

from cartography.util import DEFAULT_HTTP_TIMEOUT

TIMEOUT = DEFAULT_HTTP_TIMEOUT
MAX_PAGES = 1000


def org_scoped_user_id(org_id: str, user_id: str) -> str:
    # Anthropic user IDs are global, but a user's role and join time belong to one organization,
    # so each organization holds its own AnthropicUser node for the user.
    return f"{org_id}/{user_id}"


def paginated_get(
    api_session: requests.Session,
    url: str,
    timeout: tuple[int, int],
    after: str | None = None,
    headers: dict[str, str] | None = None,
    max_pages: int = MAX_PAGES,
) -> tuple[str, list[dict[str, Any]]]:
    """Fetch all pages from a cursor-paginated Anthropic API endpoint."""
    if max_pages < 1:
        raise ValueError(f"max_pages must be >= 1, got {max_pages}")

    results: list[dict[str, Any]] = []
    organization_id = ""
    cursor = after
    seen_cursors: set[str] = {cursor} if cursor else set()

    for page in range(1, max_pages + 1):
        params = {"limit": "100"}
        if cursor:
            params["after_id"] = cursor
        req = api_session.get(
            url,
            params=params,
            headers=headers,
            timeout=timeout,
        )
        req.raise_for_status()
        if page == 1:
            organization_id = req.headers.get("anthropic-organization-id", "")
        result = req.json()
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("data"), list)
            or not isinstance(result.get("has_more"), bool)
        ):
            raise ValueError(
                f"Anthropic pagination for {url} returned an invalid page {page}: "
                "expected an object with a data list and boolean has_more."
            )
        results.extend(result["data"])
        if not result["has_more"]:
            return organization_id, results

        next_cursor = result.get("last_id")
        if not isinstance(next_cursor, str) or not next_cursor.strip():
            raise ValueError(
                f"Anthropic pagination for {url} returned has_more=True without a valid last_id cursor."
            )
        if next_cursor in seen_cursors:
            raise ValueError(
                f"Anthropic pagination for {url} repeated cursor {next_cursor!r}."
            )
        if page >= max_pages:
            raise RuntimeError(
                f"Anthropic pagination for {url} exceeded max_pages={max_pages}."
            )
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    return organization_id, results


def is_continuation_page(url: str) -> bool:
    return "after_id" in parse_qs(urlparse(url).query, keep_blank_values=True)


def is_unavailable_to_organization(error: requests.HTTPError) -> bool:
    """Report whether an Admin API endpoint does not exist for this organization.

    Claude Enterprise organizations have no workspaces or API keys, and their
    scoped admin keys and federated tokens are refused on those endpoints. Only a
    refusal from an organizations endpoint counts: a failed token exchange during
    a refresh surfaces through the same request and must still fail the sync.
    """
    response = error.response
    return (
        response is not None
        and response.status_code in (403, 404)
        and urlparse(response.url).path.startswith("/v1/organizations/")
        and not is_continuation_page(response.url)
    )
