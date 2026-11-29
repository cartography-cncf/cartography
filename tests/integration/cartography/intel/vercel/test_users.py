from unittest.mock import Mock
from unittest.mock import patch

import neo4j
import pytest
import requests

import cartography.intel.vercel.teams
import cartography.intel.vercel.users
import tests.data.vercel.users
from tests.integration.cartography.intel.vercel.test_teams import (
    _ensure_local_neo4j_has_test_teams,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_TEAM_ID = "team_abc123"
TEST_BASE_URL = "https://api.fake-vercel.com"


def _ensure_local_neo4j_has_test_users(neo4j_session):
    cartography.intel.vercel.users.load_users(
        neo4j_session,
        tests.data.vercel.users.VERCEL_USERS,
        TEST_TEAM_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.vercel.users,
    "get",
    return_value=tests.data.vercel.users.VERCEL_USERS,
)
def test_load_vercel_users(mock_api, neo4j_session):
    """
    Ensure that users actually get loaded and linked to their team
    """

    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": TEST_BASE_URL,
        "TEAM_ID": TEST_TEAM_ID,
    }
    _ensure_local_neo4j_has_test_teams(neo4j_session)

    # Act
    cartography.intel.vercel.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
    )

    # Assert Users exist
    expected_nodes = {
        ("user_homer", "homer@example.com"),
        ("user_marge", "marge@example.com"),
    }
    assert check_nodes(neo4j_session, "VercelUser", ["id", "email"]) == expected_nodes

    # Assert Users are connected with Team via RESOURCE (Team -RESOURCE-> User)
    expected_rels = {
        ("user_homer", TEST_TEAM_ID),
        ("user_marge", TEST_TEAM_ID),
    }
    assert (
        check_rels(
            neo4j_session,
            "VercelUser",
            "id",
            "VercelTeam",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )

    # Assert Users are also connected with Team via MEMBER_OF
    # (User -MEMBER_OF-> Team) carrying membership properties
    assert (
        check_rels(
            neo4j_session,
            "VercelUser",
            "id",
            "VercelTeam",
            "id",
            "MEMBER_OF",
            rel_direction_right=True,
        )
        == expected_rels
    )


@pytest.mark.parametrize("order", [("team-a", "team-b"), ("team-b", "team-a")])  # type: ignore[misc]
@patch.object(cartography.intel.vercel.users, "get")
def test_shared_user_memberships(
    get_users: Mock, neo4j_session: neo4j.Session, order: tuple[str, str]
) -> None:
    # Arrange
    rows = {
        "team-a": {
            "uid": "shared",
            "role": "MEMBER",
            "confirmed": False,
            "joinedFrom": {"origin": "mail"},
            "createdAt": 1700000000000,
        },
        "team-b": {
            "uid": "shared",
            "role": "OWNER",
            "confirmed": True,
            "joinedFrom": {"origin": "link"},
            "createdAt": 1710000000000,
        },
    }
    query = """
        MATCH (u:VercelUser{id: 'shared'})-[r:MEMBER_OF]->(t:VercelTeam)
        RETURN t.id, r.role, r.confirmed, r.joined_from, r.created_at,
               u.role, u.confirmed, u.joined_from, u.created_at, u._ont_active ORDER BY t.id
    """

    def sync(team: str, present: bool, tag: int) -> None:
        # The Vercel ingestion syncs the team before its users, with the same update tag.
        cartography.intel.vercel.teams.load_teams(neo4j_session, [{"id": team}], tag)
        get_users.return_value = [dict(rows[team])] if present else []
        cartography.intel.vercel.users.sync(
            neo4j_session,
            requests.Session(),
            {"TEAM_ID": team, "BASE_URL": "", "UPDATE_TAG": tag},
        )

    # Act: each team syncs on its own, with its own update tag.
    for tag, team in enumerate(order, start=1):
        sync(team, True, tag)

    # Assert: the highest-privilege membership's role and join method, confirmed in any
    # team, and the earliest created_at win regardless of sync order.
    first = ["MEMBER", False, "mail", 1700000000000]
    second = ["OWNER", True, "link", 1710000000000]
    combined = ["OWNER", True, "link", 1700000000000]
    assert neo4j_session.run(query).values() == [
        ["team-a", *first, *combined, True],
        ["team-b", *second, *combined, True],
    ]

    # Pre-upgrade MEMBER_OF edges lacking created_at must not wipe a known created_at.
    neo4j_session.run(
        """
        MATCH (:VercelUser{id: 'shared'})-[r:MEMBER_OF]->(:VercelTeam{id: 'team-a'})
        REMOVE r.created_at
        """
    )
    sync("team-b", True, 3)
    assert (
        neo4j_session.run(
            "MATCH (u:VercelUser{id: 'shared'}) RETURN u.created_at"
        ).single()["u.created_at"]
        == 1710000000000
    )

    # Restore team-a, then remove team-b (the OWNER/confirmed team) and finally team-a.
    sync("team-a", True, 4)
    sync("team-b", False, 5)
    assert neo4j_session.run(query).values() == [["team-a", *first, *first, False]]
    assert neo4j_session.run(
        "MATCH (t:VercelTeam)-[:RESOURCE]->(:VercelUser{id:'shared'}) RETURN t.id"
    ).value() == ["team-a"]
    sync("team-a", False, 6)
    assert (
        neo4j_session.run("MATCH (u:VercelUser{id: 'shared'}) RETURN u").values() == []
    )
