from unittest.mock import Mock
from unittest.mock import patch

import cartography.intel.keycloak.realms
import cartography.intel.keycloak.users
import tests.data.keycloak.users
from tests.integration.cartography.intel.keycloak.test_realms import (
    _ensure_local_neo4j_has_test_realms,
)
from tests.integration.cartography.intel.keycloak.test_realms import TEST_REALM_ID
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_REALM = "simpson-corp"


def _ensure_local_neo4j_has_test_users(neo4j_session):
    cartography.intel.keycloak.users.load_users(
        neo4j_session,
        cartography.intel.keycloak.users.transform(
            tests.data.keycloak.users.KEYCLOAK_USERS, TEST_REALM_ID
        ),
        TEST_REALM_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.keycloak.users,
    "get",
    return_value=tests.data.keycloak.users.KEYCLOAK_USERS,
)
def test_load_keycloak_users(mock_api, neo4j_session):
    # Arrange
    api_session = Mock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "REALM": TEST_REALM,
        "REALM_ID": TEST_REALM_ID,
    }
    _ensure_local_neo4j_has_test_realms(neo4j_session)

    # Act
    cartography.intel.keycloak.users.sync(
        neo4j_session,
        api_session,
        "",
        common_job_parameters,
    )

    # Assert Users exist
    expected_nodes = {
        (
            f"{TEST_REALM_ID}/b34866c4-7c54-439d-82ab-f8c21bd2d81a",
            "b34866c4-7c54-439d-82ab-f8c21bd2d81a",
            "hjsimpson@simpson.corp",
        ),
        (
            f"{TEST_REALM_ID}/ccd37f3c-57de-423a-879e-f376de2839ec",
            "ccd37f3c-57de-423a-879e-f376de2839ec",
            "mbsimpson@simpson.corp",
        ),
    }
    assert (
        check_nodes(neo4j_session, "KeycloakUser", ["id", "keycloak_id", "email"])
        == expected_nodes
    )

    # Assert Users are connected with Realm
    expected_rels = {
        ("b34866c4-7c54-439d-82ab-f8c21bd2d81a", "simpson-corp"),
        ("ccd37f3c-57de-423a-879e-f376de2839ec", "simpson-corp"),
    }
    assert (
        check_rels(
            neo4j_session,
            "KeycloakUser",
            "keycloak_id",
            "KeycloakRealm",
            "name",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )


@patch.object(
    cartography.intel.keycloak.realms,
    "get",
    return_value=[{"id": "realm-uuid", "realm": "master"}],
)
@patch.object(cartography.intel.keycloak.users, "get")
def test_each_server_holds_its_own_user_node(get_users, _get_realms, neo4j_session):
    # Arrange: two servers each have a master realm, and realm export and import
    # copied the realm and user IDs from one to the other.
    prod_url = "https://keycloak.example.com"
    staging_url = "https://keycloak-staging.example.com"
    query = """
        MATCH (realm:KeycloakRealm {name: 'master'})-[:RESOURCE]->(u:KeycloakUser)
        RETURN u.id, realm.id, u.email ORDER BY u.id
    """

    def sync(base_url, users, tag):
        realm = cartography.intel.keycloak.realms.sync(
            neo4j_session, Mock(), base_url, {"UPDATE_TAG": tag}
        )[0]
        get_users.return_value = users
        cartography.intel.keycloak.users.sync(
            neo4j_session,
            Mock(),
            base_url,
            {"UPDATE_TAG": tag, "REALM": realm["realm"], "REALM_ID": realm["id"]},
        )

    # Act: each server syncs on its own, with its own update tag.
    sync(prod_url, [{"id": "user-uuid", "email": "prod@example.com"}], 1)
    sync(staging_url, [{"id": "user-uuid", "email": "staging@example.com"}], 2)

    # Assert: each realm holds its own node with its own values.
    prod_user = [
        f"{prod_url}/realms/realm-uuid/user-uuid",
        f"{prod_url}/realms/realm-uuid",
        "prod@example.com",
    ]
    staging_user = [
        f"{staging_url}/realms/realm-uuid/user-uuid",
        f"{staging_url}/realms/realm-uuid",
        "staging@example.com",
    ]
    assert neo4j_session.run(query).values() == [staging_user, prod_user]

    # Act and assert: dropping the user from staging deletes only the staging node.
    sync(staging_url, [], 3)
    assert neo4j_session.run(query).values() == [prod_user]
