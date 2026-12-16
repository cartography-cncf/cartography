"""Integration tests for GitLab users module."""

from typing import Any
from unittest.mock import Mock
from unittest.mock import patch

import neo4j
import pytest
import requests

from cartography.intel.gitlab.users import cleanup_users
from cartography.intel.gitlab.users import sync_gitlab_users
from tests.data.gitlab.users import GET_GITLAB_COMMITS
from tests.data.gitlab.users import GET_GITLAB_GROUP_MEMBERS
from tests.data.gitlab.users import GET_GITLAB_ORG_MEMBERS
from tests.data.gitlab.users import TEST_ORG_URL
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = 100
TEST_GROUP_ID = 20
TEST_PROJECT_ID = 123
TEST_GITLAB_URL = "https://gitlab.example.com"
TEST_ORG_NODE_ID = "https://gitlab.example.com/groups/100"
TEST_GROUP_NODE_ID = "https://gitlab.example.com/groups/20"
TEST_PROJECT_NODE_ID = "https://gitlab.example.com/projects/123"
ALICE_ID = "https://gitlab.example.com/groups/100/users/1"
BOB_ID = "https://gitlab.example.com/groups/100/users/2"


def _create_test_organization(neo4j_session):
    """Create test GitLabOrganization node."""
    neo4j_session.run(
        """
        MERGE (org:GitLabOrganization{id: $org_id})
        ON CREATE SET org.firstseen = timestamp()
        SET org.lastupdated = $update_tag,
            org.name = 'myorg',
            org.web_url = $org_url,
            org.gitlab_url = $gitlab_url
        """,
        org_id=TEST_ORG_NODE_ID,
        org_url=TEST_ORG_URL,
        gitlab_url=TEST_GITLAB_URL,
        update_tag=TEST_UPDATE_TAG,
    )


def _create_test_group(neo4j_session):
    """Create test GitLabGroup node."""
    neo4j_session.run(
        """
        MERGE (g:GitLabGroup{id: $group_id})
        ON CREATE SET g.firstseen = timestamp()
        SET g.lastupdated = $update_tag,
            g.name = 'Platform',
            g.web_url = $group_url,
            g.gitlab_url = $gitlab_url
        """,
        group_id=TEST_GROUP_NODE_ID,
        group_url="https://gitlab.example.com/myorg/platform",
        gitlab_url=TEST_GITLAB_URL,
        update_tag=TEST_UPDATE_TAG,
    )


def _create_test_project(neo4j_session):
    """Create test GitLabProject node."""
    neo4j_session.run(
        """
        MERGE (p:GitLabProject{id: $project_id})
        ON CREATE SET p.firstseen = timestamp()
        SET p.lastupdated = $update_tag,
            p.name = 'awesome-project',
            p.web_url = $project_url,
            p.gitlab_url = $gitlab_url
        """,
        project_id=TEST_PROJECT_NODE_ID,
        project_url="https://gitlab.example.com/myorg/awesome-project",
        gitlab_url=TEST_GITLAB_URL,
        update_tag=TEST_UPDATE_TAG,
    )


@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_sync_gitlab_users(
    mock_get_organization,
    mock_get_group_members,
    mock_get_commits,
    neo4j_session,
):
    """Test end-to-end sync of GitLab users with group memberships and commit activity."""
    # Arrange - Clean up any existing users first
    neo4j_session.run("MATCH (u:GitLabUser) DETACH DELETE u")

    _create_test_organization(neo4j_session)
    _create_test_group(neo4j_session)
    _create_test_project(neo4j_session)

    # Mock API responses
    # Use side_effect to return different data for org vs group member calls
    # First call: org members (Alice + Bob), Second call: group members (Alice only)
    mock_get_organization.return_value = {"web_url": TEST_ORG_URL, "name": "myorg"}
    mock_get_group_members.side_effect = [
        GET_GITLAB_ORG_MEMBERS,  # First call: organization members
        GET_GITLAB_GROUP_MEMBERS,  # Second call: Platform group members
    ]
    mock_get_commits.return_value = GET_GITLAB_COMMITS

    test_groups = [
        {
            "id": TEST_GROUP_ID,
            "web_url": "https://gitlab.example.com/myorg/platform",
            "name": "Platform",
        }
    ]

    test_projects = [
        {
            "id": TEST_PROJECT_ID,
            "web_url": "https://gitlab.example.com/myorg/awesome-project",
            "name": "awesome-project",
        }
    ]

    # Act
    sync_gitlab_users(
        neo4j_session,
        "https://gitlab.example.com",
        "fake-token",
        TEST_UPDATE_TAG,
        {
            "ORGANIZATION_ID": TEST_ORG_ID,
            "org_id": TEST_ORG_NODE_ID,
            "gitlab_url": TEST_GITLAB_URL,
        },
        test_groups,
        test_projects,
        commits_since_days=90,
    )

    # Assert - Check both user nodes exist
    expected_users = {
        (ALICE_ID, 1, "alice", "Alice Smith"),
        (BOB_ID, 2, "bob", "Bob Jones"),
    }
    assert (
        check_nodes(
            neo4j_session, "GitLabUser", ["id", "gitlab_id", "username", "name"]
        )
        == expected_users
    )

    # Assert - Check MEMBER_OF relationship to group
    # Only Alice is in the Platform group, Bob is org-only. Her role survives loading her commits.
    assert (
        neo4j_session.run(
            """
        MATCH (u:GitLabUser)-[r:MEMBER_OF]->(g:GitLabGroup)
        RETURN u.id, g.id, r.role, r.access_level
        """
        ).values()
        == [[ALICE_ID, TEST_GROUP_NODE_ID, "maintainer", 40]]
    )

    # Assert - Check COMMITTED_TO relationship to project
    # Both Alice and Bob have commits
    expected_commits = {
        (ALICE_ID, TEST_PROJECT_NODE_ID),
        (BOB_ID, TEST_PROJECT_NODE_ID),
    }
    assert (
        check_rels(
            neo4j_session,
            "GitLabUser",
            "id",
            "GitLabProject",
            "id",
            "COMMITTED_TO",
        )
        == expected_commits
    )

    # Assert - Check COMMITTED_TO relationship properties for Alice (2 commits)
    alice_result = neo4j_session.run(
        """
        MATCH (u:GitLabUser)-[r:COMMITTED_TO]->(p:GitLabProject)
        WHERE u.id = $user_id AND p.id = $project_id
        RETURN r.commit_count AS commit_count,
               r.first_commit_date AS first_commit_date,
               r.last_commit_date AS last_commit_date
        """,
        user_id=ALICE_ID,
        project_id=TEST_PROJECT_NODE_ID,
    ).single()

    assert alice_result is not None, "Alice's COMMITTED_TO relationship should exist"
    assert alice_result["commit_count"] == 2, "Alice should have 2 commits"
    assert (
        alice_result["first_commit_date"] == "2024-12-01T10:00:00Z"
    ), "Alice's first commit date should match earliest commit"
    assert (
        alice_result["last_commit_date"] == "2024-12-05T14:30:00Z"
    ), "Alice's last commit date should match latest commit"

    # Assert - Check COMMITTED_TO relationship properties for Bob (1 commit)
    bob_result = neo4j_session.run(
        """
        MATCH (u:GitLabUser)-[r:COMMITTED_TO]->(p:GitLabProject)
        WHERE u.id = $user_id AND p.id = $project_id
        RETURN r.commit_count AS commit_count,
               r.first_commit_date AS first_commit_date,
               r.last_commit_date AS last_commit_date
        """,
        user_id=BOB_ID,
        project_id=TEST_PROJECT_NODE_ID,
    ).single()

    assert bob_result is not None, "Bob's COMMITTED_TO relationship should exist"
    assert bob_result["commit_count"] == 1, "Bob should have 1 commit"
    assert (
        bob_result["first_commit_date"] == "2024-12-03T09:15:00Z"
    ), "Bob's first commit date should match his only commit"
    assert (
        bob_result["last_commit_date"] == "2024-12-03T09:15:00Z"
    ), "Bob's last commit date should match his only commit"


def _http_error(status_code: int) -> requests.exceptions.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.exceptions.HTTPError(response=response)


MEMBER = {"id": 806, "username": "member", "name": "Member", "access_level": 30}


@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_unreadable_top_level_group_fails_the_sync(
    get_org: Mock, get_members: Mock, neo4j_session: neo4j.Session
) -> None:
    # Arrange
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}
    get_members.side_effect = _http_error(403)

    # Act and assert: reading the group as empty would let cleanup delete every user in it.
    with pytest.raises(requests.exceptions.HTTPError):
        sync_gitlab_users(
            neo4j_session,
            TEST_GITLAB_URL,
            "fake",
            TEST_UPDATE_TAG,
            {"ORGANIZATION_ID": 803, "UPDATE_TAG": TEST_UPDATE_TAG},
            [],
            [],
        )


@pytest.mark.parametrize(  # type: ignore[misc]
    "subgroup_members, project_commits",
    [
        pytest.param(_http_error(401), [], id="subgroup 401"),
        pytest.param([MEMBER], _http_error(429), id="project 429"),
    ],
)
@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_rejected_token_or_exhausted_rate_limit_fails_the_sync(
    get_org: Mock,
    get_members: Mock,
    get_commits: Mock,
    neo4j_session: neo4j.Session,
    subgroup_members: list[dict[str, Any]] | requests.exceptions.HTTPError,
    project_commits: list[dict[str, Any]] | requests.exceptions.HTTPError,
) -> None:
    # Arrange: the sync reads the top-level group, then subgroup 813, then project 823.
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}
    get_members.side_effect = [[MEMBER], subgroup_members]
    get_commits.side_effect = [project_commits]

    # Act and assert: every later read would fail the same way, so the sync stops.
    with pytest.raises(requests.exceptions.HTTPError):
        sync_gitlab_users(
            neo4j_session,
            TEST_GITLAB_URL,
            "fake",
            TEST_UPDATE_TAG,
            {"ORGANIZATION_ID": 803, "UPDATE_TAG": TEST_UPDATE_TAG},
            [{"id": 813}],
            [{"id": 823}],
        )


@pytest.mark.parametrize(  # type: ignore[misc]
    "project_failure",
    [
        pytest.param(requests.exceptions.Timeout(), id="project timeout"),
        pytest.param(
            requests.exceptions.ChunkedEncodingError(), id="project truncated response"
        ),
    ],
)
@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_unreadable_subgroup_or_project_is_skipped(
    get_org: Mock,
    get_members: Mock,
    get_commits: Mock,
    neo4j_session: neo4j.Session,
    project_failure: requests.exceptions.RequestException,
) -> None:
    # Arrange: top-level group 804 owns subgroups 814 and 815 and projects 824 and 825.
    # The token cannot read subgroup 814, and reading project 824 fails.
    neo4j_session.run(
        """
        OPTIONAL MATCH (stale:GitLabUser{gitlab_id: 806})
        DETACH DELETE stale
        MERGE (org:GitLabOrganization{id: $url + '/groups/804', gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabGroup{id: $url + '/groups/815', gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabProject{id: $url + '/projects/825', gitlab_url: $url})
        """,
        url=TEST_GITLAB_URL,
    )
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}
    get_members.side_effect = [[MEMBER], _http_error(403), [MEMBER]]
    get_commits.side_effect = [
        project_failure,
        [{"author_name": "Member", "committed_date": "2025-01-01T00:00:00Z"}],
    ]

    # Act
    sync_gitlab_users(
        neo4j_session,
        TEST_GITLAB_URL,
        "fake",
        TEST_UPDATE_TAG,
        {"ORGANIZATION_ID": 804, "UPDATE_TAG": TEST_UPDATE_TAG},
        [{"id": 814}, {"id": 815}],
        [{"id": 824}, {"id": 825}],
    )

    # Assert: the sync goes on to the readable subgroup and project.
    assert neo4j_session.run(
        "MATCH (:GitLabUser{gitlab_id: 806})-[:MEMBER_OF]->(g:GitLabGroup) RETURN g.id"
    ).value() == ["https://gitlab.example.com/groups/815"]
    assert neo4j_session.run(
        "MATCH (:GitLabUser{gitlab_id: 806})-[:COMMITTED_TO]->(p:GitLabProject) RETURN p.id"
    ).value() == ["https://gitlab.example.com/projects/825"]


def test_cleanup_drops_the_retired_is_admin_property(neo4j_session):
    # Arrange: an older version stored is_admin, which the group members API never returns,
    # so it was false for every user.
    neo4j_session.run(
        """
        MERGE (org:GitLabOrganization{id: $url + '/groups/805', gitlab_url: $url})
        MERGE (org)-[r:RESOURCE]->(u:GitLabUser{id: $url + '/groups/805/users/807'})
        SET r.lastupdated = $tag, u.lastupdated = $tag, u.is_admin = false
        """,
        url=TEST_GITLAB_URL,
        tag=TEST_UPDATE_TAG,
    )

    # Act
    cleanup_users(
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        f"{TEST_GITLAB_URL}/groups/805",
    )

    # Assert
    assert neo4j_session.run(
        "MATCH (u:GitLabUser{id: $id}) RETURN u.is_admin",
        id=f"{TEST_GITLAB_URL}/groups/805/users/807",
    ).value() == [None]
