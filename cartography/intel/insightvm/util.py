import logging
from collections.abc import Iterator
from urllib.parse import urlsplit

import requests

logger = logging.getLogger(__name__)

PAGE_SIZE = 100
REQUEST_TIMEOUT = 60.0


def console_id(base_url: str, configured_id: str | None) -> str:
    """
    Return the graph id for one InsightVM console.

    Asset and vulnerability ids are only unique inside a single console, so two
    consoles in one graph need distinct tenant ids.
    """
    if configured_id:
        return configured_id
    netloc = urlsplit(base_url).netloc
    if not netloc:
        raise ValueError(
            f"InsightVM URL '{base_url}' has no host. Include the scheme, "
            "for example https://insightvm.example.com:3780."
        )
    return netloc


def insightvm_session(username: str, password: str) -> requests.Session:
    session = requests.Session()
    session.auth = (username, password)
    session.headers["Accept"] = "application/json"
    return session


def iter_resources(
    session: requests.Session,
    base_url: str,
    path: str,
    *,
    verify: bool,
) -> Iterator[list[dict]]:
    """
    Yield each page of an InsightVM API v3 collection.

    The console returns ``resources`` plus a ``page`` object. A page is not
    retained after it is yielded.
    """
    page = 0
    while True:
        response = session.get(
            f"{base_url.rstrip('/')}{path}",
            params={"page": page, "size": PAGE_SIZE},
            timeout=REQUEST_TIMEOUT,
            verify=verify,
        )
        response.raise_for_status()
        body = response.json()
        resources = body["resources"]
        page_info = body["page"]
        if not resources:
            return
        yield resources
        if page_info["number"] + 1 >= page_info["totalPages"]:
            return
        page = page_info["number"] + 1
