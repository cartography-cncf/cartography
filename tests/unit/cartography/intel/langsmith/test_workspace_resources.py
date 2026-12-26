import logging
from collections import Counter
from unittest.mock import MagicMock

import pytest
import requests

from cartography.intel.langsmith import exposure
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.workspace_resources import get_mcp_servers
from cartography.intel.langsmith.workspace_resources import get_projects
from cartography.intel.langsmith.workspace_resources import get_taggings
from cartography.intel.langsmith.workspace_resources import transform_deployment_tags
from cartography.intel.langsmith.workspace_resources import transform_project_tags
from tests.data.langsmith.fake_client import FakeLangSmithClient
from tests.data.langsmith.fake_client import SIMPSON_CORP_ROUTES
from tests.data.langsmith.workspaces import WORKSPACE_PROD_ID


def _http_error(status_code: int) -> requests.HTTPError:
    response = MagicMock()
    response.status_code = status_code
    return requests.HTTPError(f"{status_code} Client Error", response=response)


def _client(gateway_side_effect):
    client = MagicMock()
    client.get.return_value = {
        "mcp_vendors": [{"vendor_id": "arcade"}, {"vendor_id": "composio"}]
    }
    client.get_paginated_envelope.side_effect = gateway_side_effect
    return client


@pytest.mark.parametrize(
    "first_vendor_error, expected_complete",
    [
        # The syncing user has no connection to the vendor: gateways may still exist.
        (_http_error(400), False),
        # LangSmith cannot list gateways for this vendor at all: nothing to list.
        (_http_error(501), True),
        # The vendor route is not served: also nothing to list.
        (LangSmithFetchError("/mcp-servers", 404, "HTTP 404"), True),
        # Hidden from this credential: gateways may exist, so cleanup must be skipped.
        (LangSmithFetchError("/mcp-servers", 403, "HTTP 403"), False),
    ],
)
def test_get_mcp_servers_skips_a_failing_vendor(first_vendor_error, expected_complete):
    # Arrange
    client = _client(
        [
            first_vendor_error,
            [{"id": "gw-1", "name": "Composio gateway", "tools": []}],
        ]
    )

    # Act
    servers, complete = get_mcp_servers(client, "org-1", "ws-1")

    # Assert
    assert [s["id"] for s in servers] == ["gw-1"]
    assert complete is expected_complete


def test_get_mcp_servers_reraises_other_http_errors():
    # Arrange
    client = _client([_http_error(500)])

    # Act and assert
    with pytest.raises(requests.HTTPError):
        get_mcp_servers(client, "org-1", "ws-1")


def test_get_taggings_indexes_tag_values_by_resource_type_and_id():
    # Arrange
    client = MagicMock()
    client.get.return_value = [
        {
            "tag_value_id": "tv-prod",
            "resources": {
                "projects": [{"resource_id": "proj-1"}],
                "deployments": [{"resource_id": "dep-1"}],
                "datasets": [],
            },
        },
        {
            "tag_value_id": "tv-team",
            "resources": {"projects": [{"resource_id": "proj-1"}]},
        },
    ]

    # Act
    taggings, complete = get_taggings(client, "org-1", "ws-1")

    # Assert
    assert taggings == {
        "projects": {"proj-1": ["tv-prod", "tv-team"]},
        "deployments": {"dep-1": ["tv-prod"]},
        "datasets": {},
    }
    assert complete is True


@pytest.mark.parametrize(
    "status, expected_complete",
    [(404, True), (403, False), (None, False)],
)
def test_get_taggings_reports_failures(status, expected_complete):
    # Arrange
    client = MagicMock()
    client.get.side_effect = LangSmithFetchError(
        "/api/v1/workspaces/current/taggings", status, "failed"
    )

    # Act
    taggings, complete = get_taggings(client, "org-1", "ws-1")

    # Assert
    assert taggings == {}
    assert complete is expected_complete


def test_transform_project_tags_emits_one_record_per_tag_value():
    # Act
    records = transform_project_tags({"proj-1": ["tv-prod", "tv-team"]})

    # Assert
    assert records == [
        {"project_id": "proj-1", "tag_value_id": "tv-prod"},
        {"project_id": "proj-1", "tag_value_id": "tv-team"},
    ]


def test_transform_deployment_tags_emits_one_record_per_tag_value():
    # Act
    records = transform_deployment_tags({"dep-1": ["tv-prod", "tv-team"]})

    # Assert
    assert records == [
        {"deployment_id": "dep-1", "tag_value_id": "tv-prod"},
        {"deployment_id": "dep-1", "tag_value_id": "tv-team"},
    ]


def test_get_projects_requests_tracing_projects_without_enrichment():
    # Arrange
    client = MagicMock()

    # Act
    get_projects(client, "org-1", "ws-1")

    # Assert
    client.get_paginated.assert_called_once_with(
        "/api/v1/sessions",
        params={"reference_free": "true", "skip_enrichment": "true"},
        org_id="org-1",
        tenant_id="ws-1",
        page_size=100,
    )


def test_an_unconnected_vendor_is_tallied_not_warned(caplog):
    # Arrange
    client = _client([_http_error(400), []])
    unconnected = Counter()

    # Act
    with caplog.at_level(logging.DEBUG):
        _, complete = get_mcp_servers(
            client, "org-1", "ws-1", unconnected_vendors=unconnected
        )

    # Assert
    # Every workspace answers 400 when the syncing user has no Arcade connection. That
    # is an expected state, so it must not add a warning per workspace, but the gateways
    # were not read, so cleanup must not treat them as gone.
    assert complete is False
    assert unconnected == Counter({"arcade": 1})
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.mark.parametrize(
    "fetch, answering_route, sibling_route",
    [
        (
            exposure.get_public_shares,
            "/api/v1/workspaces/current/shared",
            "/api/v1/repos",
        ),
        (exposure.get_webhooks, "/api/v1/runs/rules", "/api/v1/prompt-webhooks"),
    ],
    ids=["shares", "webhooks"],
)
@pytest.mark.parametrize(
    "sibling_status, expected_complete",
    [(404, True), (403, False)],
    ids=["sibling not served", "sibling denied"],
)
def test_a_failed_sibling_listing_keeps_what_the_other_returned(
    fetch, answering_route, sibling_route, sibling_status, expected_complete
):
    # Arrange
    client = FakeLangSmithClient(failures={(sibling_route, "w1"): sibling_status})
    client.routes = {
        (answering_route, "w1"): SIMPSON_CORP_ROUTES[
            (answering_route, WORKSPACE_PROD_ID)
        ]
    }

    # Act
    rows, complete = fetch(client, "org-1", "w1")

    # Assert
    assert rows
    assert complete is expected_complete


def test_public_repos_are_listed_for_every_repo_type_including_archived_ones():
    # Arrange
    client = MagicMock()
    client.get_paginated_envelope.return_value = []
    client.get_cursor_paginated.return_value = []

    # Act
    exposure.get_public_shares(client, "org-1", "ws-1")

    # Assert
    # The listing defaults to prompt repos that aren't archived.
    params = client.get_cursor_paginated.call_args.kwargs["params"]
    assert params["repo_types"] == ["prompt", "file", "agent", "skill"]
    assert params["is_archived"] == "allow"


def test_a_thread_id_reused_in_another_project_is_a_separate_share():
    # Arrange
    client = FakeLangSmithClient()
    client.routes = {
        ("/api/v1/workspaces/current/shared", "w1"): [
            {
                "type": "thread",
                "thread_id": "conversation-1",
                "session_id": "project-1",
            },
            {
                "type": "thread",
                "thread_id": "conversation-1",
                "session_id": "project-2",
            },
        ],
        ("/api/v1/repos", "w1"): [],
    }

    # Act
    shares, _ = exposure.get_public_shares(client, "org-1", "w1")

    # Assert
    assert [share["id"] for share in shares] == [
        "thread|project-1|conversation-1",
        "thread|project-2|conversation-1",
    ]


def test_webhooks_that_cannot_deliver_do_not_fail_the_listing_or_look_enabled():
    # Arrange
    client = FakeLangSmithClient()
    client.routes = {
        ("/api/v1/runs/rules", "w1"): [
            {
                "id": "rule",
                "is_enabled": True,
                "webhooks": [{"url": "https://[broken"}],
            },
        ],
        ("/api/v1/prompt-webhooks", "w1"): [
            {"id": "idle", "url": "http://ci.example/", "triggers": []},
            {"id": "live", "url": "http://ci.example/", "triggers": ["commit"]},
        ],
    }

    # Act
    webhooks, _ = exposure.get_webhooks(client, "org-1", "w1")

    # Assert
    assert [(hook["id"], hook["host"], hook["enabled"]) for hook in webhooks] == [
        ("rule|0", None, True),
        ("idle", "ci.example", False),
        ("live", "ci.example", True),
    ]


@pytest.mark.parametrize(
    "endpoint_url, expected",
    [
        (None, "traces"),
        ("https://s3.eu-west-1.amazonaws.com", "traces"),
        ("https://storage.googleapis.com", None),
        ("https://traces.s3-fips.dualstack.us-gov-west-1.amazonaws.com", "traces"),
        ("https://minio-1.us-east-1.elb.amazonaws.com", None),
        ("https://s3.amazonaws.com.example", None),
        ("https://[broken", None),
    ],
)
def test_only_an_export_to_amazon_s3_links_to_a_bucket(endpoint_url, expected):
    # Arrange
    destination = {
        "id": "d1",
        "config": {"bucket_name": "traces", "endpoint_url": endpoint_url},
    }

    # Act
    transformed = exposure.transform_bulk_export_destination(destination, "w1")

    # Assert
    assert transformed["aws_bucket_name"] == expected
