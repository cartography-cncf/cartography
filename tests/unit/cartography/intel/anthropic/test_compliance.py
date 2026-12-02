import json
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.anthropic.compliance
from cartography.intel.anthropic.compliance import get_organizations
from cartography.intel.anthropic.compliance import get_settings
from cartography.intel.anthropic.compliance import transform

BASE_URL = "https://api.anthropic.com/v1"


def _response(status_code: int, body: object) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(body).encode()
    return response


def test_get_organizations_follows_next_page():
    # Arrange
    session = MagicMock()
    session.get.side_effect = [
        _response(200, {"data": [{"uuid": "a"}], "has_more": True, "next_page": "p2"}),
        _response(200, {"data": [{"uuid": "b"}], "has_more": False, "next_page": None}),
    ]

    # Act
    organizations = get_organizations(session, BASE_URL)

    # Assert
    assert [org["uuid"] for org in organizations] == ["a", "b"]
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
        ([_page("a", "p2"), _page("b", "p2")], "repeated a page cursor"),
        (
            [_response(200, {"data": [], "has_more": True, "next_page": None})],
            "no cursor",
        ),
        ([_response(200, {"has_more": False})], "no data array"),
        ([_response(200, [])], "no data array"),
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
    session.get.side_effect = [_page("a", "p2"), _page("b", "p3"), _page("c", "p4")]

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
    settings = get_settings(session, BASE_URL, "a")

    # Assert
    assert settings is None


@pytest.mark.parametrize(
    "body",
    [
        {"organization_id": "a"},
        {"organization_id": "a", "settings": None},
        {"organization_id": "a", "settings": {"name": "sso_enabled"}},
        {"organization_id": "a", "settings": ["sso_enabled"]},
        {"organization_id": "b", "settings": []},
        [],
    ],
)
def test_get_settings_skips_an_incomplete_or_mismatched_response(body):
    # Arrange
    session = MagicMock()
    session.get.return_value = _response(200, body)

    # Act
    settings = get_settings(session, BASE_URL, "a")

    # Assert
    assert settings is None


@pytest.mark.parametrize("status_code", [401, 403, 500])
def test_get_settings_raises_on_other_errors(status_code):
    # Arrange
    session = MagicMock()
    session.get.return_value = _response(status_code, {})

    # Act / Assert
    with pytest.raises(requests.HTTPError):
        get_settings(session, BASE_URL, "a")


def test_transform_maps_known_settings_and_leaves_unreported_ones_null():
    # Act
    organization = transform(
        "a",
        [
            {"name": "api_zero_data_retention_enabled", "value": False},
            {"name": "chat_enabled", "value": True},
        ],
    )

    # Assert
    assert organization["api_zero_data_retention_enabled"] is False
    assert organization["claude_code_zero_data_retention_enabled"] is None
    assert organization["hipaa_compliance_enabled"] is None
    assert organization["verified_domains"] is None
    assert "chat_enabled" not in organization


def test_transform_flattens_structured_settings():
    # Act
    organization = transform(
        "a",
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
