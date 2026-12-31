from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import requests

PAGE_SIZE = 100
TIMEOUT = (10, 60)


def scoped_id(*parts: str) -> str:
    return "/".join(quote(part, safe="") for part in parts)


def scope_id(enterprise_id: str, org_id: str | None) -> str:
    if org_id is None:
        return scoped_id(enterprise_id, "enterprise")
    return scoped_id(enterprise_id, "org", org_id)


def role_id(enterprise_id: str, role: dict[str, Any]) -> str:
    return scoped_id(
        enterprise_id, identifier(role["role_type"]), identifier(role["role_id"])
    )


def identifier(value: Any) -> str:
    # IDs become URL path segments, so "." and ".." would walk the API path.
    if not isinstance(value, str) or not value.strip() or value in {".", ".."}:
        raise ValueError("Invalid Devin inventory identifier")
    return value


def get_pages(api: requests.Session, url: str) -> Iterator[list[dict[str, Any]]]:
    params: dict[str, int | str] = {"first": PAGE_SIZE}
    seen_cursors: set[str] = set()
    count = 0
    expected_total = None
    while True:
        response = api.get(url, params=params, timeout=TIMEOUT, allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Unexpected Devin response status {response.status_code}")
        page = response.json()
        if not isinstance(page, dict):
            raise ValueError("Invalid Devin collection response")
        items, has_next = page.get("items"), page.get("has_next_page")
        if (
            not isinstance(items, list)
            or any(not isinstance(item, dict) for item in items)
            or not isinstance(has_next, bool)
        ):
            raise ValueError("Invalid Devin collection items or pagination metadata")
        count += len(items)
        total = page.get("total")
        if total is not None:
            if (
                type(total) is not int
                or total < count
                or (expected_total is not None and total != expected_total)
            ):
                raise ValueError("Inconsistent Devin collection total")
            expected_total = total
        cursor = page.get("end_cursor")
        if has_next:
            if (
                not isinstance(cursor, str)
                or not cursor.strip()
                or cursor in seen_cursors
            ):
                raise ValueError("Missing or repeated Devin pagination cursor")
            seen_cursors.add(cursor)
            params = {"first": PAGE_SIZE, "after": cursor}
        elif expected_total is not None and count != expected_total:
            raise ValueError("Incomplete Devin collection")
        yield items
        if not has_next:
            return


def get_items(api: requests.Session, url: str) -> list[dict[str, Any]]:
    return [item for page in get_pages(api, url) for item in page]
