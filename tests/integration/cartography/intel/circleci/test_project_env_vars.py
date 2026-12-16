from unittest.mock import patch

import requests

import cartography.intel.circleci.organizations
import cartography.intel.circleci.project_env_vars
import cartography.intel.circleci.projects
import tests.data.circleci.project_env_vars
from tests.integration.cartography.intel.circleci.test_organizations import (
    _ensure_local_neo4j_has_test_orgs,
)
from tests.integration.cartography.intel.circleci.test_projects import (
    _ensure_local_neo4j_has_test_projects,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_BASE_URL = "https://circleci.fake/api/v2"
TEST_PROJECT_ID = "proj-1"
TEST_PROJECT_SLUG = "gh/acme/web"


@patch.object(
    cartography.intel.circleci.project_env_vars,
    "get",
    return_value=tests.data.circleci.project_env_vars.CIRCLECI_PROJECT_ENV_VARS,
)
def test_load_circleci_project_env_vars(mock_api, neo4j_session):
    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": TEST_BASE_URL,
        "PROJECT_ID": TEST_PROJECT_ID,
    }
    _ensure_local_neo4j_has_test_orgs(neo4j_session)
    _ensure_local_neo4j_has_test_projects(neo4j_session)

    # Act
    cartography.intel.circleci.project_env_vars.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        TEST_PROJECT_SLUG,
    )

    # Assert env vars exist with their masked value (real secret never exposed)
    assert check_nodes(
        neo4j_session, "CircleCIProjectEnvVar", ["id", "name", "value"]
    ) == {
        ("proj-1/DATABASE_URL", "DATABASE_URL", "xxxx1234"),
        ("proj-1/SENTRY_DSN", "SENTRY_DSN", "xxxxabcd"),
    }

    # Assert (Project)-[:RESOURCE]->(EnvVar)
    assert check_rels(
        neo4j_session,
        "CircleCIProjectEnvVar",
        "id",
        "CircleCIProject",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("proj-1/DATABASE_URL", TEST_PROJECT_ID),
        ("proj-1/SENTRY_DSN", TEST_PROJECT_ID),
    }


@patch.object(cartography.intel.circleci.project_env_vars, "get")
def test_each_instance_holds_its_own_env_var_node(get_env_vars, neo4j_session):
    # Arrange: circleci.com and a CircleCI server each build a repository named
    # gh/acme/app, so their projects share a slug but not an ID.
    cloud_url = "https://circleci.com/api/v2"
    server_url = "https://circleci.example.com/api/v2"
    query = """
        MATCH (p:CircleCIProject {slug: 'gh/acme/app'})-[:RESOURCE]->(v:CircleCIProjectEnvVar)
        RETURN v.id, p.id, v.value ORDER BY v.id
    """
    for org_id, project_id in [
        ("cloud-org", "cloud-proj"),
        ("server-org", "server-proj"),
    ]:
        cartography.intel.circleci.organizations.load_organizations(
            neo4j_session, [{"id": org_id}], 1
        )
        cartography.intel.circleci.projects.load_projects(
            neo4j_session,
            [
                cartography.intel.circleci.projects.transform(
                    {
                        "id": project_id,
                        "slug": "gh/acme/app",
                        "organization_id": org_id,
                    }
                )
            ],
            org_id,
            1,
        )

    def sync(base_url, project_id, env_vars, tag):
        get_env_vars.return_value = env_vars
        cartography.intel.circleci.project_env_vars.sync(
            neo4j_session,
            requests.Session(),
            {"UPDATE_TAG": tag, "BASE_URL": base_url, "PROJECT_ID": project_id},
            "gh/acme/app",
        )

    # Act: each instance syncs on its own, with its own update tag.
    sync(cloud_url, "cloud-proj", [{"name": "DATABASE_URL", "value": "xxxxclou"}], 1)
    sync(server_url, "server-proj", [{"name": "DATABASE_URL", "value": "xxxxserv"}], 2)

    # Assert: each project holds its own node with its own value.
    cloud_var = ["cloud-proj/DATABASE_URL", "cloud-proj", "xxxxclou"]
    server_var = ["server-proj/DATABASE_URL", "server-proj", "xxxxserv"]
    assert neo4j_session.run(query).values() == [cloud_var, server_var]

    # Act and assert: dropping the variable from the server deletes only its node.
    sync(server_url, "server-proj", [], 3)
    assert neo4j_session.run(query).values() == [cloud_var]
