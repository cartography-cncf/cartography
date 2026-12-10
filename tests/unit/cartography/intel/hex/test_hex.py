from unittest.mock import call
from unittest.mock import Mock

import pytest
import requests

from cartography.intel import hex as hex_intel
from cartography.intel.hex import client
from cartography.intel.hex.resources import transform_connection

TOKEN = "hxtw_fixture"
BASE = "https://app.hex.tech/api/v1"
STATUS_ERROR = "Hex GET returned HTTP"


def _response(body=None, status=200, retry_after=None):
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.json.return_value = body
    response.headers = {} if retry_after is None else {"Retry-After": retry_after}
    return response


def _page(*rows, after=None):
    return _response(
        {"values": list(rows), "pagination": {"before": None, "after": after}}
    )


def _get(resource, params=None):
    return call(
        f"{BASE}/{resource}", params=params, timeout=(5, 30), allow_redirects=False
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://app.hex.tech",
        "https://hex.tech",
        "https://app.hex.tech.evil.test",
        "https://app.hex.tech@evil.test",
        "https://evil.test@app.hex.tech",
        "https://app.hex.tech:443",
        "https://app.hex.tech/api/v1",
        "https://app.hex.tech?target=evil.test",
        "https://app.hex.tech#fragment",
        "https://app.hex.tech\n",
        "https://127.0.0.1",
    ],
)
def test_unsafe_origin_is_rejected_before_session_creation(mocker, url):
    # Arrange
    create_session = mocker.patch("requests.Session")

    # Act and assert
    with pytest.raises(client.HexAPIError, match="HTTPS origin"):
        hex_intel.sync(Mock(), TOKEN, "workspace", 1, url)
    create_session.assert_not_called()


@pytest.mark.parametrize("host", ["app", "eu", "tenant-1"])
def test_hex_origin_and_session(host):
    # Arrange
    origin = f"https://{host}.hex.tech"

    # Act
    with client.build_session(TOKEN) as session:
        base = client.api_url(f"{origin}/")

    # Assert
    assert base == f"{origin}/api/v1"
    assert session.headers["Authorization"] == f"Bearer {TOKEN}"


def test_session_honors_environment_proxy_and_ca_bundle(monkeypatch):
    # Arrange
    proxy = "http://proxy.internal:3128"
    ca_bundle = "/etc/ssl/custom-ca.pem"
    monkeypatch.setenv("HTTPS_PROXY", proxy)
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", ca_bundle)
    monkeypatch.delenv("https_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)

    # Act
    with client.build_session(TOKEN) as session:
        settings = session.merge_environment_settings(
            f"{client.DEFAULT_API_URL}/api/v1/users", {}, None, None, None
        )

    # Assert
    assert settings["proxies"]["https"] == proxy
    assert settings["verify"] == ca_bundle


@pytest.mark.parametrize("failure", [_response(status=503), requests.Timeout()])
def test_retry_statuses_and_delay(mocker, failure):
    # Arrange
    get = mocker.patch(
        "requests.Session.get",
        side_effect=[
            _response(status=429, retry_after="7"),
            failure,
            _page(),
        ],
    )
    sleep = mocker.patch.object(client.time, "sleep")

    # Act
    with client.build_session(TOKEN) as session:
        records = list(client.list_records(session, BASE, "users"))

    # Assert
    assert records == []
    assert get.call_args_list == [_get("users", {"limit": 100})] * 3
    assert sleep.call_args_list == [call(7), call(2)]


@pytest.mark.parametrize(
    "status,calls", [(302, 1), (401, 1), (403, 1), (404, 1), (429, 3), (502, 3)]
)
def test_http_failures_are_not_empty_lists(mocker, status, calls):
    # Arrange
    get = mocker.patch("requests.Session.get", return_value=_response(status=status))
    mocker.patch.object(client.time, "sleep")

    # Act and assert
    with (
        client.build_session(TOKEN) as session,
        pytest.raises(
            client.HexAPIError,
            match=f"{STATUS_ERROR} {status}",
        ),
    ):
        list(client.list_records(session, BASE, "data-connections"))
    assert get.call_args_list == [_get("data-connections", {"limit": 100})] * calls


def test_excessive_retry_after_aborts_without_retrying_early(mocker):
    # Arrange
    get = mocker.patch(
        "requests.Session.get", return_value=_response(status=429, retry_after="300")
    )
    sleep = mocker.patch.object(client.time, "sleep")

    # Act and assert
    with (
        client.build_session(TOKEN) as session,
        pytest.raises(client.HexAPIError, match="retry budget"),
    ):
        client.get_object(session, BASE, "users/me")
    get.assert_called_once()
    sleep.assert_not_called()


@pytest.mark.parametrize(
    "pages,max_pages,match,cursors",
    [
        (
            [_page({"id": "u1"}, after="a"), _page({"id": "u2"}, after="a")],
            3,
            "did not advance",
            [None, "a"],
        ),
        (
            [
                _page({"id": "u1"}, after="a"),
                _page({"id": "u2"}, after="b"),
                _page({"id": "u3"}, after="a"),
            ],
            4,
            "did not advance",
            [None, "a", "b"],
        ),
        ([_page({"id": "u1"}, after="a")], 1, "page limit", [None]),
        ([_page({"id": "u1"}, after=22)], 3, "invalid pagination cursor", [None]),
        ([_page(after="a")], 3, "did not advance", [None]),
        (
            [_page({"id": "u1"}, after="a"), _page({"id": "u1"})],
            3,
            "duplicate resource ID",
            [None, "a"],
        ),
        (
            [_response({"values": [], "pagination": {"before": None}})],
            3,
            "missing pagination cursors",
            [None],
        ),
    ],
)
def test_pagination_rejects_incomplete_or_repeated_pages(
    mocker, monkeypatch, pages, max_pages, match, cursors
):
    # Arrange
    monkeypatch.setattr(client, "MAX_PAGES", max_pages)
    get = mocker.patch("requests.Session.get", side_effect=pages)

    # Act and assert
    with (
        client.build_session(TOKEN) as session,
        pytest.raises(client.HexAPIError, match=match),
    ):
        list(client.list_records(session, BASE, "users", group_id="group1"))
    assert get.call_args_list == [
        _get(
            "users",
            {"limit": 100, "groupId": "group1"} | ({"after": cursor} if cursor else {}),
        )
        for cursor in cursors
    ]


def test_groups_share_the_listing_limit_of_other_resources(mocker):
    # Arrange
    groups = [
        {"id": f"g{i}", "name": f"Group {i}", "createdAt": "2026-01-01"}
        for i in range(501)
    ]
    pages = [groups[i : i + 100] for i in range(0, len(groups), 100)]
    mocker.patch(
        "requests.Session.get",
        side_effect=[
            _response({"org": {"id": "workspace"}}),
            _page(),
            *(
                _page(*page, after=f"page-{n + 1}" if n + 1 < len(pages) else None)
                for n, page in enumerate(pages)
            ),
            *(response for group in groups for response in (_response(group), _page())),
            _page(),
        ],
    )
    persist = mocker.patch.object(hex_intel, "persist_snapshot")

    # Act
    hex_intel.sync(Mock(), TOKEN, "workspace", 1)

    # Assert
    assert [group["provider_id"] for group in persist.call_args.args[4]] == [
        group["id"] for group in groups
    ]


def test_group_details_and_member_pages_are_fetched_exactly_once(mocker):
    # Arrange
    users = [
        {"id": f"u{i}", "name": None, "email": f"u{i}@example.test", "role": "MEMBER"}
        for i in range(2)
    ]
    group = {"id": "g1", "name": "Team", "createdAt": "2026-01-01"}
    get = mocker.patch(
        "requests.Session.get",
        side_effect=[
            _response({"org": {"id": "workspace"}}),
            _page(*users),
            _page(group),
            _response(group),
            _page(users[0], after="member-page-2"),
            _page(users[1]),
            _page(),
        ],
    )
    persist = mocker.patch.object(hex_intel, "persist_snapshot")

    # Act
    hex_intel.sync(Mock(), TOKEN, None, 1)

    # Assert
    assert get.call_args_list == [
        _get("users/me"),
        _get("users", {"limit": 100}),
        _get("groups", {"limit": 100}),
        _get("groups/g1"),
        _get("users", {"limit": 100, "groupId": "g1"}),
        _get("users", {"limit": 100, "groupId": "g1", "after": "member-page-2"}),
        _get("data-connections", {"limit": 100}),
    ]
    assert persist.call_count == 1
    assert persist.call_args.args[1] == "workspace"
    assert persist.call_args.args[4][0]["member_user_ids"] == [
        "workspace/u0",
        "workspace/u1",
    ]


def test_workspace_mismatch_keeps_graph_untouched(mocker):
    # Arrange
    get = mocker.patch(
        "requests.Session.get", return_value=_response({"org": {"id": "other"}})
    )
    persist = mocker.patch.object(hex_intel, "persist_snapshot")

    # Act and assert
    with pytest.raises(client.HexAPIError, match="does not match"):
        hex_intel.sync(Mock(), TOKEN, "workspace", 1)
    assert get.call_args_list == [_get("users/me")]
    persist.assert_not_called()


def test_data_connection_transform_only_emits_allowlisted_metadata():
    # Arrange
    secrets = {
        key: "secret-sentinel"
        for key in (
            "password",
            "privateKey",
            "private_key",
            "credentials",
            "secret",
            "token",
            "sshPrivateKey",
            "connectionString",
            "oauthToken",
        )
    }
    payload = {
        "id": "connection",
        "name": "Warehouse",
        "type": "postgres",
        "description": "Read replica",
        "connectViaSsh": True,
        "includeMagic": False,
        "allowWritebackCells": True,
        "connectionDetails": {"postgres": secrets},
        "sensitivity": {
            "configured": False,
            "effective": True,
            "overrideReason": "USER_SCOPED_OAUTH_RESULTS",
            **secrets,
        },
        "schemaRefreshAccess": "ADMINS",
        "sharing": {
            "workspace": {"members": "QUERY", "public": "NONE", **secrets},
            "groups": [
                {
                    "group": {"id": "group", **secrets},
                    "access": "VIEW_RESULTS",
                    **secrets,
                }
            ],
            **secrets,
        },
        **secrets,
    }

    # Act
    transformed = transform_connection(payload, "workspace", {"group"})

    # Assert
    assert transformed == {
        "id": "workspace/connection",
        "provider_id": "connection",
        "name": "Warehouse",
        "type": "postgres",
        "description": "Read replica",
        "connect_via_ssh": True,
        "include_magic": False,
        "allow_writeback_cells": True,
        "members_access": "QUERY",
        "public_access": "NONE",
        "guests_access": None,
        "group_access": ["group:VIEW_RESULTS"],
        "sensitivity_configured": False,
        "sensitivity_effective": True,
        "sensitivity_override_reason": "USER_SCOPED_OAUTH_RESULTS",
        "schema_refresh_access": "ADMINS",
    }


def test_missing_connection_governance_is_unknown():
    # Arrange
    record = {"id": "connection"}

    # Act
    result = transform_connection(record, "workspace", set())

    # Assert
    assert result["name"] is None
    assert result["type"] is None
    assert result["sensitivity_configured"] is None
    assert result["sensitivity_effective"] is None
    assert result["sensitivity_override_reason"] is None
    assert result["schema_refresh_access"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("sensitivity", {"configured": "false"}),
        ("sensitivity", {"overrideReason": "unrecognized"}),
        ("schemaRefreshAccess", "unrecognized"),
    ],
)
def test_invalid_connection_governance_is_rejected(field, value):
    # Arrange
    record = {"id": "connection", "name": "Warehouse", "type": "postgres", field: value}

    # Act and assert
    with pytest.raises(client.HexAPIError):
        transform_connection(record, "workspace", set())
