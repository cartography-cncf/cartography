import json
from unittest.mock import Mock

import pytest
import requests

from cartography.config import Config
from cartography.intel.openai import start_openai_ingestion
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

BASE_URL = "https://api.openai.com/v1/organization"
ORG_RETENTION_URL = f"{BASE_URL}/data_retention"
PROJECT_URL = f"{BASE_URL}/projects/proj-test"
PROJECT_RETENTION_URL = f"{PROJECT_URL}/data_retention"


@pytest.mark.parametrize("status_code", [403, 404])
@pytest.mark.parametrize("unreadable_url", [ORG_RETENTION_URL, PROJECT_RETENTION_URL])
def test_unreadable_retention_clears_only_the_affected_node(
    neo4j_session, mocker, status_code, unreadable_url
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    project = {"id": "proj-test", "name": "Before", "status": "active"}
    responses = {
        f"{BASE_URL}/users": (200, {"data": []}),
        f"{BASE_URL}/projects": (200, {"data": [project]}),
        f"{PROJECT_URL}/users": (200, {"data": []}),
        f"{PROJECT_URL}/service_accounts": (200, {"data": []}),
        f"{PROJECT_URL}/api_keys": (200, {"data": []}),
        f"{BASE_URL}/admin_api_keys": (200, {"data": []}),
        ORG_RETENTION_URL: (200, {"type": "zero_data_retention"}),
        PROJECT_RETENTION_URL: (
            200,
            {"type": "organization_default", "retention_guardrails": False},
        ),
    }

    def get(url, **kwargs):
        status, body = responses[url]
        response = requests.Response()
        response.url = url
        response.status_code = status
        response._content = json.dumps(body).encode()
        return response

    api_session = Mock(spec=requests.Session, headers={})
    api_session.get.side_effect = get
    mocker.patch("cartography.intel.openai.requests.session", return_value=api_session)

    def sync(tag):
        api_session.get.reset_mock()
        start_openai_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://unused",
                update_tag=tag,
                openai_apikey="test-key",
                openai_org_id="org-test",
            ),
        )
        retention_urls = {
            call.args[0]
            for call in api_session.get.call_args_list
            if call.args[0].endswith("/data_retention")
        }
        assert retention_urls == {ORG_RETENTION_URL, PROJECT_RETENTION_URL}

    # Act
    sync(1)

    # Assert the two endpoints populate distinct properties.
    assert check_nodes(neo4j_session, "OpenAIOrganization", ["data_retention"]) == {
        ("zero_data_retention",)
    }
    assert check_nodes(
        neo4j_session, "OpenAIProject", ["data_retention", "retention_guardrails"]
    ) == {("organization_default", False)}

    # Arrange
    successful_response = responses[unreadable_url]
    responses[unreadable_url] = (status_code, {})
    project["name"] = "After"

    # Act
    sync(2)

    # Assert only the affected settings are cleared.
    org_retention = (
        None if unreadable_url == ORG_RETENTION_URL else "zero_data_retention"
    )
    project_retention, guardrails = (
        (None, None)
        if unreadable_url == PROJECT_RETENTION_URL
        else ("organization_default", False)
    )
    assert check_nodes(
        neo4j_session, "OpenAIOrganization", ["data_retention", "lastupdated"]
    ) == {(org_retention, 2)}
    assert check_nodes(
        neo4j_session,
        "OpenAIProject",
        ["data_retention", "retention_guardrails", "lastupdated", "name"],
    ) == {(project_retention, guardrails, 2, "After")}
    assert check_rels(
        neo4j_session,
        "OpenAIOrganization",
        "id",
        "OpenAIProject",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {("org-test", "proj-test")}

    # Arrange
    responses[unreadable_url] = successful_response

    # Act
    sync(3)

    # Assert the cleared settings are restored.
    assert check_nodes(neo4j_session, "OpenAIOrganization", ["data_retention"]) == {
        ("zero_data_retention",)
    }
    assert check_nodes(
        neo4j_session, "OpenAIProject", ["data_retention", "retention_guardrails"]
    ) == {("organization_default", False)}
