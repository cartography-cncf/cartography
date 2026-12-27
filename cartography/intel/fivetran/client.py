import re
import time
from collections.abc import Iterator
from datetime import timezone
from email.utils import parsedate_to_datetime
from types import TracebackType
from typing import Any
from typing import Self

import requests

_API_URL = "https://api.fivetran.com/v1"
_API_PATH = re.compile(r"(?:/[A-Za-z0-9._~-]+)+")
_CURSOR = re.compile(r"[\x21-\x7e]{1,4096}")
_TIMEOUT = (10, 60)
_MAX_ATTEMPTS = 4
_MAX_RETRY_DELAY = 30
MAX_PAGES = 10_000


class FivetranError(RuntimeError):
    """A Fivetran request failed or returned invalid data."""


def _api_url(path: str) -> str:
    if not _API_PATH.fullmatch(path) or {".", ".."}.intersection(path.split("/")):
        raise FivetranError("Invalid Fivetran API path")
    return f"{_API_URL}{path}"


def _is_destination(path: str) -> bool:
    return path == "/destinations" or path.startswith("/destinations/")


def _retry_delay(retry_after: str, attempt: int) -> float:
    retry_after = retry_after.strip()
    if re.fullmatch(r"[0-9]+", retry_after):
        return float(retry_after)
    if retry_after:
        try:
            date = parsedate_to_datetime(retry_after)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(0.0, date.timestamp() - time.time())
        except (ValueError, OverflowError):
            pass
    return float(2**attempt)


class FivetranClient:
    """Fetch data only from Fivetran's fixed HTTPS API origin."""

    def __init__(self, api_key: str, api_secret: str) -> None:
        self._session = requests.Session()
        self._session.auth = (api_key, api_secret)
        self._session.headers["Accept"] = "application/json"

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._session.close()

    def get(self, path: str) -> dict[str, Any]:
        """Return the data object for a detail endpoint."""
        return self._get_data(_api_url(path), destination=_is_destination(path))

    def list(self, path: str) -> Iterator[dict[str, Any]]:
        """Yield rows one page at a time; exhaust before using an entire collection."""
        url = _api_url(path)
        destination = _is_destination(path)
        seen_cursors: set[str] = set()
        cursor: str | None = None
        for page in range(1, MAX_PAGES + 1):
            data = self._get_data(
                url,
                params={"cursor": cursor} if cursor else None,
                destination=destination,
            )
            items = data.get("items")
            if not isinstance(items, list) or not all(
                isinstance(row, dict) for row in items
            ):
                raise FivetranError("Invalid Fivetran items array")
            cursor = data.get("next_cursor")
            if cursor is None:
                yield from items
                return
            if not isinstance(cursor, str) or not _CURSOR.fullmatch(cursor):
                raise FivetranError("Invalid Fivetran pagination cursor")
            if cursor in seen_cursors:
                raise FivetranError("Fivetran returned a repeated pagination cursor")
            if page == MAX_PAGES:
                break
            seen_cursors.add(cursor)
            yield from items
        raise FivetranError("Fivetran pagination exceeded the page limit")

    def _get_data(
        self,
        url: str,
        params: dict[str, str] | None = None,
        *,
        destination: bool = False,
    ) -> dict[str, Any]:
        try:
            for attempt in range(_MAX_ATTEMPTS):
                with self._session.get(
                    url,
                    params=params,
                    timeout=_TIMEOUT,
                    allow_redirects=False,
                    headers=(
                        {"Accept": "application/json;version=2"}
                        if destination
                        else None
                    ),
                ) as response:
                    status = response.status_code
                    if status == 200:
                        return _decode_data(response)
                    retryable = status == 429 or 500 <= status <= 599
                    if not retryable or attempt == _MAX_ATTEMPTS - 1:
                        raise FivetranError(f"Fivetran GET failed (HTTP {status})")
                    delay = _retry_delay(
                        response.headers.get("Retry-After", ""), attempt
                    )
                    if delay > _MAX_RETRY_DELAY:
                        raise FivetranError(
                            f"Fivetran GET failed (HTTP {status}): Retry-After exceeds wait limit"
                        )
                time.sleep(delay)
        except (requests.RequestException, ValueError):
            raise FivetranError("Fivetran GET failed at the transport layer") from None
        raise FivetranError("Fivetran GET exhausted its attempts")


def _decode_data(response: requests.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise FivetranError("Fivetran returned invalid JSON") from None
    if (
        not isinstance(payload, dict)
        or payload.get("code") != "Success"
        or not isinstance(payload.get("data"), dict)
        or not isinstance(payload.get("message", ""), str)
        or "next_cursor" in payload
    ):
        raise FivetranError("Invalid Fivetran success envelope")
    return payload["data"]
