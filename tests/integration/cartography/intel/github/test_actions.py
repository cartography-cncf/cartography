import json
from unittest.mock import patch

import pytest
import requests

import cartography.intel.github.actions
import cartography.intel.github.util
from cartography.intel.github.actions import get_repo_workflows
from tests.data.github.actions import GET_ENV_SECRETS_PRODUCTION
from tests.data.github.actions import GET_ENV_SECRETS_STAGING
from tests.data.github.actions import GET_ENV_VARIABLES_PRODUCTION
from tests.data.github.actions import GET_ENV_VARIABLES_STAGING
from tests.data.github.actions import GET_ORG_SECRETS
from tests.data.github.actions import GET_ORG_VARIABLES
from tests.data.github.actions import GET_REPO_ENVIRONMENTS
from tests.data.github.actions import GET_REPO_SECRETS
from tests.data.github.actions import GET_REPO_VARIABLES
from tests.data.github.actions import GET_REPO_WORKFLOWS
from tests.data.github.workflow_content import WORKFLOW_CI_CONTENT
from tests.data.github.workflow_content import WORKFLOW_COMPOUND_SECRETS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_JOB_PARAMS = {"UPDATE_TAG": TEST_UPDATE_TAG}
TEST_GITHUB_URL = "https://fake.github.net/graphql/"
TEST_ORGANIZATION = "simpsoncorp"
FAKE_API_KEY = "asdf"


def _ensure_repo_exists(neo4j_session):
    """Ensure the GitHubOrganization and GitHubRepository nodes exist for sync tests."""
    neo4j_session.run(
        """
        MERGE (org:GitHubOrganization{id: "https://fake.github.net/simpsoncorp"})
        SET org.username = "simpsoncorp"

        MERGE (repo:GitHubRepository{id: "https://fake.github.net/simpsoncorp/sample_repo"})
        SET repo.name = "sample_repo"

        MERGE (repo)-[:OWNER]->(org)
        """,
    )


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_org_secrets(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that organization-level secrets are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify org-level secrets were created with correct properties
    assert check_nodes(
        neo4j_session, "GitHubActionsSecret", ["id", "name", "level", "visibility"]
    ) == {
        (
            "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
            "NPM_TOKEN",
            "organization",
            "all",
        ),
        (
            "https://fake.github.net/simpsoncorp/actions/secrets/AWS_ACCESS_KEY_ID",
            "AWS_ACCESS_KEY_ID",
            "organization",
            "private",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DEPLOY_KEY",
            "DEPLOY_KEY",
            "repository",
            None,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
            "DATABASE_URL",
            "repository",
            None,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/production/secrets/PROD_API_KEY",
            "PROD_API_KEY",
            "environment",
            None,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/secrets/STAGING_API_KEY",
            "STAGING_API_KEY",
            "environment",
            None,
        ),
    }

    # Assert - Verify org secrets RESOURCE relationship to organization
    org_secret_rels = check_rels(
        neo4j_session,
        "GitHubActionsSecret",
        "id",
        "GitHubOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    )
    assert {
        (
            "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
            "https://fake.github.net/simpsoncorp",
        ),
        (
            "https://fake.github.net/simpsoncorp/actions/secrets/AWS_ACCESS_KEY_ID",
            "https://fake.github.net/simpsoncorp",
        ),
    }.issubset(org_secret_rels)


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_org_variables(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that organization-level variables are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify org-level variables were created
    expected_org_variables = {
        (
            "https://fake.github.net/simpsoncorp/actions/variables/NODE_VERSION",
            "NODE_VERSION",
            "18",
            "organization",
        ),
        (
            "https://fake.github.net/simpsoncorp/actions/variables/DEPLOY_ENV",
            "DEPLOY_ENV",
            "production",
            "organization",
        ),
    }
    actual_variables = check_nodes(
        neo4j_session, "GitHubActionsVariable", ["id", "name", "value", "level"]
    )
    assert expected_org_variables.issubset(actual_variables)


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_workflows(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
    request,
):
    """Test that repository workflows are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify workflow nodes were created
    assert check_nodes(
        neo4j_session, "GitHubWorkflow", ["id", "name", "path", "state"]
    ) == {
        (12345678, "CI", ".github/workflows/ci.yml", "active"),
        (12345679, "Deploy", ".github/workflows/deploy.yml", "active"),
        (12345680, "Stale Check", ".github/workflows/stale.yml", "disabled_manually"),
    }

    # Assert - Verify HAS_WORKFLOW relationships to repository
    assert check_rels(
        neo4j_session,
        "GitHubWorkflow",
        "id",
        "GitHubRepository",
        "id",
        "HAS_WORKFLOW",
        rel_direction_right=False,
    ) == {
        (12345678, "https://fake.github.net/simpsoncorp/sample_repo"),
        (12345679, "https://fake.github.net/simpsoncorp/sample_repo"),
        (12345680, "https://fake.github.net/simpsoncorp/sample_repo"),
    }

    # Assert - Verify RESOURCE relationships to organization
    assert check_rels(
        neo4j_session,
        "GitHubWorkflow",
        "id",
        "GitHubOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        (12345678, "https://fake.github.net/simpsoncorp"),
        (12345679, "https://fake.github.net/simpsoncorp"),
        (12345680, "https://fake.github.net/simpsoncorp"),
    }

    # Arrange - a later sync where sample_repo's workflows endpoint answers 500
    # on every request, while a second repo reads fine.
    neo4j_session.run(
        """
        MATCH (org:GitHubOrganization {id: "https://fake.github.net/simpsoncorp"})
        MERGE (repo:GitHubRepository {id: "https://fake.github.net/simpsoncorp/service_repo"})
        SET repo.name = "service_repo"
        MERGE (repo)-[:OWNER]->(org)
        """,
    )
    # Later tests in this module expect sample_repo to be the only repo.
    request.addfinalizer(
        lambda: neo4j_session.run(
            """
            MATCH (repo:GitHubRepository {id: "https://fake.github.net/simpsoncorp/service_repo"})
            DETACH DELETE repo
            """,
        ),
    )
    build_workflow = {
        "id": 22345678,
        "name": "Build",
        "path": ".github/workflows/build.yml",
        "state": "active",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-06-15T10:30:00Z",
        "html_url": "https://github.com/simpsoncorp/service_repo/blob/main/.github/workflows/build.yml",
    }
    failing_requests = []

    def fake_rest_get(url, **kwargs):
        response = requests.Response()
        response.url = url
        if url.endswith("/repos/simpsoncorp/sample_repo/actions/workflows"):
            failing_requests.append(url)
            response.status_code = 500
            response._content = b""
        else:
            response.status_code = 200
            response._content = json.dumps({"workflows": [build_workflow]}).encode()
        return response

    mock_repo_workflows.side_effect = get_repo_workflows

    # Act
    with (
        patch.object(cartography.intel.github.util, "handle_rest_rate_limit_sleep"),
        patch.object(cartography.intel.github.util.time, "sleep"),
        patch.object(
            cartography.intel.github.util.requests,
            "get",
            side_effect=fake_rest_get,
        ),
    ):
        cartography.intel.github.actions.sync(
            neo4j_session,
            {"UPDATE_TAG": TEST_UPDATE_TAG + 1},
            FAKE_API_KEY,
            TEST_GITHUB_URL,
            TEST_ORGANIZATION,
        )

    # Assert - the failing endpoint was retried, the other repo's workflow loaded,
    # and cleanup kept the workflows an earlier sync loaded for sample_repo.
    assert len(failing_requests) > 1
    assert check_rels(
        neo4j_session,
        "GitHubWorkflow",
        "id",
        "GitHubRepository",
        "id",
        "HAS_WORKFLOW",
        rel_direction_right=False,
    ) == {
        (12345678, "https://fake.github.net/simpsoncorp/sample_repo"),
        (12345679, "https://fake.github.net/simpsoncorp/sample_repo"),
        (12345680, "https://fake.github.net/simpsoncorp/sample_repo"),
        (22345678, "https://fake.github.net/simpsoncorp/service_repo"),
    }


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_environments(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that repository environments are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify environment nodes were created
    assert check_nodes(neo4j_session, "GitHubEnvironment", ["id", "name"]) == {
        (987654321, "production"),
        (987654322, "staging"),
    }

    # Assert - Verify HAS_ENVIRONMENT relationships to repository
    assert check_rels(
        neo4j_session,
        "GitHubEnvironment",
        "id",
        "GitHubRepository",
        "id",
        "HAS_ENVIRONMENT",
        rel_direction_right=False,
    ) == {
        (987654321, "https://fake.github.net/simpsoncorp/sample_repo"),
        (987654322, "https://fake.github.net/simpsoncorp/sample_repo"),
    }

    # Assert - Verify RESOURCE relationships to organization
    assert check_rels(
        neo4j_session,
        "GitHubEnvironment",
        "id",
        "GitHubOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        (987654321, "https://fake.github.net/simpsoncorp"),
        (987654322, "https://fake.github.net/simpsoncorp"),
    }


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_repo_secrets(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that repository-level secrets are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify repo-level secrets were created
    expected_repo_secrets = {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DEPLOY_KEY",
            "DEPLOY_KEY",
            "repository",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
            "DATABASE_URL",
            "repository",
        ),
    }
    actual_secrets = check_nodes(
        neo4j_session, "GitHubActionsSecret", ["id", "name", "level"]
    )
    assert expected_repo_secrets.issubset(actual_secrets)

    # Assert - Verify HAS_SECRET relationships to repository
    assert check_rels(
        neo4j_session,
        "GitHubActionsSecret",
        "id",
        "GitHubRepository",
        "id",
        "HAS_SECRET",
        rel_direction_right=False,
    ) == {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DEPLOY_KEY",
            "https://fake.github.net/simpsoncorp/sample_repo",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
            "https://fake.github.net/simpsoncorp/sample_repo",
        ),
    }

    # Act - a later sync where the listing is unavailable keeps the known secrets
    mock_repo_secrets.return_value = None
    cartography.intel.github.actions.sync(
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG + 1},
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    assert expected_repo_secrets.issubset(
        check_nodes(neo4j_session, "GitHubActionsSecret", ["id", "name", "level"])
    )


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_repo_variables(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that repository-level variables are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify repo-level variables were created
    expected_repo_variables = {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/variables/LOG_LEVEL",
            "LOG_LEVEL",
            "info",
            "repository",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/variables/MAX_RETRIES",
            "MAX_RETRIES",
            "3",
            "repository",
        ),
    }
    actual_variables = check_nodes(
        neo4j_session, "GitHubActionsVariable", ["id", "name", "value", "level"]
    )
    assert expected_repo_variables.issubset(actual_variables)


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_env_secrets(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that environment-level secrets are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify environment-level secrets were created
    expected_env_secrets = {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/production/secrets/PROD_API_KEY",
            "PROD_API_KEY",
            "environment",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/secrets/STAGING_API_KEY",
            "STAGING_API_KEY",
            "environment",
        ),
    }
    actual_secrets = check_nodes(
        neo4j_session, "GitHubActionsSecret", ["id", "name", "level"]
    )
    assert expected_env_secrets.issubset(actual_secrets)

    # Assert - Verify HAS_SECRET relationships to environments
    assert check_rels(
        neo4j_session,
        "GitHubActionsSecret",
        "id",
        "GitHubEnvironment",
        "id",
        "HAS_SECRET",
        rel_direction_right=False,
    ) == {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/production/secrets/PROD_API_KEY",
            987654321,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/secrets/STAGING_API_KEY",
            987654322,
        ),
    }


@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=None,
)
def test_sync_github_actions_env_variables(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
):
    """Test that environment-level variables are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify environment-level variables were created
    expected_env_variables = {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/production/variables/API_URL",
            "API_URL",
            "https://api.production.example.com",
            "environment",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/variables/API_URL",
            "API_URL",
            "https://api.staging.example.com",
            "environment",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/variables/DEBUG_MODE",
            "DEBUG_MODE",
            "true",
            "environment",
        ),
    }
    actual_variables = check_nodes(
        neo4j_session, "GitHubActionsVariable", ["id", "name", "value", "level"]
    )
    assert expected_env_variables.issubset(actual_variables)

    # Assert - Verify HAS_VARIABLE relationships to environments
    assert check_rels(
        neo4j_session,
        "GitHubActionsVariable",
        "id",
        "GitHubEnvironment",
        "id",
        "HAS_VARIABLE",
        rel_direction_right=False,
    ) == {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/production/variables/API_URL",
            987654321,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/variables/API_URL",
            987654322,
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/staging/variables/DEBUG_MODE",
            987654322,
        ),
    }


@pytest.mark.parametrize(
    "workflow_content,expected_secret_rels",
    [
        (
            WORKFLOW_CI_CONTENT,
            {
                (
                    12345678,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345678,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
                (
                    12345679,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345679,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
                (
                    12345680,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345680,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
            },
        ),
        (
            WORKFLOW_COMPOUND_SECRETS,
            {
                (
                    12345678,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345678,
                    "https://fake.github.net/simpsoncorp/actions/secrets/AWS_ACCESS_KEY_ID",
                ),
                (
                    12345678,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
                (
                    12345679,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345679,
                    "https://fake.github.net/simpsoncorp/actions/secrets/AWS_ACCESS_KEY_ID",
                ),
                (
                    12345679,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
                (
                    12345680,
                    "https://fake.github.net/simpsoncorp/actions/secrets/NPM_TOKEN",
                ),
                (
                    12345680,
                    "https://fake.github.net/simpsoncorp/actions/secrets/AWS_ACCESS_KEY_ID",
                ),
                (
                    12345680,
                    "https://fake.github.net/simpsoncorp/sample_repo/actions/secrets/DATABASE_URL",
                ),
            },
        ),
    ],
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_secrets",
    return_value=GET_ORG_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_org_variables",
    return_value=GET_ORG_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_workflows",
    return_value=GET_REPO_WORKFLOWS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_environments",
    return_value=GET_REPO_ENVIRONMENTS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_secrets",
    return_value=GET_REPO_SECRETS,
)
@patch.object(
    cartography.intel.github.actions,
    "get_repo_variables",
    return_value=GET_REPO_VARIABLES,
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_secrets",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_SECRETS_PRODUCTION
        if args[4] == "production"
        else GET_ENV_SECRETS_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_env_variables",
    side_effect=lambda *args, **kwargs: (
        GET_ENV_VARIABLES_PRODUCTION
        if args[4] == "production"
        else GET_ENV_VARIABLES_STAGING
    ),
)
@patch.object(
    cartography.intel.github.actions,
    "get_workflow_content",
    return_value=WORKFLOW_CI_CONTENT,
)
def test_sync_github_actions_workflow_parsing(
    mock_workflow_content,
    mock_env_variables,
    mock_env_secrets,
    mock_repo_variables,
    mock_repo_secrets,
    mock_repo_environments,
    mock_repo_workflows,
    mock_org_variables,
    mock_org_secrets,
    neo4j_session,
    workflow_content,
    expected_secret_rels,
):
    """Test that workflow YAML parsing extracts actions, secrets, and permissions."""
    # Arrange
    _ensure_repo_exists(neo4j_session)
    mock_workflow_content.return_value = workflow_content

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - Verify workflows have parsed fields
    workflow = neo4j_session.run(
        "MATCH (w:GitHubWorkflow {id: 12345678}) RETURN w",
    ).single()["w"]
    assert workflow["permissions_contents"] == "read"
    assert workflow["permissions_pull_requests"] == "write"
    assert workflow["job_count"] == 2
    assert "push" in workflow["trigger_events"]

    # Assert - Verify GitHubAction nodes were created from parsed workflow content
    action_nodes = neo4j_session.run(
        "MATCH (a:GitHubAction) RETURN count(a) as count",
    ).single()["count"]
    # WORKFLOW_CI_CONTENT has 2 unique actions (checkout@v4 and setup-node@v4).
    # Action IDs are {org}:{raw_uses}, so the same action across workflows is merged.
    assert action_nodes == 2

    # Assert - Verify USES_ACTION relationships were created
    uses_action_rels = neo4j_session.run(
        "MATCH (:GitHubWorkflow)-[r:USES_ACTION]->(:GitHubAction) RETURN count(r) as count",
    ).single()["count"]
    assert uses_action_rels >= 2

    # Assert: exact targets distinguish detected references from quoted literals.
    assert (
        check_rels(
            neo4j_session,
            "GitHubWorkflow",
            "id",
            "GitHubActionsSecret",
            "id",
            "REFERENCES_SECRET",
        )
        == expected_secret_rels
    )
