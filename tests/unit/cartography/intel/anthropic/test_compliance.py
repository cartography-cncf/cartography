import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.anthropic
import cartography.intel.anthropic.compliance
from cartography.intel.anthropic.compliance import get_organizations
from cartography.intel.anthropic.compliance import get_settings
from cartography.intel.anthropic.compliance import transform

BASE_URL = "https://api.anthropic.com/v1"
ORG_A = "8834c225-ea27-405a-aea9-5ed5f07f4858"
ORG_B = "1f0e2d3c-4b5a-4968-8776-5a4b3c2d1e0f"


def _response(status_code: int, body: object) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(body).encode()
    return response


def test_get_organizations_follows_next_page():
    # Arrange
    session = MagicMock()
    session.get.side_effect = [
        _response(
            200, {"data": [{"uuid": ORG_A}], "has_more": True, "next_page": "p2"}
        ),
        _response(
            200, {"data": [{"uuid": ORG_B}], "has_more": False, "next_page": None}
        ),
    ]

    # Act
    organizations = get_organizations(session, BASE_URL)

    # Assert
    assert [org["uuid"] for org in organizations] == [ORG_A, ORG_B]
    assert session.get.call_args_list[0].kwargs["params"] == {"limit": 1000}
    assert session.get.call_args_list[1].kwargs["params"] == {
        "limit": 1000,
        "page": "p2",
    }


def _page(uuid: str, next_page: str | None) -> requests.Response:
    return _response(
        200,
        {
            "data": [{"uuid": uuid}],
            "has_more": next_page is not None,
            "next_page": next_page,
        },
    )


@pytest.mark.parametrize(
    ("pages", "message"),
    [
        ([_page(ORG_A, "p2"), _page(ORG_B, "p2")], "repeated a page cursor"),
        (
            [_response(200, {"data": [], "has_more": True, "next_page": None})],
            "no cursor",
        ),
        ([_response(200, {"has_more": False})], "no data array"),
        ([_response(200, [])], "no data array"),
        ([_response(200, {"data": []})], "no boolean has_more"),
        ([_response(200, {"data": [], "has_more": "false"})], "no boolean has_more"),
        ([_page(ORG_A, "p2"), _page("bad-id", None)], "invalid UUID"),
        ([_page(ORG_A, "p2"), _page(ORG_A, None)], "repeated a UUID"),
    ],
)
def test_get_organizations_rejects_a_list_that_does_not_end_cleanly(pages, message):
    # Arrange
    session = MagicMock()
    session.get.side_effect = pages

    # Act / Assert
    with pytest.raises(ValueError, match=message):
        get_organizations(session, BASE_URL)


def test_get_organizations_stops_after_the_page_limit():
    # Arrange
    session = MagicMock()
    session.get.side_effect = [
        _page(ORG_A, "p2"),
        _page(ORG_B, "p3"),
        _page(ORG_A, "p4"),
    ]

    # Act / Assert
    with patch.object(cartography.intel.anthropic.compliance, "MAX_PAGES", 2):
        with pytest.raises(ValueError, match="exceeded 2 pages"):
            get_organizations(session, BASE_URL)
    assert session.get.call_count == 2


def test_get_settings_skips_an_organization_without_the_endpoint():
    # Arrange
    session = MagicMock()
    session.get.return_value = _response(404, {})

    # Act
    settings = get_settings(session, BASE_URL, ORG_A)

    # Assert
    assert settings is None


@pytest.mark.parametrize(
    "body",
    [
        {"organization_id": ORG_A},
        {"organization_id": ORG_A, "settings": []},
        {"settings": [{"name": "sso_enabled", "value": True}]},
        {"organization_id": ORG_A, "settings": None},
        {"organization_id": ORG_A, "settings": {"name": "sso_enabled"}},
        {"organization_id": ORG_A, "settings": ["sso_enabled"]},
        {"organization_id": ORG_B, "settings": []},
        [],
    ],
)
def test_get_settings_skips_an_incomplete_or_mismatched_response(body):
    # Arrange
    session = MagicMock()
    session.get.return_value = _response(200, body)

    # Act
    settings = get_settings(session, BASE_URL, ORG_A)

    # Assert
    assert settings is None


@pytest.fixture  # type: ignore[misc]
def redirecting_api() -> Iterator[tuple[str, list[str]]]:
    """Serve a redirect for every API path, and a valid body at its target."""
    received: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            received.append(self.path)
            if self.path.startswith("/v1/"):
                self.send_response(302)
                self.send_header(
                    "Location", f"http://127.0.0.1:{server.server_port}/elsewhere"
                )
                body = b""
            else:
                self.send_response(200)
                body = json.dumps(
                    {
                        "data": [],
                        "has_more": False,
                        "organization_id": ORG_A,
                        "settings": [{"name": "sso_enabled", "value": True}],
                    }
                ).encode()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", received
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize(
    ("read", "path"),
    [
        (lambda session, url: get_organizations(session, url), "/v1/compliance"),
        (
            lambda session, url: get_settings(session, url, ORG_A),
            f"/v1/compliance/organizations/{ORG_A}/settings",
        ),
    ],
    ids=["organizations", "settings"],
)
def test_a_redirect_raises_without_sending_the_key_to_its_target(
    redirecting_api, read, path
):
    # Arrange
    base_url, received = redirecting_api
    session = cartography.intel.anthropic._api_session()
    session.headers["X-Api-Key"] = "sk-ant-api01-test"

    # Act / Assert
    with pytest.raises(requests.HTTPError, match="unexpectedly redirected"):
        read(session, base_url)
    assert len(received) == 1
    assert received[0].startswith(path)


@pytest.mark.parametrize("status_code", [401, 403, 500])
def test_get_settings_raises_on_other_errors(status_code):
    # Arrange
    session = MagicMock()
    session.get.return_value = _response(status_code, {})

    # Act / Assert
    with pytest.raises(requests.HTTPError):
        get_settings(session, BASE_URL, ORG_A)


def test_transform_maps_known_settings_and_ignores_unknown_ones():
    # Act
    organization = transform(
        [
            {"name": "api_zero_data_retention_enabled", "value": False},
            {"name": "chat_enabled", "value": True},
        ],
    )

    # Assert
    assert organization == {"api_zero_data_retention_enabled": False}


def test_transform_flattens_structured_settings():
    # Act
    organization = transform(
        [
            {
                "name": "data_retention_periods",
                "value": {
                    "chats": {"type": "fixed", "duration": 6, "timescale": "month"},
                    "files": {"type": "indefinite"},
                },
            },
            {
                "name": "verified_domains",
                "value": [
                    {
                        "domain": "a.example",
                        "sso_claude_ai_enforced": True,
                        "sso_console_enforced": True,
                    },
                    {
                        "domain": "b.example",
                        "sso_claude_ai_enforced": False,
                        "sso_console_enforced": True,
                    },
                ],
            },
            {
                "name": "identity_providers",
                "value": [
                    {
                        "id": "idp_1",
                        "sso_enabled": True,
                        "directory_sync_enabled": True,
                    },
                    {
                        "id": "idp_2",
                        "sso_enabled": False,
                        "directory_sync_enabled": False,
                    },
                ],
            },
        ],
    )

    # Assert
    assert organization["data_retention_periods"] == [
        "chats:6 month",
        "files:indefinite",
    ]
    assert organization["verified_domains"] == ["a.example", "b.example"]
    assert organization["sso_claude_ai_enforced_domains"] == ["a.example"]
    assert organization["sso_console_enforced_domains"] == ["a.example", "b.example"]
    assert organization["identity_provider_ids"] == ["idp_1", "idp_2"]
    assert organization["sso_identity_provider_ids"] == ["idp_1"]
    assert organization["directory_sync_identity_provider_ids"] == ["idp_1"]


@pytest.mark.parametrize(
    "setting",
    [
        {"name": []},
        {"name": "sso_enabled"},
        {"name": "sso_enabled", "value": "false"},
        {"name": "account_session_duration_seconds", "value": True},
        {"name": "sso_provisioning_mode", "value": ["login_only"]},
        {"name": "ip_allowlist_ip_ranges", "value": ["203.0.113.0/24", 1]},
        {"name": "data_retention_periods", "value": []},
        {"name": "data_retention_periods", "value": {"all": {"duration": 30}}},
        {"name": "verified_domains", "value": {"domain": "a.example"}},
        {"name": "identity_providers", "value": [{"id": "idp_1", "sso_enabled": True}]},
    ],
)
def test_transform_rejects_malformed_settings(setting):
    # Act and assert
    with pytest.raises(ValueError):
        transform([setting])
