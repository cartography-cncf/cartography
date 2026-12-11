import logging
from collections.abc import Callable
from typing import Any
from typing import TypeVar

import requests
from requests.adapters import HTTPAdapter
from urllib3 import Retry

logger = logging.getLogger(__name__)

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
TIMEOUT = (60, 60)

DEFAULT_SITE = "datadoghq.com"
PAGE_SIZE = 100
MAX_PAGES = 10_000
LIST_ATTEMPTS = 3

T = TypeVar("T")


class DatadogIncompleteListError(Exception):
    """A Datadog listing can't be proven complete, so it must not drive cleanup."""


class ReadOnlySession(requests.Session):
    """A `requests.Session` that allows only `GET` and rejects redirects."""

    def request(
        self,
        method: str | bytes,
        url: str | bytes,
        *args: Any,
        **kwargs: Any,
    ) -> requests.Response:
        normalized = method.decode() if isinstance(method, bytes) else method
        if normalized.upper() != "GET":
            raise PermissionError(
                f"The Datadog module is read-only and refused a {normalized} request.",
            )
        # Requests can forward Datadog's custom credential headers on redirects.
        kwargs["allow_redirects"] = False
        response = super().request(method, url, *args, **kwargs)
        if 300 <= response.status_code < 400:
            raise requests.HTTPError(
                f"Datadog API returned an unexpected redirect (HTTP {response.status_code}).",
                response=response,
            )
        return response


def build_base_url(site: str | None) -> str:
    """Return the Datadog API base URL for a site such as `datadoghq.eu`.

    A value that starts with `https://` is used as the base URL as is.
    """
    value = (site or DEFAULT_SITE).strip().rstrip("/")
    if value.startswith("https://"):
        return value
    if "://" in value:
        raise ValueError(f"Datadog site must use HTTPS: {value}")
    return f"https://api.{value}"


def build_session(api_key: str | None, app_key: str) -> ReadOnlySession:
    session = ReadOnlySession()
    # Datadog answers 429 when a rate limit is hit. Retry with backoff on
    # throttling and transient server errors, for GET requests only.
    retry_policy = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry_policy))
    headers = {
        "Accept": "application/json",
        "DD-APPLICATION-KEY": app_key,
    }
    # Service access tokens authenticate on their own; application keys also
    # need an API key.
    if api_key:
        headers["DD-API-KEY"] = api_key
    session.headers.update(headers)
    return session


def get_object(
    api_session: requests.Session,
    base_url: str,
    path: str,
) -> Any:
    response = api_session.get(f"{base_url}{path}", timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def _total_count(body: dict[str, Any]) -> int | None:
    """Return the reported total from `meta.page`, or `meta.pagination` for teams."""
    meta = body.get("meta") or {}
    page = meta.get("page") or {}
    total = page.get("total_filtered_count")
    if total is None:
        total = page.get("total_count")
    if total is None:
        total = (meta.get("pagination") or {}).get("total")
    return total


def _list_once(
    api_session: requests.Session,
    url: str,
    params: dict[str, Any],
    require_page_total: bool,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    expected_total: int | None = None
    for page_number in range(MAX_PAGES):
        page_params = {
            **params,
            "page[size]": PAGE_SIZE,
            "page[number]": page_number,
        }
        response = api_session.get(url, params=page_params, timeout=TIMEOUT)
        response.raise_for_status()
        body = response.json()
        items = body.get("data") if isinstance(body, dict) else None
        if not isinstance(items, list):
            raise DatadogIncompleteListError(
                f"Datadog returned a page without a data list for {url}."
            )
        if require_page_total:
            page = (body.get("meta") or {}).get("page") or {}
            total = page.get("total")
            if type(total) is not int or total < 0:
                raise DatadogIncompleteListError(
                    f"Invalid or missing Datadog page total for {url}."
                )
            following = page_number + 1 if len(results) + len(items) < total else None
            links = body.get("links") or {}
            if ("next_number" in page and page["next_number"] != following) or (
                "next" in links and bool(links["next"]) != (following is not None)
            ):
                raise DatadogIncompleteListError(
                    f"Conflicting Datadog pagination for {url}."
                )
        else:
            total = _total_count(body)
        if page_number == 0:
            expected_total = total
        elif total != expected_total:
            raise DatadogIncompleteListError(
                f"Datadog changed the total for {url} from {expected_total} to "
                f"{total} while Cartography was paging through it.",
            )
        for item in items:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("id"), str)
                or not item["id"]
            ):
                raise DatadogIncompleteListError(
                    f"Invalid Datadog list item for {url}."
                )
            if item["id"] in seen_ids:
                raise DatadogIncompleteListError(
                    f"Datadog returned {url} item {item['id']} on more than one page.",
                )
            seen_ids.add(item["id"])
            results.append(item)

        if expected_total is None:
            if len(items) < PAGE_SIZE:
                return results
            continue
        if len(results) == expected_total:
            return results
        if len(results) > expected_total or not items:
            raise DatadogIncompleteListError(
                f"Datadog returned {len(results)} items for {url}, but reported "
                f"a total of {expected_total}.",
            )
    raise DatadogIncompleteListError(
        f"Datadog returned more than {MAX_PAGES} pages for {url}.",
    )


def paginated_get(
    api_session: requests.Session,
    base_url: str,
    path: str,
    params: dict[str, Any] | None = None,
    *,
    require_page_total: bool = False,
) -> list[dict[str, Any]]:
    """Fetch every page of a Datadog v2 list endpoint.

    Datadog pages with `page[size]` and `page[number]` and reports the total in
    `meta.page`. Cartography only returns a listing that it can prove complete:
    every page must carry a `data` list, and any reported total must be
    consistent and match the number of unique items.
    Without a total, a short page ends the listing unless `require_page_total`
    requires the endpoint-specific `meta.page.total`. Inconsistent listings are
    retried and then raise `DatadogIncompleteListError`. HTTP errors propagate
    unchanged.
    """
    url = f"{base_url}{path}"
    for attempt in range(1, LIST_ATTEMPTS + 1):
        try:
            return _list_once(api_session, url, dict(params or {}), require_page_total)
        except DatadogIncompleteListError:
            if attempt == LIST_ATTEMPTS:
                raise
            logger.warning(
                "Datadog listing %s changed during pagination; retrying (%d/%d).",
                url,
                attempt,
                LIST_ATTEMPTS,
            )
    raise AssertionError("unreachable")


def optional_read(
    source: str,
    permission: str,
    read: Callable[[], T],
) -> T | None:
    """Run an optional read, returning `None` when the credential can't use it.

    A `403` means the credential lacks the permission or scope, and a `404`
    means the feature isn't available to the organization. Either one skips
    that source: the caller then neither writes nor cleans up its nodes, so the
    graph keeps whatever an earlier sync stored. Every other failure
    propagates and stops the organization's sync before any write.
    """
    try:
        return read()
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        if status not in (403, 404):
            raise
        guidance = (
            f"Grant `{permission}` to the credential to sync it."
            if status == 403
            else "This feature is unavailable to this organization."
        )
        logger.warning(
            "Skipping Datadog %s: the API returned HTTP %s. %s "
            "Existing %s data in the graph is unchanged.",
            source,
            status,
            guidance,
            source,
        )
        return None


def scoped_id(org_id: str, provider_id: str) -> str:
    return f"{org_id}/{provider_id}"


def scoped_ids(org_id: str, provider_ids: list[str]) -> list[str]:
    return [scoped_id(org_id, provider_id) for provider_id in provider_ids]


def relationship_id(item: dict[str, Any], name: str) -> str | None:
    data = ((item.get("relationships") or {}).get(name) or {}).get("data")
    if not data:
        return None
    return data["id"]


def relationship_ids(item: dict[str, Any], name: str) -> list[str]:
    data = ((item.get("relationships") or {}).get(name) or {}).get("data") or []
    return sorted({entry["id"] for entry in data})
