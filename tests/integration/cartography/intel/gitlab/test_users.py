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
        org_id=TEST_ORG_ID,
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
        group_id=TEST_GROUP_ID,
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
        project_id=TEST_PROJECT_ID,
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
            "org_id": TEST_ORG_ID,
            "gitlab_url": TEST_GITLAB_URL,
        },
        test_groups,
        test_projects,
        commits_since_days=90,
    )

    # Assert - Check both user nodes exist
    expected_users = {
        (1, "alice", "Alice Smith"),
        (2, "bob", "Bob Jones"),
    }
    assert (
        check_nodes(neo4j_session, "GitLabUser", ["id", "username", "name"])
        == expected_users
    )

    # Assert - Check MEMBER_OF relationship to group
    # Only Alice is in the Platform group, Bob is org-only
    expected_memberships = {
        (
            1,
            TEST_GROUP_ID,
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "GitLabUser",
            "id",
            "GitLabGroup",
            "id",
            "MEMBER_OF",
        )
        == expected_memberships
    )

    assert (
        neo4j_session.run(
            """
        MATCH (u:GitLabUser)-[r:MEMBER_OF]->(target)
        RETURN u.id, target.id, r.role, r.access_level ORDER BY u.id, target.id
    """
        ).values()
        == [
            [1, TEST_GROUP_ID, "maintainer", 40],
            [1, TEST_ORG_ID, "owner", 50],
            [2, TEST_ORG_ID, "guest", 10],
        ]
    )

    # Assert - Check COMMITTED_TO relationship to project
    # Both Alice and Bob have commits
    expected_commits = {
        (
            1,
            TEST_PROJECT_ID,
        ),
        (
            2,
            TEST_PROJECT_ID,
        ),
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
        user_id=1,
        project_id=TEST_PROJECT_ID,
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
        user_id=2,
        project_id=TEST_PROJECT_ID,
    ).single()

    assert bob_result is not None, "Bob's COMMITTED_TO relationship should exist"
    assert bob_result["commit_count"] == 1, "Bob should have 1 commit"
    assert (
        bob_result["first_commit_date"] == "2024-12-03T09:15:00Z"
    ), "Bob's first commit date should match his only commit"
    assert (
        bob_result["last_commit_date"] == "2024-12-03T09:15:00Z"
    ), "Bob's last commit date should match his only commit"


@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_user_shared_by_two_root_groups(
    get_org: Mock, get_members: Mock, get_commits: Mock, neo4j_session: neo4j.Session
) -> None:
    # Arrange: root groups 801 and 802 each own subgroup id + 10 and project id + 20.
    neo4j_session.run(
        """
        UNWIND [801, 802] AS id
        MERGE (org:GitLabOrganization{id: id, gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabGroup{id: id + 10, gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabProject{id: id + 20, gitlab_url: $url})
        """,
        url=TEST_GITLAB_URL,
    )
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}
    get_commits.return_value = [
        {"author_name": "Example User", "committed_date": "2025-01-01T00:00:00Z"}
    ]
    memberships = """
        MATCH (:GitLabUser{id: 800})-[r:MEMBER_OF]->(target)
        RETURN target.id, r.role, r.access_level ORDER BY target.id
    """
    commit_activity = """
        MATCH (:GitLabUser{id: 800})-[:COMMITTED_TO]->(p:GitLabProject)
        RETURN p.id ORDER BY p.id
    """

    def sync(org: int, tag: int, levels: dict[int, int]) -> None:
        get_members.side_effect = lambda _url, _token, group_id: (
            [
                {
                    "id": 800,
                    "username": "shared",
                    "name": "Example User",
                    "access_level": levels[group_id],
                }
            ]
            if group_id in levels
            else []
        )
        params = {"ORGANIZATION_ID": org, "UPDATE_TAG": tag}
        sync_gitlab_users(
            neo4j_session,
            TEST_GITLAB_URL,
            "fake",
            tag,
            params,
            [{"id": org + 10}],
            [{"id": org + 20}],
        )
        cleanup_users(neo4j_session, params, org, TEST_GITLAB_URL)

    # Act
    sync(801, 1, {801: 5, 811: 30})
    sync(802, 2, {802: 50, 812: 50})

    # Assert: each root group keeps its own roles and commit activity after the other syncs.
    assert neo4j_session.run(memberships).values() == [
        [801, "minimal_access", 5],
        [802, "owner", 50],
        [811, "developer", 30],
        [812, "owner", 50],
    ]
    assert neo4j_session.run(commit_activity).value() == [821, 822]

    # Act and assert: leaving 801 removes only 801's memberships and activity.
    sync(801, 3, {})
    assert neo4j_session.run(memberships).values() == [
        [802, "owner", 50],
        [812, "owner", 50],
    ]
    assert neo4j_session.run(commit_activity).value() == [822]

    # Act and assert: leaving the last root group deletes the user.
    sync(802, 4, {})
    assert neo4j_session.run("MATCH (u:GitLabUser{id: 800}) RETURN u").values() == []


def _http_error(status_code: int) -> requests.exceptions.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.exceptions.HTTPError(response=response)


@pytest.mark.parametrize(  # type: ignore[misc]
    "member_errors, commit_error",
    [
        pytest.param({803: _http_error(403)}, None, id="top-level group 403"),
        pytest.param({813: _http_error(401)}, None, id="subgroup 401"),
        pytest.param({}, _http_error(429), id="project 429"),
    ],
)
@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_sync_fails_rather_than_read_unread_data_as_empty(
    get_org: Mock,
    get_members: Mock,
    get_commits: Mock,
    neo4j_session: neo4j.Session,
    member_errors: dict[int, requests.exceptions.HTTPError],
    commit_error: requests.exceptions.HTTPError | None,
) -> None:
    # Arrange: root group 803 owns subgroup 813 and project 823.
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}

    def members(_url: str, _token: str, group_id: int) -> list[dict[str, Any]]:
        if group_id in member_errors:
            raise member_errors[group_id]
        return [{"id": 806, "username": "member", "name": "Member", "access_level": 30}]

    get_members.side_effect = members
    get_commits.return_value = []
    get_commits.side_effect = commit_error

    # Act and assert: reading these as empty would let cleanup delete data the sync never read.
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
