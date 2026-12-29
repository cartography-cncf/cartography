from unittest.mock import MagicMock

import pytest
import requests

from cartography.config import Config
from cartography.intel.insightvm import start_insightvm_ingestion
from cartography.intel.insightvm.assets import transform_assets
from cartography.intel.insightvm.util import console_id
from cartography.intel.insightvm.util import iter_resources


def test_console_id_uses_the_host_when_no_tenant_is_configured():
    assert console_id("https://insightvm.example.com:3780", None) == (
        "insightvm.example.com:3780"
    )
    assert console_id("https://insightvm.example.com:3780", "console-a") == "console-a"


def test_console_id_rejects_a_url_without_a_host():
    with pytest.raises(ValueError):
        console_id("insightvm.example.com", None)


def test_transform_assets_scopes_the_node_id_to_the_console():
    transformed = transform_assets(
        [
            {
                "id": 7,
                "hostName": "web.example.com",
                "vulnerabilities": {"critical": 1, "total": 3},
                "osFingerprint": {"product": "Ubuntu"},
            }
        ],
        "console-a",
    )

    assert transformed[0]["id"] == "console-a/7"
    assert transformed[0]["asset_id"] == "7"
    assert transformed[0]["host_name"] == "web.example.com"
    assert transformed[0]["vulnerabilities_critical"] == 1
    assert transformed[0]["os_product"] == "Ubuntu"
    assert transformed[0]["ip"] is None


def test_iter_resources_stops_after_the_last_page():
    session = MagicMock()
    session.get.side_effect = [
        _response([{"id": 1}], number=0, total_pages=2),
        _response([{"id": 2}], number=1, total_pages=2),
    ]

    pages = list(
        iter_resources(
            session,
            "https://insightvm.example.com:3780",
            "/api/3/assets",
            verify=True,
        )
    )

    assert pages == [[{"id": 1}], [{"id": 2}]]
    assert session.get.call_count == 2


def test_iter_resources_stops_on_an_empty_page():
    session = MagicMock()
    session.get.return_value = _response([], number=0, total_pages=1)

    assert (
        list(
            iter_resources(
                session,
                "https://insightvm.example.com:3780",
                "/api/3/assets",
                verify=True,
            )
        )
        == []
    )


def test_start_skips_when_the_console_is_not_configured():
    start_insightvm_ingestion(MagicMock(), Config(neo4j_uri="bolt://localhost:7687"))


def _response(resources: list[dict], number: int, total_pages: int) -> MagicMock:
    response = MagicMock()
    response.json.return_value = {
        "resources": resources,
        "page": {"number": number, "size": 100, "totalPages": total_pages},
    }
    response.raise_for_status.return_value = None
    return response


def test_iter_resources_raises_on_http_errors():
    session = MagicMock()
    response = MagicMock()
    response.raise_for_status.side_effect = requests.HTTPError("401")
    session.get.return_value = response

    with pytest.raises(requests.HTTPError):
        list(
            iter_resources(
                session,
                "https://insightvm.example.com:3780",
                "/api/3/assets",
                verify=True,
            )
        )
