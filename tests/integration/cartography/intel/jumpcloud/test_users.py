from unittest.mock import patch

import pytest
import requests
import responses
from responses import matchers

import cartography.intel.jumpcloud.tenant
import cartography.intel.jumpcloud.users
import tests.data.jumpcloud.users
from cartography.config import Config
from cartography.intel.jumpcloud import start_jumpcloud_ingestion
from tests.integration import settings
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "jumpcloud-org-abc123"
JUMPCLOUD_API = "https://console.jumpcloud.com/api"


def _jumpcloud_config(org_id: str | None) -> Config:
    return Config(
        neo4j_uri=settings.get("NEO4J_URL"),
        update_tag=TEST_UPDATE_TAG,
        jumpcloud_api_key="test-api-key",
        jumpcloud_org_id=org_id,
    )


@patch.object(
    cartography.intel.jumpcloud.users,
    "get",
    return_value=tests.data.jumpcloud.users.JUMPCLOUD_USERS,
)
def test_sync_jumpcloud_users(mock_api, neo4j_session):
    """
    Ensure that JumpCloud users are loaded with correct nodes and relationships.
    """
    # Act
    cartography.intel.jumpcloud.tenant.sync(neo4j_session, TEST_ORG_ID, TEST_UPDATE_TAG)
    cartography.intel.jumpcloud.users.sync(
        neo4j_session,
        requests.Session(),
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "ORG_ID": TEST_ORG_ID},
    )

    # Assert tenant exists
    assert check_nodes(neo4j_session, "JumpCloudTenant", ["id"]) == {(TEST_ORG_ID,)}

    # Assert users exist
    expected_users = {
        ("aabbccdd001122334455667701", "mbsimpson@simpson.corp"),
        ("aabbccdd001122334455667702", "hjsimpson@simpson.corp"),
    }
    assert (
        check_nodes(neo4j_session, "JumpCloudUser", ["id", "email"]) == expected_users
    )

    # Assert tenant -> user RESOURCE relationships
    expected_tenant_rels = {
        ("aabbccdd001122334455667701", TEST_ORG_ID),
        ("aabbccdd001122334455667702", TEST_ORG_ID),
    }
    assert (
        check_rels(
            neo4j_session,
            "JumpCloudUser",
            "id",
            "JumpCloudTenant",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_tenant_rels
    )


@pytest.mark.parametrize("configured_org_id", [TEST_ORG_ID, None])
@responses.activate
def test_start_jumpcloud_ingestion_reads_one_organization(
    neo4j_session,
    configured_org_id,
):
    # Arrange
    neo4j_session.run("MATCH (n:JumpCloudTenant) DETACH DELETE n")
    responses.get(
        f"{JUMPCLOUD_API}/organizations",
        json={"totalCount": 1, "results": [{"_id": TEST_ORG_ID}]},
    )
    for path in (
        "systemusers",
        "v2/assets/devices",
        "v2/saas-management/applications",
    ):
        responses.get(
            f"{JUMPCLOUD_API}/{path}",
            json=[],
            match=[matchers.header_matcher({"x-org-id": TEST_ORG_ID})],
        )

    # Act
    start_jumpcloud_ingestion(neo4j_session, _jumpcloud_config(configured_org_id))

    # Assert
    assert check_nodes(neo4j_session, "JumpCloudTenant", ["id"]) == {(TEST_ORG_ID,)}


@responses.activate
def test_start_jumpcloud_ingestion_requires_org_id_for_multi_org_key(neo4j_session):
    # Arrange
    responses.get(
        f"{JUMPCLOUD_API}/organizations",
        json={"totalCount": 2, "results": [{"_id": "org-a"}, {"_id": "org-b"}]},
    )

    # Act and assert
    with pytest.raises(ValueError, match="does not reach exactly one organization"):
        start_jumpcloud_ingestion(neo4j_session, _jumpcloud_config(None))
