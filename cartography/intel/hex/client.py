import re
import time
from collections.abc import Iterator
from typing import Any

import requests
from urllib3.exceptions import InvalidHeader
from urllib3.util import Retry

DEFAULT_API_URL = "https://app.hex.tech"
TIMEOUT = (5, 30)
PAGE_SIZE = 100
MAX_PAGES = 200
MAX_GROUPS = 500
MAX_ATTEMPTS = 3
MAX_RETRY_DELAY = 120
_HEX_HOST = re.compile(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.hex\.tech/?")
_RETRY_AFTER = Retry()


class HexAPIError(ValueError):
    """A Hex response did not yield a complete, valid snapshot."""


def object_value(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise HexAPIError(f"Hex returned an invalid {field} object")
    return value


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise HexAPIError("Hex workspace or resource ID is invalid")
    return value


def build_session(api_token: str) -> requests.Session:
    if not re.fullmatch(r"hxtw_[A-Za-z0-9_-]+", api_token):
        raise HexAPIError("Hex requires an hxtw_ workspace token")
    session = requests.Session()
    session.trust_env = False
    session.headers.update(
        {"Authorization": f"Bearer {api_token}", "Accept": "application/json"},
    )
    return session


def api_url(url: str | None) -> str:
    origin = DEFAULT_API_URL if url is None else url
    if not _HEX_HOST.fullmatch(origin):
        raise HexAPIError("Hex API URL must be an HTTPS origin under hex.tech")
    return f"{origin.rstrip('/')}/api/v1"


def get_object(
    session: requests.Session,
    url: str,
    resource: str,
    params: dict[str, str | int] | None = None,
) -> dict[str, Any]:
    for attempt in range(MAX_ATTEMPTS):
        try:
            response = session.get(
                f"{url}/{resource}",
                params=params,
                timeout=TIMEOUT,
                allow_redirects=False,
            )
        except requests.RequestException:
            if attempt + 1 == MAX_ATTEMPTS:
                raise HexAPIError(
                    "Hex GET failed before a complete response was received"
                ) from None
            time.sleep(2**attempt)
            continue
        if response.status_code == 200:
            try:
                return object_value(response.json(), "response")
            except ValueError:
                raise HexAPIError(
                    "Hex GET returned invalid JSON or a non-object response"
                ) from None
        status = response.status_code
        if attempt + 1 == MAX_ATTEMPTS or not (status == 429 or 500 <= status <= 599):
            raise HexAPIError(f"Hex GET returned HTTP {status}")
        retry_after = response.headers.get("Retry-After")
        try:
            delay = (
                _RETRY_AFTER.parse_retry_after(retry_after)
                if retry_after
                else 2**attempt
            )
        except (InvalidHeader, OverflowError, ValueError):
            raise HexAPIError("Hex returned an invalid Retry-After header") from None
        if delay > MAX_RETRY_DELAY:
            raise HexAPIError("Hex Retry-After exceeds the retry budget")
        time.sleep(delay)
    raise AssertionError("Unreachable retry state")


def _validate_cursor(value: Any) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or not 0 < len(value) <= 4096
        or not value.isascii()
        or not value.isprintable()
        or any(char.isspace() for char in value)
    ):
        raise HexAPIError("Hex returned an invalid pagination cursor")
    return value


def list_records(
    session: requests.Session,
    url: str,
    resource: str,
    *,
    group_id: str | None = None,
    max_records: int = MAX_PAGES * PAGE_SIZE,
) -> Iterator[dict[str, Any]]:
    params: dict[str, str | int] = {"limit": PAGE_SIZE}
    if group_id is not None:
        params["groupId"] = group_id
    cursors: set[str] = set()
    ids: set[str] = set()
    for _ in range(MAX_PAGES):
        payload = get_object(session, url, resource, params.copy())
        records = payload.get("values")
        if not isinstance(records, list) or len(records) > PAGE_SIZE:
            raise HexAPIError("Hex returned an invalid listing")
        pagination = object_value(payload.get("pagination"), "pagination")
        if not {"before", "after"} <= pagination.keys():
            raise HexAPIError("Hex listing is missing pagination cursors")
        _validate_cursor(pagination["before"])
        cursor = _validate_cursor(pagination["after"])
        if cursor is not None and (cursor in cursors or not records):
            raise HexAPIError("Hex pagination did not advance")
        for value in records:
            record = object_value(value, "listing record")
            record_id = identifier(record.get("id"))
            if record_id in ids:
                raise HexAPIError("Hex listing returned a duplicate resource ID")
            ids.add(record_id)
            if len(ids) > max_records:
                raise HexAPIError("Hex listing exceeded the resource limit")
            yield record
        if cursor is None:
            return
        if len(ids) >= max_records:
            raise HexAPIError("Hex listing exceeded the resource limit")
        cursors.add(cursor)
        params["after"] = cursor
    raise HexAPIError("Hex listing exceeded the page limit")
