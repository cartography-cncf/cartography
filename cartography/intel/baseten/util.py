from typing import Any

import requests

BASE_URL = "https://api.baseten.co"

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
TIMEOUT = (60, 60)


def get_json(
    api_session: requests.Session,
    url: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send a GET request to the Baseten Management API and return the JSON body."""
    response = api_session.get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def paginated_get(
    api_session: requests.Session,
    url: str,
) -> list[dict[str, Any]]:
    """Read every page of a cursor-paginated Baseten Management API list.

    Paginated endpoints return `items` and a `pagination` object whose `cursor` is
    passed back to fetch the next page while `has_more` is true.
    """
    results: list[dict[str, Any]] = []
    params: dict[str, Any] = {}
    seen_cursors: set[str] = set()
    while True:
        body = get_json(api_session, url, params=params)
        items = body.get("items")
        pagination = body.get("pagination")
        if (
            not isinstance(items, list)
            or not isinstance(pagination, dict)
            or not isinstance(pagination.get("has_more"), bool)
        ):
            raise ValueError("Baseten returned an invalid paginated response")
        results.extend(items)
        if not pagination["has_more"]:
            return results
        cursor = pagination.get("cursor")
        if not isinstance(cursor, str) or not cursor.strip():
            raise ValueError(
                "Baseten pagination reported more results without a valid cursor"
            )
        if cursor in seen_cursors:
            raise ValueError("Baseten pagination returned a repeated cursor")
        seen_cursors.add(cursor)
        params = {"cursor": cursor}


def team_id_for_name(
    team_ids_by_name: dict[str, str],
    team_name: str | None,
) -> str | None:
    """Resolve a team name, which is unique in an organization, to the team's ID."""
    if not team_name:
        return None
    return team_ids_by_name.get(team_name)
