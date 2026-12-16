from unittest.mock import patch

import requests

import cartography.intel.sentry.members
import cartography.intel.sentry.organizations
import cartography.intel.sentry.teams
import tests.data.sentry.members
import tests.data.sentry.organizations
import tests.data.sentry.teams
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_SLUG = "simpson-corp"
TEST_BASE_URL = "https://sentry.io/api/0"
TEST_ORG_ID = f"{TEST_BASE_URL}/organizations/100"


def _setup_org_and_teams(neo4j_session):
    """Create prerequisite org and team nodes."""
    with patch.object(
        cartography.intel.sentry.organizations,
        "get",
        return_value=tests.data.sentry.organizations.SENTRY_ORGANIZATIONS,
    ):
        cartography.intel.sentry.organizations.sync(
            neo4j_session,
            requests.Session(),
            TEST_UPDATE_TAG,
            TEST_BASE_URL,
        )

    common_job_parameters = {"UPDATE_TAG": TEST_UPDATE_TAG, "ORG_ID": TEST_ORG_ID}
    with patch.object(
        cartography.intel.sentry.teams,
        "get",
        return_value=tests.data.sentry.teams.SENTRY_TEAMS,
    ):
        cartography.intel.sentry.teams.sync(
            neo4j_session,
            requests.Session(),
            TEST_ORG_ID,
            TEST_ORG_SLUG,
            TEST_UPDATE_TAG,
            common_job_parameters,
            TEST_BASE_URL,
        )


@patch.object(
    cartography.intel.sentry.members,
    "_get_team_memberships",
    return_value=tests.data.sentry.members.SENTRY_TEAM_MEMBERSHIPS,
)
@patch.object(
    cartography.intel.sentry.members,
    "get",
    return_value=tests.data.sentry.members.SENTRY_MEMBERS,
)
def test_sync_sentry_members(mock_get, mock_memberships, neo4j_session):
    # Arrange
    _setup_org_and_teams(neo4j_session)
    common_job_parameters = {"UPDATE_TAG": TEST_UPDATE_TAG, "ORG_ID": TEST_ORG_ID}
    teams = cartography.intel.sentry.teams.transform(
        tests.data.sentry.teams.SENTRY_TEAMS, TEST_ORG_ID
    )

    # Act
    cartography.intel.sentry.members.sync(
        neo4j_session,
        requests.Session(),
        TEST_ORG_ID,
        TEST_ORG_SLUG,
        TEST_UPDATE_TAG,
        common_job_parameters,
        TEST_BASE_URL,
        teams,
    )

    # Assert members exist
    assert check_nodes(neo4j_session, "SentryUser", ["id", "sentry_id", "email"]) == {
        (f"{TEST_ORG_ID}/members/300", "300", "mbsimpson@simpson.corp"),
        (f"{TEST_ORG_ID}/members/301", "301", "hjsimpson@simpson.corp"),
    }

    # Assert UserAccount semantic label
    expected_user_accounts = {
        (f"{TEST_ORG_ID}/members/300",),
        (f"{TEST_ORG_ID}/members/301",),
    }
    assert check_nodes(neo4j_session, "UserAccount", ["id"]) == expected_user_accounts

    # Assert RESOURCE relationship to org
    assert check_rels(
        neo4j_session,
        "SentryUser",
        "sentry_id",
        "SentryOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {("300", TEST_ORG_ID), ("301", TEST_ORG_ID)}

    # Assert MEMBER_OF relationship to teams
    # Marge (owner) -> all teams, Homer -> both teams
    assert check_rels(
        neo4j_session,
        "SentryUser",
        "sentry_id",
        "SentryTeam",
        "sentry_id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        ("300", "200"),  # Marge (owner) -> backend-team
        ("300", "201"),  # Marge (owner) -> frontend-team
        ("301", "200"),  # Homer -> backend-team
        ("301", "201"),  # Homer -> frontend-team
    }

    # Assert ADMIN_OF relationship to teams
    # Marge (owner) -> admin of all teams, Homer -> admin of backend only
    assert check_rels(
        neo4j_session,
        "SentryUser",
        "sentry_id",
        "SentryTeam",
        "sentry_id",
        "ADMIN_OF",
        rel_direction_right=True,
    ) == {
        ("300", "200"),  # Marge (owner) -> backend-team
        ("300", "201"),  # Marge (owner) -> frontend-team
        ("301", "200"),  # Homer -> admin of backend-team
    }


@patch.object(
    cartography.intel.sentry.members, "_get_team_memberships", return_value={}
)
@patch.object(cartography.intel.sentry.members, "get")
@patch.object(
    cartography.intel.sentry.organizations,
    "get",
    return_value=[{"id": "1", "slug": "sentry"}],
)
def test_each_instance_holds_its_own_user_node(
    _get_orgs, get_members, _get_team_memberships, neo4j_session
):
    # Arrange: two self-hosted Sentry instances number their first organization and
    # their first member 1.
    prod_url = "https://sentry.example.com/api/0"
    staging_url = "https://sentry-staging.example.com/api/0"
    query = """
        MATCH (o:SentryOrganization {slug: 'sentry'})-[:RESOURCE]->(u:SentryUser)
        RETURN u.id, o.id, u.email ORDER BY u.id
    """

    def sync(base_url, members, tag):
        org = cartography.intel.sentry.organizations.sync(
            neo4j_session, requests.Session(), tag, base_url
        )[0]
        get_members.return_value = members
        cartography.intel.sentry.members.sync(
            neo4j_session,
            requests.Session(),
            org["id"],
            org["slug"],
            tag,
            {"UPDATE_TAG": tag, "ORG_ID": org["id"]},
            base_url,
            [],
        )

    # Act: each instance syncs on its own, with its own update tag.
    sync(prod_url, [{"id": "1", "email": "prod@example.com"}], 1)
    sync(staging_url, [{"id": "1", "email": "staging@example.com"}], 2)

    # Assert: each organization holds its own node with its own values.
    prod_user = [
        f"{prod_url}/organizations/1/members/1",
        f"{prod_url}/organizations/1",
        "prod@example.com",
    ]
    staging_user = [
        f"{staging_url}/organizations/1/members/1",
        f"{staging_url}/organizations/1",
        "staging@example.com",
    ]
    assert neo4j_session.run(query).values() == [staging_user, prod_user]

    # Act and assert: dropping the member from staging deletes only the staging node.
    sync(staging_url, [], 3)
    assert neo4j_session.run(query).values() == [prod_user]
