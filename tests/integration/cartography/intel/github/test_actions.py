from unittest.mock import patch

import pytest
import requests

import cartography.intel.github.actions
import cartography.intel.github.util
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


def _rest_response(status):
    response = requests.Response()
    response.status_code = status
    response._content = b"{}"
    return response


@pytest.fixture(autouse=True)
def actions_permissions():
    """
    Serves the org's Actions permissions with the status a test sets, and 404 for
    any other path, as GitHub does. Every other read is mocked.
    """
    answer = {"status": 200}

    def fake_get(url, **kwargs):
        if url.endswith("/orgs/simpsoncorp/actions/permissions"):
            return _rest_response(answer["status"])
        return _rest_response(404)

    with patch.object(
        cartography.intel.github.util.requests,
        "get",
        side_effect=fake_get,
    ):
        yield answer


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
@pytest.mark.parametrize(
    "permissions_status",
    [200, 403],
    ids=["permissions-readable", "permissions-forbidden"],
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
    actions_permissions,
    permissions_status,
):
    """
    Test that organization-level secrets are synced correctly, including when the
    credential may not read the organization's Actions permissions.
    """
    # Arrange
    _ensure_repo_exists(neo4j_session)
    actions_permissions["status"] = permissions_status

    # Act
    cartography.intel.github.actions.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - the permissions answer leaves every Actions read in place
    for getter in (
        mock_workflow_content,
        mock_env_variables,
        mock_env_secrets,
        mock_repo_variables,
        mock_repo_secrets,
        mock_repo_environments,
        mock_repo_workflows,
        mock_org_variables,
        mock_org_secrets,
    ):
        getter.assert_called()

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
    actions_permissions,
):
    """Test that repository workflows are synced correctly."""
    # Arrange
    _ensure_repo_exists(neo4j_session)
    mock_workflow_content.return_value = WORKFLOW_CI_CONTENT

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
        neo4j_session, "GitHubWorkflow", ["id", "workflow_id", "name", "state"]
    ) == {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/workflows/12345678",
            12345678,
            "CI",
            "active",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/workflows/12345679",
            12345679,
            "Deploy",
            "active",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/actions/workflows/12345680",
            12345680,
            "Stale Check",
            "disabled_manually",
        ),
    }

    # Assert - Verify HAS_WORKFLOW relationships to repository
    assert check_rels(
        neo4j_session,
        "GitHubWorkflow",
        "workflow_id",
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
        "workflow_id",
        "GitHubOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        (12345678, "https://fake.github.net/simpsoncorp"),
        (12345679, "https://fake.github.net/simpsoncorp"),
        (12345680, "https://fake.github.net/simpsoncorp"),
    }

    # Assert - Verify the actions the workflows use
    assert check_nodes(neo4j_session, "GitHubAction", ["id"]) == {
        ("https://fake.github.net/simpsoncorp:actions/checkout@v4",),
        ("https://fake.github.net/simpsoncorp:actions/setup-node@v4",),
    }

    # Act - a later sync against a server without Actions
    getters = (
        mock_workflow_content,
        mock_env_variables,
        mock_env_secrets,
        mock_repo_variables,
        mock_repo_secrets,
        mock_repo_environments,
        mock_repo_workflows,
        mock_org_variables,
        mock_org_secrets,
    )
    for getter in getters:
        getter.reset_mock()
    actions_permissions["status"] = 404
    workflows = cartography.intel.github.actions.sync(
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG + 1},
        FAKE_API_KEY,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert - nothing else is read, and the earlier sync's Actions data is gone
    assert workflows == []
    for getter in getters:
        getter.assert_not_called()
    for label in (
        "GitHubWorkflow",
        "GitHubEnvironment",
        "GitHubActionsSecret",
        "GitHubActionsVariable",
        "GitHubAction",
    ):
        assert not check_nodes(neo4j_session, label, ["id"])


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
    assert check_nodes(
        neo4j_session, "GitHubEnvironment", ["id", "environment_id", "name"]
    ) == {
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/987654321",
            987654321,
            "production",
        ),
        (
            "https://fake.github.net/simpsoncorp/sample_repo/environments/987654322",
            987654322,
            "staging",
        ),
    }

    # Assert - Verify HAS_ENVIRONMENT relationships to repository
    assert check_rels(
        neo4j_session,
        "GitHubEnvironment",
        "environment_id",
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
        "environment_id",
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
        "environment_id",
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
        "environment_id",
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
        "MATCH (w:GitHubWorkflow {workflow_id: 12345678}) RETURN w",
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
    # Action IDs are {org_url}:{raw_uses}, so the same action across workflows is merged.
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
            "workflow_id",
            "GitHubActionsSecret",
            "id",
            "REFERENCES_SECRET",
        )
        == expected_secret_rels
    )


def test_each_github_host_holds_its_own_actions_nodes(neo4j_session):
    # Arrange: github.com and a GitHub Enterprise Server each hold an organization
    # with the same login, and each host numbers its workflows and environments
    # independently, so both report the same IDs.
    dotcom_api, dotcom_org = (
        "https://api.github.com/graphql",
        "https://github.com/simpsoncorp",
    )
    ghes_api, ghes_org = (
        "https://ghe.example.com/api/graphql",
        "https://ghe.example.com/simpsoncorp",
    )
    query = """
        MATCH (org:GitHubOrganization)-[:RESOURCE]->(w:GitHubWorkflow {path: '.github/workflows/ci.yml'})
        WHERE org.id IN $org_urls
        MATCH (org)-[:RESOURCE]->(e:GitHubEnvironment {name: 'production'})
            -[:HAS_SECRET]->(:GitHubActionsSecret)<-[:RESOURCE]-(org)
        MATCH (w)-[:USES_ACTION]->(a:GitHubAction {full_name: 'actions/checkout', version: 'v4'})
            <-[:RESOURCE]-(org)
        RETURN org.id, w.id, w.state, e.id, a.id ORDER BY org.id
    """
    for org_url in (dotcom_org, ghes_org):
        neo4j_session.run(
            """
            MERGE (org:GitHubOrganization {id: $org_url})
            MERGE (repo:GitHubRepository {id: $org_url + '/sample_repo'})
            SET repo.name = 'sample_repo'
            MERGE (repo)-[:OWNER]->(org)
            """,
            org_url=org_url,
        )

    def sync(api_url, workflows, environments, tag):
        with patch.multiple(
            cartography.intel.github.actions,
            get_org_secrets=lambda *_: [],
            get_org_variables=lambda *_: [],
            get_repo_workflows=lambda *_: workflows,
            get_repo_environments=lambda *_: environments,
            get_repo_secrets=lambda *_: [],
            get_repo_variables=lambda *_: [],
            get_env_secrets=lambda *_: GET_ENV_SECRETS_PRODUCTION,
            get_env_variables=lambda *_: [],
            get_workflow_content=lambda *_: WORKFLOW_CI_CONTENT,
        ):
            cartography.intel.github.actions.sync(
                neo4j_session,
                {"UPDATE_TAG": tag},
                FAKE_API_KEY,
                api_url,
                TEST_ORGANIZATION,
            )

    ci, production = GET_REPO_WORKFLOWS[0], GET_REPO_ENVIRONMENTS[0]

    def expected_row(org_url, state):
        repo_url = f"{org_url}/sample_repo"
        return [
            org_url,
            f"{repo_url}/actions/workflows/{ci['id']}",
            state,
            f"{repo_url}/environments/{production['id']}",
            f"{org_url}:actions/checkout@v4",
        ]

    # Act: each host syncs on its own, with its own update tag.
    sync(dotcom_api, [ci], [production], 1)
    sync(ghes_api, [{**ci, "state": "disabled_manually"}], [production], 2)

    # Assert: each host holds its own nodes with its own values.
    assert neo4j_session.run(query, org_urls=[dotcom_org, ghes_org]).values() == [
        expected_row(ghes_org, "disabled_manually"),
        expected_row(dotcom_org, "active"),
    ]

    # Act and assert: dropping them from one host deletes only that host's nodes.
    sync(dotcom_api, [], [], 3)
    assert neo4j_session.run(query, org_urls=[dotcom_org, ghes_org]).values() == [
        expected_row(ghes_org, "disabled_manually"),
    ]
    owned_labels = """
        MATCH (:GitHubOrganization {id: $org_url})-[:RESOURCE]->(n)
        UNWIND labels(n) AS label
        WITH label
        WHERE label IN ['GitHubWorkflow', 'GitHubEnvironment', 'GitHubAction', 'GitHubActionsSecret']
        RETURN DISTINCT label ORDER BY label
    """
    assert neo4j_session.run(owned_labels, org_url=dotcom_org).value() == []
    assert neo4j_session.run(owned_labels, org_url=ghes_org).value() == [
        "GitHubAction",
        "GitHubActionsSecret",
        "GitHubEnvironment",
        "GitHubWorkflow",
    ]
