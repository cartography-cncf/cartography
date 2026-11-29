"""Integration tests for GitLab users module."""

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


def _http_error(status_code: int) -> requests.exceptions.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.exceptions.HTTPError(response=response)


@patch("cartography.intel.gitlab.users.get_commits")
@patch("cartography.intel.gitlab.users.get_group_members")
@patch("cartography.intel.gitlab.users.get_organization")
def test_root_memberships_survive_other_roots_and_incomplete_reads(
    get_org: Mock, get_members: Mock, get_commits: Mock, neo4j_session: neo4j.Session
) -> None:
    # Arrange
    roots = [801, 802]
    neo4j_session.run(
        """
        UNWIND $roots AS id
        MERGE (org:GitLabOrganization{id: id, gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabGroup{id: id + 10, gitlab_url: $url})
        MERGE (org)-[:RESOURCE]->(:GitLabProject{id: id + 20, gitlab_url: $url})
        """,
        roots=roots,
        url=TEST_GITLAB_URL,
    )
    get_org.return_value = {"name": "example", "web_url": TEST_ORG_URL}
    member = {"id": 800, "username": "shared", "name": "Example User"}
    other_member = {"id": 805, "username": "other", "name": "Other User"}
    get_commits.return_value = [
        {"author_name": "Example User", "committed_date": "2025-01-01T00:00:00Z"}
    ]
    activity_query = """
        MATCH (:GitLabUser{id: 800})-[:COMMITTED_TO]->(p:GitLabProject)
        RETURN p.id ORDER BY p.id
    """
    subgroup_query = """
        MATCH (:GitLabUser{id: 800})-[r:MEMBER_OF]->(g:GitLabGroup)
        RETURN g.id, r.role ORDER BY g.id
    """
    query = """
        MATCH (:GitLabUser{id: 800})-[r:MEMBER_OF]->(org:GitLabOrganization)
        RETURN org.id, r.role, r.access_level ORDER BY org.id
    """

    def sync(org: int, tag: int) -> None:
        params = {"ORGANIZATION_ID": org, "UPDATE_TAG": tag}
        coverage = sync_gitlab_users(
            neo4j_session,
            TEST_GITLAB_URL,
            "fake",
            tag,
            params,
            [{"id": org + 10}],
            [{"id": org + 20}],
        )
        cleanup_users(neo4j_session, params, org, TEST_GITLAB_URL, coverage)

    # Act
    get_members.side_effect = [
        [{**member, "access_level": 5}],
        [{**member, "access_level": 30}],
        [{**member, "access_level": 50}],
        [{**member, "access_level": 50}],
    ]
    for org in roots:
        sync(org, 1)

    # Assert
    assert neo4j_session.run(query).values() == [
        [801, "minimal_access", 5],
        [802, "owner", 50],
    ]

    assert neo4j_session.run(subgroup_query).values() == [
        [811, "developer"],
        [812, "owner"],
    ]
    assert neo4j_session.run(activity_query).value() == [821, 822]
    # Act and assert: an unreadable root (403) keeps its membership until a complete empty read.
    get_members.side_effect = [_http_error(403), []]
    sync(801, 2)
    assert neo4j_session.run(query).values() == [
        [801, "minimal_access", 5],
        [802, "owner", 50],
    ]
    assert neo4j_session.run(subgroup_query).values() == [[812, "owner"]]
    assert neo4j_session.run(activity_query).value() == [821, 822]
    get_members.side_effect = None
    get_members.return_value = []
    sync(801, 3)
    assert neo4j_session.run(query).values() == [[802, "owner", 50]]
    assert neo4j_session.run(activity_query).value() == [822]
    # An unreadable project (403) keeps its activity and author node even if the
    # author leaves the organization while another member keeps commit reads active.
    get_members.return_value = [{**other_member, "access_level": 30}]
    get_commits.side_effect = _http_error(403)
    sync(802, 4)
    assert neo4j_session.run(query).values() == []
    assert neo4j_session.run(activity_query).value() == [822]
    # Once the project read completes, both the stale commit activity and user are removed.
    get_commits.side_effect = None
    get_commits.return_value = []
    get_members.return_value = []
    sync(802, 5)
    assert neo4j_session.run("MATCH (u:GitLabUser{id: 800}) RETURN u").values() == []

    # Systemic errors (such as 401 auth failure) must propagate rather than be swallowed.
    get_members.side_effect = _http_error(401)
    with pytest.raises(requests.exceptions.HTTPError):
        sync(802, 6)
