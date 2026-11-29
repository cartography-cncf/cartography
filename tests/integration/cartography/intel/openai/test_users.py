from unittest.mock import Mock
from unittest.mock import patch

import neo4j
import pytest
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
        tests.data.openai.users.OPENAI_USERS,
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.openai.users,
    "get",
    return_value=tests.data.openai.users.OPENAI_USERS,
)
def test_load_openai_users(mock_api, neo4j_session):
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

    # Assert Organization exists
    assert check_nodes(neo4j_session, "OpenAIOrganization", ["id"]) == {(TEST_ORG_ID,)}

    # Assert Users exist
    expected_nodes = {
        (
            "user-ou3doohoeX6xie1Quiem",
            "hjsimpson@simpson.corp",
        ),
        (
            "user-uJeighaeFair8shaa2av",
            "mbsimpson@simpson.corp",
        ),
    }
    assert check_nodes(neo4j_session, "OpenAIUser", ["id", "email"]) == expected_nodes

    # Assert users are linked to the correct org
    expected_rels = {
        (
            "user-ou3doohoeX6xie1Quiem",
            TEST_ORG_ID,
        ),
        (
            "user-uJeighaeFair8shaa2av",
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


@pytest.mark.parametrize("order", [("org-a", "org-b"), ("org-b", "org-a")])  # type: ignore[misc]
@patch.object(cartography.intel.openai.users, "get")
def test_shared_user_memberships(
    get_users: Mock, neo4j_session: neo4j.Session, order: tuple[str, str]
) -> None:
    # Arrange
    rows = {
        "org-a": {"id": "shared", "role": "reader", "added_at": 1700000000},
        "org-b": {"id": "shared", "role": "owner", "added_at": 1710000000},
    }
    # A user of an organization that has not synced since the upgrade, so its membership
    # carries no role yet.
    neo4j_session.run(
        """
        MERGE (:OpenAIOrganization{id: 'org-legacy'})-[:RESOURCE]->(u:OpenAIUser{id: 'legacy'})
        SET u.role = 'owner'
        """
    )
    query = """
        MATCH (org:OpenAIOrganization)-[r:RESOURCE]->(u:OpenAIUser{id: 'shared'})
        RETURN org.id, r.role, r.added_at, u.role, u.added_at ORDER BY org.id
    """

    def sync(org: str, present: bool, tag: int) -> None:
        get_users.return_value = [rows[org]] if present else []
        cartography.intel.openai.users.sync(
            neo4j_session,
            requests.Session(),
            {"ORG_ID": org, "BASE_URL": "", "UPDATE_TAG": tag},
            org,
        )

    # Act: each organization syncs on its own, with its own update tag.
    for tag, org in enumerate(order, start=1):
        sync(org, True, tag)

    # Assert: highest-privilege role (owner > reader) and earliest added_at win regardless of order.
    assert neo4j_session.run(query).values() == [
        ["org-a", "reader", 1700000000, "owner", 1700000000],
        ["org-b", "owner", 1710000000, "owner", 1700000000],
    ]

    # Act and assert: removing the owner org falls back to the remaining membership's values.
    sync("org-b", False, 3)
    assert neo4j_session.run(query).values() == [
        ["org-a", "reader", 1700000000, "reader", 1700000000]
    ]
    sync("org-a", False, 4)
    assert (
        neo4j_session.run("MATCH (u:OpenAIUser{id: 'shared'}) RETURN u").values() == []
    )

    # Assert: syncing other organizations leaves the legacy user's role alone.
    assert neo4j_session.run(
        "MATCH (u:OpenAIUser{id: 'legacy'}) RETURN u.role"
    ).value() == ["owner"]
