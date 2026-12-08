import json
from typing import Any
from urllib.parse import parse_qs
from urllib.parse import urlparse

import pytest
import requests
from requests.adapters import HTTPAdapter

from cartography.intel.anthropic.util import paginated_get
from cartography.intel.anthropic.util import TIMEOUT

URL = "https://api.anthropic.com/v1/organizations/workspaces"


class _StubPaginatedApi(HTTPAdapter):
    def __init__(self, payloads: list[Any]) -> None:
        super().__init__()
        self._payloads = iter(payloads)
        self.requests: list[requests.PreparedRequest] = []

    def send(self, request, **kwargs):
        self.requests.append(request)
        payload = next(self._payloads)
        response = requests.Response()
        response.status_code = 200
        response.url = request.url
        response.headers["anthropic-organization-id"] = f"org_{len(self.requests)}"
        response._content = json.dumps(payload).encode()
        response.request = request
        return response


def _session(
    payloads: list[Any],
) -> tuple[requests.Session, _StubPaginatedApi]:
    api = _StubPaginatedApi(payloads)
    session = requests.Session()
    session.mount("https://", api)
    return session, api


def test_paginated_get_succeeds_at_exact_max_pages_boundary():
    session, api = _session(
        [
            {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"},
            {"data": [{"id": "w2"}], "has_more": False, "last_id": "w2"},
        ]
    )

    org_id, items = paginated_get(
        session,
        URL,
        timeout=TIMEOUT,
        headers={"anthropic-beta": "efs-2026-10-01"},
        max_pages=2,
    )

    assert org_id == "org_1"
    assert [item["id"] for item in items] == ["w1", "w2"]
    assert len(api.requests) == 2
    assert [r.headers.get("anthropic-beta") for r in api.requests] == [
        "efs-2026-10-01",
        "efs-2026-10-01",
    ]
    assert [parse_qs(urlparse(r.url).query) for r in api.requests] == [
        {"limit": ["100"]},
        {"limit": ["100"], "after_id": ["w1"]},
    ]


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"has_more": False},
        {"data": []},
        {"data": None, "has_more": False},
        {"data": [], "has_more": "false"},
    ],
)
def test_paginated_get_validates_every_page(payload):
    # Arrange
    session, _ = _session(
        [{"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"}, payload]
    )

    # Act and assert
    with pytest.raises(ValueError, match="invalid page 2"):
        paginated_get(session, URL, timeout=TIMEOUT)


def test_paginated_get_raises_when_exceeding_max_pages():
    session, api = _session(
        [
            {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"},
            {"data": [{"id": "w2"}], "has_more": True, "last_id": "w2"},
            {"data": [{"id": "w3"}], "has_more": False, "last_id": "w3"},
        ]
    )

    with pytest.raises(RuntimeError, match="exceeded max_pages=2"):
        paginated_get(session, URL, timeout=TIMEOUT, max_pages=2)

    assert len(api.requests) == 2


def test_paginated_get_rejects_non_positive_max_pages():
    session, api = _session([])

    with pytest.raises(ValueError, match="max_pages must be >= 1"):
        paginated_get(session, URL, timeout=TIMEOUT, max_pages=0)

    assert api.requests == []


@pytest.mark.parametrize("bad_cursor", [None, "", 123])
def test_paginated_get_rejects_missing_or_invalid_cursor(bad_cursor):
    session, api = _session(
        [
            {"data": [{"id": "w1"}], "has_more": True, "last_id": bad_cursor},
        ]
    )

    with pytest.raises(ValueError, match="without a valid last_id cursor"):
        paginated_get(session, URL, timeout=TIMEOUT)

    assert len(api.requests) == 1


def test_paginated_get_rejects_repeated_cursor_across_pages():
    session, api = _session(
        [
            {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"},
            {"data": [{"id": "w2"}], "has_more": True, "last_id": "w2"},
            {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"},
        ]
    )

    with pytest.raises(ValueError, match="repeated cursor 'w1'"):
        paginated_get(session, URL, timeout=TIMEOUT)

    assert len(api.requests) == 3


def test_paginated_get_rejects_cursor_matching_initial_after():
    session, api = _session(
        [
            {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"},
        ]
    )

    with pytest.raises(ValueError, match="repeated cursor 'w1'"):
        paginated_get(session, URL, timeout=TIMEOUT, after="w1")

    assert len(api.requests) == 1
