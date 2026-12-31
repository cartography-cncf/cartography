import json
from datetime import datetime
from datetime import timezone
from email.utils import format_datetime
from urllib.parse import parse_qs
from urllib.parse import urlsplit

import pytest
import requests
from requests.adapters import HTTPAdapter

from cartography.intel.fivetran import client as transport
from cartography.intel.fivetran.client import FivetranClient
from cartography.intel.fivetran.client import FivetranError


@pytest.fixture
def send(mocker):
    return mocker.patch.object(
        HTTPAdapter, "send", side_effect=AssertionError("Unexpected HTTP request")
    )


def _response(status, payload=None, *, body=None, headers=None):
    response = requests.Response()
    response.status_code = status
    response._content = body if body is not None else json.dumps(payload).encode()
    response._content_consumed = True
    response.url = "https://api.fivetran.com/v1/users"
    response.request = requests.Request("GET", response.url).prepare()
    response.headers.update(headers or {})
    return response


def _page(items, **data):
    return _response(200, {"code": "Success", "data": {"items": items, **data}})


def test_get_uses_basic_auth_and_fixed_https_origin(send, mocker):
    # Arrange
    close = mocker.spy(requests.Session, "close")
    send.side_effect = [_response(200, {"code": "Success", "data": {"id": "d_1"}})]

    # Act
    with FivetranClient("key", "secret") as client:
        result = client.get("/destinations/d_1")

    # Assert
    assert result == {"id": "d_1"}
    close.assert_called_once()
    request = send.call_args.args[0]
    assert request.url == "https://api.fivetran.com/v1/destinations/d_1"
    assert request.method == "GET"
    assert request.headers["Authorization"] == "Basic a2V5OnNlY3JldA=="
    assert request.headers["Accept"] == "application/json;version=2"
    assert send.call_args.kwargs["timeout"] == (10, 60)


def test_requests_use_proxy_and_ca_bundle_from_environment(send, monkeypatch):
    # Arrange
    for name in ("https_proxy", "no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "/etc/ssl/custom-ca.pem")
    send.side_effect = [_page([])]

    # Act
    with FivetranClient("key", "secret") as client:
        list(client.list("/users"))

    # Assert
    assert send.call_args.kwargs["proxies"]["https"] == "http://proxy.example:3128"
    assert send.call_args.kwargs["verify"] == "/etc/ssl/custom-ca.pem"


@pytest.mark.parametrize(
    "path",
    [
        "https://untrusted.invalid/users",
        "//untrusted.invalid/users",
        "/users?cursor=x",
        "/users#fragment",
        "/users/../roles",
        "/users/./roles",
        "/users/%2e%2e/roles",
        "/users%2Froles",
        "/users\\roles",
        "/users\n",
        "/users//roles",
        "users",
        "/",
    ],
)
@pytest.mark.parametrize("operation", ["list", "get"])
def test_unsafe_paths_are_rejected_without_request(send, path, operation):
    # Arrange
    with FivetranClient("key", "secret") as client:
        # Act and assert
        with pytest.raises(FivetranError, match="Invalid Fivetran API path"):
            if operation == "list":
                list(client.list(path))
            else:
                client.get(path)

    # Assert
    send.assert_not_called()


def test_pagination_reuses_path_and_encodes_opaque_cursor(send):
    # Arrange
    cursor = "next+/=&limit=1#x"
    send.side_effect = [
        _page([{"id": "u1"}], next_cursor=cursor),
        _page([{"id": "u2"}], next_cursor=None),
    ]

    # Act
    with FivetranClient("key", "secret") as client:
        result = list(client.list("/groups/group_1/users"))

    # Assert
    assert result == [{"id": "u1"}, {"id": "u2"}]
    first, second = (urlsplit(call.args[0].url) for call in send.call_args_list)
    assert first.path == second.path == "/v1/groups/group_1/users"
    assert first.query == ""
    assert parse_qs(second.query) == {"cursor": [cursor]}
    assert second.fragment == ""


@pytest.mark.parametrize("status", [204, 206, 301, 302, 307, 308, 400, 401, 403, 404])
def test_unexpected_status_never_follows_redirects_or_retries(send, status):
    # Arrange
    send.side_effect = [
        _response(
            status,
            {"code": "Success", "data": {}},
            headers={"Location": "https://untrusted.invalid/collector"},
        )
    ]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match=f"HTTP {status}"):
            client.get("/destinations/d_1")
    send.assert_called_once()


def test_retries_only_after_header_delay_or_backoff(send, mocker):
    # Arrange
    sleep = mocker.patch.object(transport.time, "sleep")
    mocker.patch.object(transport.time, "time", return_value=1_000)
    date = format_datetime(datetime.fromtimestamp(1005, timezone.utc), usegmt=True)
    send.side_effect = [
        _response(429, headers={"Retry-After": "7"}),
        _response(502, headers={"Retry-After": date}),
        _response(503, headers={"Retry-After": "invalid"}),
        _page([]),
    ]

    # Act
    with FivetranClient("key", "secret") as client:
        result = list(client.list("/users"))

    # Assert
    assert result == []
    assert send.call_count == 4
    assert [call.args[0] for call in sleep.call_args_list] == [7, 5, 4]


def test_retry_budget_is_finite_and_http_errors_do_not_leak_response(send, mocker):
    # Arrange
    sleep = mocker.patch.object(transport.time, "sleep")
    send.side_effect = [
        _response(500, {"message": "sensitive payload"}) for _ in range(4)
    ]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match=r"^Fivetran GET failed \(HTTP 500\)$"):
            list(client.list("/users"))
    assert send.call_count == 4
    assert sleep.call_count == 3


def test_retry_after_above_wait_limit_fails_without_retrying_early(send, mocker):
    # Arrange
    sleep = mocker.patch.object(transport.time, "sleep")
    send.side_effect = [_response(429, headers={"Retry-After": "3600"})]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match="Retry-After exceeds wait limit"):
            list(client.list("/users"))
    send.assert_called_once()
    sleep.assert_not_called()


def test_transport_error_is_redacted(send):
    # Arrange
    send.side_effect = requests.ConnectionError("sensitive request detail")

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(
            FivetranError, match="^Fivetran GET failed at the transport layer$"
        ) as caught:
            list(client.list("/users"))
    assert caught.value.__suppress_context__
    send.assert_called_once()


@pytest.mark.parametrize(
    "body",
    [
        b"invalid json",
        b'{"data": {}}',
        b'{"code":"Unauthorized","data":{}}',
        b'[{"code":"Success","data":{}}]',
        b'{"code":"Success","data":[]}',
        b'{"code":"Success","message":{},"data":{}}',
        b'{"code":"Success","data":{"items":[]},"next_cursor":"misplaced"}',
    ],
)
def test_rejects_invalid_response_envelope(send, body):
    # Arrange
    send.side_effect = [_response(200, body=body)]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match="invalid JSON|success envelope"):
            list(client.list("/users"))


@pytest.mark.parametrize("data", [{}, {"items": {}}, {"items": [{"id": "ok"}, None]}])
def test_rejects_invalid_items_before_yielding_any_rows_from_page(send, data):
    # Arrange
    send.side_effect = [_response(200, {"code": "Success", "data": data})]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match="Invalid Fivetran items array"):
            next(client.list("/users"))


@pytest.mark.parametrize(
    "cursor", [False, 1, {}, [], "", "foo\n", " a", "é", "x" * 4097]
)
def test_rejects_invalid_present_cursor_before_yielding_page(send, cursor):
    # Arrange
    send.side_effect = [_page([{"id": "u1"}], next_cursor=cursor)]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match="Invalid Fivetran pagination cursor"):
            next(client.list("/users"))
    send.assert_called_once()


def test_detects_non_adjacent_cursor_cycle(send):
    # Arrange
    send.side_effect = [_page([], next_cursor=cursor) for cursor in ("a", "b", "a")]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        with pytest.raises(FivetranError, match="repeated pagination cursor"):
            list(client.list("/users"))
    assert send.call_count == 3


@pytest.mark.parametrize("continues", [False, True])
def test_page_limit_allows_exact_limit_only_if_terminal(send, monkeypatch, continues):
    # Arrange
    monkeypatch.setattr(transport, "MAX_PAGES", 2)
    final_cursor = {"next_cursor": "b"} if continues else {}
    send.side_effect = [_page([], next_cursor="a"), _page([], **final_cursor)]

    # Act and assert
    with FivetranClient("key", "secret") as client:
        if continues:
            with pytest.raises(FivetranError, match="exceeded the page limit"):
                list(client.list("/users"))
        else:
            assert list(client.list("/users")) == []
    assert send.call_count == 2
