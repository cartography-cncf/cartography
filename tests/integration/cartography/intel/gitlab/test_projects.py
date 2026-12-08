"""Integration tests for GitLab projects module."""

import json
from unittest.mock import AsyncMock
from unittest.mock import Mock
from unittest.mock import patch

import cartography.intel.gitlab.projects
from cartography.intel.gitlab.organizations import load_organizations
from cartography.intel.gitlab.organizations import transform_organizations
from cartography.intel.gitlab.projects import cleanup_projects
from cartography.intel.gitlab.projects import load_projects
from cartography.intel.gitlab.projects import sync_gitlab_projects
from tests.data.gitlab.projects import TEST_GITLAB_URL
from tests.data.gitlab.projects import TEST_ORG_NODE_ID
from tests.data.gitlab.projects import TRANSFORMED_PROJECTS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_URL = "https://gitlab.example.com/myorg"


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


def _create_test_groups(neo4j_session):
    """Create test GitLabGroup nodes for nested groups."""
    groups = [
        {
            "id": "https://gitlab.example.com/groups/20",
            "name": "Platform",
        },
        {
            "id": "https://gitlab.example.com/groups/30",
            "name": "Apps",
        },
    ]
    for group in groups:
        neo4j_session.run(
            """
            MERGE (g:GitLabGroup{id: $id})
            ON CREATE SET g.firstseen = timestamp()
            SET g.lastupdated = $update_tag,
                g.name = $name,
                g.gitlab_url = $gitlab_url
            """,
            id=group["id"],
            name=group["name"],
            gitlab_url=TEST_GITLAB_URL,
            update_tag=TEST_UPDATE_TAG,
        )


def test_load_gitlab_projects_nodes(neo4j_session):
    """Test that GitLab projects are loaded correctly into Neo4j."""
    # Arrange
    _create_test_organization(neo4j_session)

    # Act
    load_projects(
        neo4j_session,
        TRANSFORMED_PROJECTS,
        TEST_ORG_NODE_ID,
        TEST_UPDATE_TAG,
    )

    # Assert - Check that project nodes exist
    expected_nodes = {
        ("https://gitlab.example.com/projects/123", "awesome-project"),
        ("https://gitlab.example.com/projects/456", "backend-service"),
        ("https://gitlab.example.com/projects/789", "frontend-app"),
    }
    assert check_nodes(neo4j_session, "GitLabProject", ["id", "name"]) == expected_nodes


def test_load_gitlab_projects_to_organization_relationships(neo4j_session):
    """Test that RESOURCE relationships to organization are created."""
    # Arrange
    _create_test_organization(neo4j_session)

    # Act
    load_projects(
        neo4j_session,
        TRANSFORMED_PROJECTS,
        TEST_ORG_NODE_ID,
        TEST_UPDATE_TAG,
    )

    # Assert - Check RESOURCE relationships from Organization to Project
    expected = {
        (TEST_ORG_NODE_ID, "https://gitlab.example.com/projects/123"),
        (TEST_ORG_NODE_ID, "https://gitlab.example.com/projects/456"),
        (TEST_ORG_NODE_ID, "https://gitlab.example.com/projects/789"),
    }
    assert (
        check_rels(
            neo4j_session,
            "GitLabOrganization",
            "id",
            "GitLabProject",
            "id",
            "RESOURCE",
        )
        == expected
    )


def test_load_gitlab_projects_to_group_relationships(neo4j_session):
    """Test that CAN_ACCESS relationships to nested groups are created."""
    # Arrange
    _create_test_organization(neo4j_session)
    _create_test_groups(neo4j_session)

    # Act
    load_projects(
        neo4j_session,
        TRANSFORMED_PROJECTS,
        TEST_ORG_NODE_ID,
        TEST_UPDATE_TAG,
    )

    # Assert - Check CAN_ACCESS relationships from Group to Project
    # Only projects in nested groups should have this relationship
    expected = {
        (
            "https://gitlab.example.com/groups/20",
            "https://gitlab.example.com/projects/456",
        ),
        (
            "https://gitlab.example.com/groups/30",
            "https://gitlab.example.com/projects/789",
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "GitLabGroup",
            "id",
            "GitLabProject",
            "id",
            "CAN_ACCESS",
        )
        == expected
    )


def test_load_gitlab_projects_properties(neo4j_session):
    """Test that project properties are loaded correctly."""
    # Arrange
    _create_test_organization(neo4j_session)

    # Act
    load_projects(
        neo4j_session,
        TRANSFORMED_PROJECTS,
        TEST_ORG_NODE_ID,
        TEST_UPDATE_TAG,
    )

    # Assert - Check that all project properties are loaded correctly
    expected_nodes = {
        (
            "https://gitlab.example.com/projects/123",
            "awesome-project",
            "private",
            "main",
            False,
        ),
        (
            "https://gitlab.example.com/projects/456",
            "backend-service",
            "internal",
            "master",
            False,
        ),
        (
            "https://gitlab.example.com/projects/789",
            "frontend-app",
            "public",
            "main",
            False,
        ),
    }
    assert (
        check_nodes(
            neo4j_session,
            "GitLabProject",
            ["id", "name", "visibility", "default_branch", "archived"],
        )
        == expected_nodes
    )


def test_load_gitlab_projects_languages_property(neo4j_session):
    """Test that languages property is stored as JSON on projects."""
    # Arrange
    _create_test_organization(neo4j_session)

    # Act
    load_projects(
        neo4j_session,
        TRANSFORMED_PROJECTS,
        TEST_ORG_NODE_ID,
        TEST_UPDATE_TAG,
    )

    # Assert - Check that languages property is stored correctly
    result = neo4j_session.run(
        """
        MATCH (p:GitLabProject)
        WHERE p.gitlab_id = 123
        RETURN p.languages as languages
        """,
    )
    record = result.single()
    languages = json.loads(record["languages"])
    assert languages == {"Python": 65.5, "JavaScript": 34.5}

    # Check another project
    result = neo4j_session.run(
        """
        MATCH (p:GitLabProject)
        WHERE p.gitlab_id = 456
        RETURN p.languages as languages
        """,
    )
    record = result.single()
    languages = json.loads(record["languages"])
    assert languages == {"Go": 85.0, "Shell": 15.0}


@patch.object(
    cartography.intel.gitlab.projects,
    "_fetch_all_languages",
    new_callable=AsyncMock,
    return_value={},
)
@patch.object(cartography.intel.gitlab.projects, "get_projects")
@patch.object(cartography.intel.gitlab.projects, "get_organization")
def test_each_instance_holds_its_own_project_node(
    get_organization: Mock,
    get_projects: Mock,
    _fetch_all_languages: AsyncMock,
    neo4j_session,
):
    # Arrange: two GitLab instances each number a top-level group 10 and a project 123.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    query = """
        MATCH (p:GitLabProject)
        OPTIONAL MATCH (org:GitLabOrganization)-[:RESOURCE]->(p)
        RETURN p.id, org.id, p.name ORDER BY p.id, org.id
    """

    def sync(gitlab_url, project_names, tag):
        org = {"id": 10, "name": "myorg", "web_url": f"{gitlab_url}/myorg"}
        get_organization.return_value = org
        get_projects.return_value = [
            {
                "id": 123,
                "name": name,
                "web_url": f"{gitlab_url}/myorg/{name}",
                "namespace": {"id": 10, "kind": "group", "web_url": org["web_url"]},
            }
            for name in project_names
        ]
        load_organizations(
            neo4j_session, transform_organizations([org], gitlab_url), tag
        )
        sync_gitlab_projects(
            neo4j_session,
            gitlab_url,
            "token",
            tag,
            {"UPDATE_TAG": tag, "ORGANIZATION_ID": 10},
        )

    # Act: each instance syncs on its own, with its own update tag.
    sync("https://gitlab.example.com", ["api"], 1)
    sync("https://gitlab.example.org", ["web"], 2)

    # Assert: each instance holds its own project node with its own values.
    assert neo4j_session.run(query).values() == [
        [
            "https://gitlab.example.com/projects/123",
            "https://gitlab.example.com/groups/10",
            "api",
        ],
        [
            "https://gitlab.example.org/projects/123",
            "https://gitlab.example.org/groups/10",
            "web",
        ],
    ]

    # Act and assert: when the project leaves one instance, the cleanup deletes only that
    # instance's node.
    sync("https://gitlab.example.com", [], 3)
    cleanup_projects(
        neo4j_session, {"UPDATE_TAG": 3}, "https://gitlab.example.com/groups/10"
    )
    assert neo4j_session.run(query).values() == [
        [
            "https://gitlab.example.org/projects/123",
            "https://gitlab.example.org/groups/10",
            "web",
        ],
    ]
