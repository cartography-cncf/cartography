import logging
from typing import Any
from typing import Generator

import requests

logger = logging.getLogger(__name__)

# Connect and read timeouts, in seconds.
REQUEST_TIMEOUT = (60, 60)


def org_scoped_user_id(org_id: str, user_id: str) -> str:
    # OpenAI user IDs are global, but a user's role and join time belong to one organization,
    # so each organization holds its own OpenAIUser node for the user.
    return f"{org_id}/{user_id}"


def paginated_get(
    api_session: requests.Session,
    url: str,
    timeout: tuple[int, int],
    after: str | None = None,
) -> Generator[dict[str, Any], None, None]:
    """Helper function to get paginated data from the OpenAI API.

    This function handles the pagination of the API requests and returns
    the results as a generator. It will continue to make requests until
    all pages of data have been retrieved. The results are returned as a
    list of dictionaries, where each dictionary represents a single
    entity.

    Args:
        api_session (requests.Session): The requests session to use for making API calls.
        url (str): The URL to make the API call to.
        timeout (tuple[int, int]): The timeout for the API call.
        after (str | None): The ID of the last item retrieved in the previous request.
            If None, the first page of results will be retrieved.
    Returns:
        Generator[dict[str, Any], None, None]: A generator yielding dictionaries representing the results.
    """
    params = {"after": after} if after else {}
    req = api_session.get(
        url,
        params=params,
        timeout=timeout,
    )
    req.raise_for_status()
    result = req.json()
    yield from result.get("data", [])
    if result.get("has_more"):
        yield from paginated_get(
            api_session,
            url,
            timeout=timeout,
            after=result.get("last_id"),
        )


def get_data_retention(
    api_session: requests.Session,
    url: str,
    timeout: tuple[int, int],
) -> dict[str, Any]:
    """Return the data retention settings, or an empty dict on HTTP 403 or 404."""
    req = api_session.get(url, timeout=timeout)
    if req.status_code in (403, 404):
        logger.warning(
            "Cannot read OpenAI data retention from %s (HTTP %d).",
            url,
            req.status_code,
        )
        return {}
    req.raise_for_status()
    return req.json()
