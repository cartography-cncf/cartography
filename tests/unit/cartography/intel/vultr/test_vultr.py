import json
from unittest.mock import MagicMock

import pytest
import requests

import tests.data.vultr.api as api
from cartography.intel.vultr.firewall import _parse_port_range
from cartography.intel.vultr.firewall import transform_firewall_rules
from cartography.intel.vultr.instances import transform_instances
from cartography.intel.vultr.reserved_ips import transform_reserved_ips
from cartography.intel.vultr.ssh_keys import _sha256_fingerprint
from cartography.intel.vultr.util import get_paginated
from cartography.intel.vultr.util import is_permission_error


@pytest.mark.parametrize(
    "protocol,port,expected",
    [
        ("tcp", "22", (22, 22)),
        ("udp", "8000:9000", (8000, 9000)),
        ("tcp", None, (None, None)),
        ("icmp", None, (None, None)),
        ("gre", "", (None, None)),
    ],
)
def test_parse_port_range(protocol, port, expected):
    assert _parse_port_range(protocol, port) == expected


def test_transform_firewall_rules_scopes_ip_ranges_to_account():
    rules, ip_ranges = transform_firewall_rules(
        "group-1",
        api.FIREWALL_RULES_RESPONSE["firewall_rules"],
        "owner@example.com",
    )
    assert {r["id"] for r in rules} == {f"group-1/{n}" for n in range(1, 5)}
    assert {r["id"]: r["range"] for r in ip_ranges} == {
        "owner@example.com/0.0.0.0/0": "0.0.0.0/0",
        "owner@example.com/198.51.100.7/32": "198.51.100.7/32",
        "owner@example.com/::/0": "::/0",
    }
    cloudflare_rule = next(r for r in rules if r["source"] == "cloudflare")
    assert cloudflare_rule["source_ip_range_id"] is None


def test_transform_instances_drops_credentials_and_placeholder_ips():
    instances = transform_instances(
        api.INSTANCES_PAGE_1["instances"] + api.INSTANCES_PAGE_2["instances"],
    )
    for instance in instances:
        assert "default_password" not in instance
        assert "kvm" not in instance
    pending = next(i for i in instances if i["id"] == api.INSTANCE_ID_2)
    assert pending["main_ip"] is None
    assert pending["gateway_v4"] is None
    assert pending["label"] is None
    assert pending["vpc_ids"] == []


def test_transform_reserved_ips_sets_address_only_for_single_addresses():
    rows = {
        r["id"]: r["ip_address"]
        for r in transform_reserved_ips(api.RESERVED_IPS_RESPONSE["reserved_ips"])
    }
    assert rows == {api.RESERVED_IP_ID: "203.0.113.25", api.RESERVED_IP_V6_ID: None}


def test_sha256_fingerprint_matches_ssh_keygen():
    assert _sha256_fingerprint(api.SSH_PUBLIC_KEY) == api.SSH_KEY_FINGERPRINT
    assert _sha256_fingerprint("not a key") is None
    assert _sha256_fingerprint(None) is None


def _response(status: int, body: dict) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(body).encode()
    return response


def test_get_paginated_follows_cursor():
    session = MagicMock()
    session.get.side_effect = [
        _response(200, api.INSTANCES_PAGE_1),
        _response(200, api.INSTANCES_PAGE_2),
    ]
    pages = list(get_paginated(session, "/instances", "instances"))
    assert [len(page) for page in pages] == [1, 1]
    second_call_params = session.get.call_args_list[1].kwargs["params"]
    assert second_call_params["cursor"] == "cursor-page-2"


def test_get_paginated_raises_http_errors():
    session = MagicMock()
    session.get.return_value = _response(403, {"error": "Unauthorized"})
    with pytest.raises(requests.HTTPError) as excinfo:
        list(get_paginated(session, "/users", "users"))
    assert is_permission_error(excinfo.value)


def test_is_permission_error_ignores_server_errors():
    error = requests.HTTPError(response=_response(500, {}))
    assert not is_permission_error(error)


def test_http_errors_carry_vultr_error_text():
    session = MagicMock()
    session.get.return_value = _response(
        401,
        {"error": "Unauthorized IP address: 203.0.113.7", "status": 401},
    )
    with pytest.raises(requests.HTTPError) as excinfo:
        list(get_paginated(session, "/instances", "instances"))
    assert "Unauthorized IP address: 203.0.113.7" in str(excinfo.value)
    # A 401 fails every request, so it is not a per-resource permission error.
    assert not is_permission_error(excinfo.value)


def test_get_paginated_stops_on_repeated_cursor():
    session = MagicMock()
    session.get.return_value = _response(
        200,
        {"instances": [], "meta": {"links": {"next": "same-cursor"}}},
    )
    with pytest.raises(RuntimeError, match="cursor"):
        list(get_paginated(session, "/instances", "instances"))
    assert session.get.call_count == 2
