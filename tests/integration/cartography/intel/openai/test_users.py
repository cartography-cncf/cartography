from unittest.mock import patch

import requests

import cartography.intel.openai.users
import tests.data.openai.users
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "org-iwai3meew4phaeNgu8ae"


def _ensure_local_neo4j_has_test_users(neo4j_session):
    cartography.intel.openai.users.load_users(
        neo4j_session,
        cartography.intel.openai.users.transform(
            tests.data.openai.users.OPENAI_USERS, TEST_ORG_ID
        ),
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.openai.users,
    "get_organization_data_retention",
    return_value="zero_data_retention",
)
@patch.object(
    cartography.intel.openai.users,
    "get",
    return_value=tests.data.openai.users.OPENAI_USERS,
)
def test_load_openai_users(mock_api, mock_data_retention, neo4j_session):
    """
    Ensure that users actually get loaded
    """
    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": "https://api.openai.com/v1",
        "ORG_ID": TEST_ORG_ID,
    }

    # Act
    cartography.intel.openai.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        TEST_ORG_ID,
    )

    # Assert Organization exists with its data retention control
    assert check_nodes(
        neo4j_session, "OpenAIOrganization", ["id", "data_retention"]
    ) == {(TEST_ORG_ID, "zero_data_retention")}

    # Assert Users exist
    expected_nodes = {
        (
            f"{TEST_ORG_ID}/user-ou3doohoeX6xie1Quiem",
            "user-ou3doohoeX6xie1Quiem",
            "hjsimpson@simpson.corp",
        ),
        (
            f"{TEST_ORG_ID}/user-uJeighaeFair8shaa2av",
            "user-uJeighaeFair8shaa2av",
            "mbsimpson@simpson.corp",
        ),
    }
    assert (
        check_nodes(neo4j_session, "OpenAIUser", ["id", "user_id", "email"])
        == expected_nodes
    )

    # Assert users are linked to the correct org
    expected_rels = {
        (
            f"{TEST_ORG_ID}/user-ou3doohoeX6xie1Quiem",
            TEST_ORG_ID,
        ),
        (
            f"{TEST_ORG_ID}/user-uJeighaeFair8shaa2av",
            TEST_ORG_ID,
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "OpenAIUser",
            "id",
            "OpenAIOrganization",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )


@patch.object(
    cartography.intel.openai.users,
    "get_organization_data_retention",
    return_value="zero_data_retention",
)
@patch.object(cartography.intel.openai.users, "get")
def test_each_organization_holds_its_own_user_node(
    get_users, mock_data_retention, neo4j_session
):
    # Arrange
    reader = {"id": "user-shared", "email": "shared@example.com", "role": "reader"}
    owner = {"id": "user-shared", "email": "shared@example.com", "role": "owner"}
    query = """
        MATCH (u:OpenAIUser{user_id: 'user-shared'})
        OPTIONAL MATCH (org:OpenAIOrganization)-[:RESOURCE]->(u)
        RETURN u.id, org.id, u.role ORDER BY u.id
    """

    def sync(org, users, tag):
        get_users.return_value = users
        cartography.intel.openai.users.sync(
            neo4j_session,
            requests.Session(),
            {"ORG_ID": org, "BASE_URL": "", "UPDATE_TAG": tag},
            org,
        )

    # Act: each organization syncs on its own, with its own update tag.
    sync("org-a", [reader], 1)
    sync("org-b", [owner], 2)

    # Assert: each organization holds its own node with its own role.
    assert neo4j_session.run(query).values() == [
        ["org-a/user-shared", "org-a", "reader"],
        ["org-b/user-shared", "org-b", "owner"],
    ]

    # Act and assert: dropping the user from one organization deletes only that organization's node.
    sync("org-a", [], 3)
    assert neo4j_session.run(query).values() == [
        ["org-b/user-shared", "org-b", "owner"]
    ]
