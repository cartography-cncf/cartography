import json
from unittest.mock import Mock

import pytest
import requests

from cartography.intel.openai import projects
from cartography.intel.openai import users
from tests.integration.util import check_nodes
from tests.integration.util import check_rels


@pytest.mark.parametrize("status_code", [403, 404])
@pytest.mark.parametrize("initial_retention", [None, "zero_data_retention"])
def test_unreadable_retention_preserves_prior_values(
    neo4j_session, mocker, status_code, initial_retention
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    project = {"id": "proj-test", "name": "Before", "status": "active"}
    mocker.patch.object(users, "get", return_value=[])
    mocker.patch.object(projects, "get", return_value=[project])
    mocker.patch.object(projects, "get_project_users", return_value=[])
    response = requests.Response()
    response.status_code = 200 if initial_retention else status_code
    response._content = json.dumps({"type": initial_retention}).encode()
    api_session = Mock(spec=requests.Session)
    api_session.get.return_value = response

    def sync(tag):
        parameters = {
            "BASE_URL": "https://api.openai.com/v1",
            "ORG_ID": "org-test",
            "UPDATE_TAG": tag,
        }
        users.sync(neo4j_session, api_session, parameters, "org-test")
        projects.sync(neo4j_session, api_session, parameters, "org-test")

    # Act: load the initial value, or start with unreadable settings.
    sync(1)

    # Assert
    for label in ("OpenAIOrganization", "OpenAIProject"):
        assert check_nodes(neo4j_session, label, ["data_retention"]) == {
            (initial_retention,)
        }

    # Arrange: lose access while the project changes.
    response.status_code = status_code
    response._content = b"{}"
    project["name"] = "After"

    # Act
    sync(2)

    # Assert: retain the prior setting while continuing normal ingestion.
    assert check_nodes(
        neo4j_session, "OpenAIOrganization", ["data_retention", "lastupdated"]
    ) == {(initial_retention, 2)}
    assert check_nodes(
        neo4j_session, "OpenAIProject", ["data_retention", "lastupdated", "name"]
    ) == {(initial_retention, 2, "After")}
    assert check_rels(
        neo4j_session,
        "OpenAIOrganization",
        "id",
        "OpenAIProject",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {("org-test", "proj-test")}

    # Arrange: access returns with a different setting.
    response.status_code = 200
    response._content = b'{"type": "modified_abuse_monitoring"}'

    # Act
    sync(3)

    # Assert
    for label in ("OpenAIOrganization", "OpenAIProject"):
        assert check_nodes(neo4j_session, label, ["data_retention", "lastupdated"]) == {
            ("modified_abuse_monitoring", 3)
        }
