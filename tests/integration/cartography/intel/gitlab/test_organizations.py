"""Integration tests for GitLab organizations module."""

from unittest.mock import Mock
from unittest.mock import patch

import cartography.intel.gitlab.organizations
from cartography.intel.gitlab.organizations import cleanup_organizations
from cartography.intel.gitlab.organizations import load_organizations
from cartography.intel.gitlab.organizations import sync_gitlab_organizations
from cartography.intel.gitlab.projects import cleanup_projects
from tests.data.gitlab.organizations import GET_GITLAB_ORGANIZATION_RESPONSE
from tests.data.gitlab.organizations import TRANSFORMED_ORGANIZATION
from tests.integration.util import check_nodes

TEST_UPDATE_TAG = 123456789
TEST_GITLAB_URL = "https://gitlab.example.com"
TEST_ORG_ID = "https://gitlab.example.com/groups/100"


def test_load_gitlab_organization_nodes(neo4j_session):
    """Test that GitLab organization is loaded correctly into Neo4j."""
    # Act
    load_organizations(
        neo4j_session,
        [TRANSFORMED_ORGANIZATION],
        TEST_UPDATE_TAG,
    )

    # Assert - Check that organization node exists
    expected_nodes = {
        (TEST_ORG_ID, "MyOrg"),
    }
    assert (
        check_nodes(neo4j_session, "GitLabOrganization", ["id", "name"])
        == expected_nodes
    )


def test_load_gitlab_organization_properties(neo4j_session):
    """Test that organization properties are loaded correctly."""
    # Act
    load_organizations(
        neo4j_session,
        [TRANSFORMED_ORGANIZATION],
        TEST_UPDATE_TAG,
    )

    # Assert - Check all properties
    expected_nodes = {
        (
            TEST_ORG_ID,
            "MyOrg",
            "myorg",
            "myorg",
            "private",
            "https://gitlab.example.com",
        ),
    }
    assert (
        check_nodes(
            neo4j_session,
            "GitLabOrganization",
            ["id", "name", "path", "full_path", "visibility", "gitlab_url"],
        )
        == expected_nodes
    )


def test_cleanup_gitlab_organizations(neo4j_session):
    """
    Test that cleanup_organizations runs without error.

    Note: GitLabOrganization is not a sub resource, so cleanup
    currently doesn't delete stale nodes. This test verifies the function
    executes cleanly without errors.
    """
    # Arrange - Load an organization
    load_organizations(
        neo4j_session,
        [TRANSFORMED_ORGANIZATION],
        TEST_UPDATE_TAG,
    )

    # Verify organization exists
    assert check_nodes(neo4j_session, "GitLabOrganization", ["id"]) == {
        (TEST_ORG_ID,),
    }

    # Act - Run cleanup with a different UPDATE_TAG (simulating stale data)
    common_job_parameters = {"UPDATE_TAG": TEST_UPDATE_TAG + 1}
    cleanup_organizations(neo4j_session, common_job_parameters, TEST_GITLAB_URL)

    # Assert - Organization still exists (no cleanup logic for top-level orgs)
    # This documents current behavior: orgs are not auto-cleaned as they have
    # no sub_resource_relationship to scope cleanup
    assert check_nodes(neo4j_session, "GitLabOrganization", ["id"]) == {
        (TEST_ORG_ID,),
    }


@patch.object(
    cartography.intel.gitlab.organizations,
    "get_single",
    return_value=GET_GITLAB_ORGANIZATION_RESPONSE,
)
def test_sync_moves_an_organization_off_its_numeric_id(
    _get_single: Mock, neo4j_session
):
    # Arrange: a graph written when organization IDs were numeric, with a second
    # instance that uses the same group ID. The old sync was configured with a
    # trailing slash on the instance URL, and the new one without.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        """
        CREATE (org:GitLabOrganization {id: 100, gitlab_url: $url, lastupdated: 1})
        CREATE (other:GitLabOrganization {
            id: 100, gitlab_url: 'https://gitlab.example.org', lastupdated: 1
        })
        CREATE (org)-[:RESOURCE]->(p:GitLabProject {
            id: 123, gitlab_url: $url, lastupdated: 1
        })
        CREATE (:Image {id: 'sha256:image'})-[:PACKAGED_FROM {
            _sub_resource_label: 'GitLabOrganization', _sub_resource_id: 100
        }]->(p)
        """,
        url=f"{TEST_GITLAB_URL}/",
    )
    common_job_parameters = {"UPDATE_TAG": 2, "ORGANIZATION_ID": 100}

    # Act
    sync_gitlab_organizations(
        neo4j_session, TEST_GITLAB_URL, "token", 2, common_job_parameters
    )

    # Assert: the organization keeps its node and its links under the new ID, and the
    # other instance's organization is left alone.
    assert check_nodes(neo4j_session, "GitLabOrganization", ["id", "gitlab_url"]) == {
        (TEST_ORG_ID, TEST_GITLAB_URL),
        (100, "https://gitlab.example.org"),
    }
    assert neo4j_session.run(
        "MATCH ()-[r:PACKAGED_FROM]->() RETURN r._sub_resource_id"
    ).value() == [TEST_ORG_ID]

    # Act and assert: the scoped cleanup deletes the project left under its old ID.
    cleanup_projects(neo4j_session, common_job_parameters, TEST_ORG_ID)
    assert check_nodes(neo4j_session, "GitLabProject", ["id"]) == set()
