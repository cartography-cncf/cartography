from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

from cartography.intel.langsmith.util import LangSmithClient
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.util import without_credentials


def _client() -> LangSmithClient:
    return LangSmithClient(
        "lsv2_pt_fake", "https://api.example", "https://host.example"
    )


def _response(status_code: int, body=None) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = body
    return response


@pytest.mark.parametrize(
    "outcome, expected_not_found",
    [
        (_response(404), True),
        (_response(403), False),
        (_response(401), False),
        (requests.ReadTimeout("read timed out"), False),
        (requests.ConnectionError("connection refused"), False),
        # What requests raises once 429/5xx retries are exhausted.
        (requests.exceptions.RetryError("too many 503 error responses"), False),
    ],
)
def test_unreadable_listing_reports_whether_it_is_empty(outcome, expected_not_found):
    # Arrange
    client = _client()

    # Act
    with patch.object(requests.Session, "get", side_effect=[outcome]):
        with pytest.raises(LangSmithFetchError) as raised:
            client.get("/api/v1/orgs/current/roles")

    # Assert
    assert raised.value.not_found is expected_not_found


def test_envelope_without_its_rows_fails_rather_than_reading_empty():
    # Arrange
    client = _client()
    malformed = _response(200, {"offset": 0})

    # Act and assert
    with patch.object(requests.Session, "get", return_value=malformed):
        with pytest.raises(KeyError):
            client.get_paginated_envelope("/v2/deployments", key="resources")


def test_cursor_listing_follows_next_cursor_until_it_is_null():
    # Arrange
    client = _client()
    pages = [
        _response(200, {"repos": [{"id": "a"}], "next_cursor": "c1"}),
        _response(200, {"repos": [{"id": "b"}], "next_cursor": None}),
    ]

    # Act
    with patch.object(requests.Session, "get", side_effect=pages) as get:
        rows = client.get_cursor_paginated(
            "/repos", key="repos", params={"is_public": "true"}, org_id="org-1"
        )

    # Assert
    assert rows == [{"id": "a"}, {"id": "b"}]
    assert [call.kwargs["params"] for call in get.call_args_list] == [
        {"is_public": "true", "page_size": 100},
        {"is_public": "true", "page_size": 100, "cursor": "c1"},
    ]


def test_cursor_listing_fails_on_a_repeated_cursor():
    # Arrange
    client = _client()
    pages = [
        _response(200, {"items": [{"id": "a"}], "next_cursor": "c1"}),
        _response(200, {"items": [{"id": "a"}], "next_cursor": "c1"}),
    ]

    # Act and assert
    with patch.object(requests.Session, "get", side_effect=pages):
        with pytest.raises(LangSmithFetchError) as raised:
            client.get_cursor_paginated("/user-groups")
    assert raised.value.not_found is False


class _RedirectOnce(requests.adapters.BaseAdapter):
    """Answers the first request with a redirect and records every request."""

    def __init__(self, location: str) -> None:
        super().__init__()
        self.location = location
        self.sent: list[requests.PreparedRequest] = []

    def send(self, request, **kwargs):
        response = requests.Response()
        response.status_code = 200 if self.sent else 302
        response.headers["Location"] = self.location
        response.request = request
        response.url = request.url
        response._content = b"[]"
        self.sent.append(request)
        return response

    def close(self) -> None:
        pass


def test_a_redirect_is_followed_on_the_same_host_only():
    # Arrange
    same_host, other_host = _client(), _client()
    followed = _RedirectOnce("https://api.example/api/v1/agents/")
    refused = _RedirectOnce("https://elsewhere.example/")
    same_host._session.mount("https://", followed)
    other_host._session.mount("https://", refused)

    # Act
    same_host.get("/api/v1/agents")
    with pytest.raises(LangSmithFetchError) as raised:
        other_host.get("/api/v1/agents")

    # Assert
    assert len(followed.sent) == 2
    assert len(refused.sent) == 1
    # Unread rather than empty, so cleanup keeps the existing nodes.
    assert raised.value.not_found is False


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://github.com/acme/bot", "https://github.com/acme/bot"),
        ("https://x:tok@github.com/acme/bot?t=tok#tok", "https://github.com/acme/bot"),
        ("https://minio.example:9000/traces", "https://minio.example:9000/traces"),
        ("git@github.com:acme/bot.git", "github.com:acme/bot.git"),
        ("https://tok@[broken/bot", None),
        (None, None),
    ],
)
def test_without_credentials_keeps_only_the_location(url, expected):
    # Act and assert
    assert without_credentials(url) == expected
