from unittest.mock import Mock
from unittest.mock import patch

import cartography.intel.keycloak.realms
import tests.data.keycloak.realms
from tests.integration.util import check_nodes

TEST_UPDATE_TAG = 123456789
TEST_BASE_URL = "https://keycloak.example.com"
TEST_REALM_ID = f"{TEST_BASE_URL}/realms/a18ee71e-2991-4987-8a9b-2ee3a338455b"


def _ensure_local_neo4j_has_test_realms(neo4j_session):
    cartography.intel.keycloak.realms.load_realms(
        neo4j_session,
        cartography.intel.keycloak.realms.transform(
            tests.data.keycloak.realms.KEYCLOAK_REALMS, TEST_BASE_URL
        ),
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.keycloak.realms,
    "get",
    return_value=tests.data.keycloak.realms.KEYCLOAK_REALMS,
)
def test_load_keycloak_realms(mock_api, neo4j_session):
    """
    Ensure that realms actually get loaded
    """

    # Arrange: a realm and user that an earlier version keyed on their Keycloak IDs.
    realm_uuid = "a18ee71e-2991-4987-8a9b-2ee3a338455b"
    neo4j_session.run(
        """
        MERGE (r:KeycloakRealm {id: $realm_uuid})
        SET r.name = 'simpson-corp'
        MERGE (r)-[:RESOURCE]->(:KeycloakUser {id: 'legacy-user'})
        """,
        realm_uuid=realm_uuid,
    )
    api_session = Mock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
    }

    # Act
    realms = cartography.intel.keycloak.realms.sync(
        neo4j_session,
        api_session,
        TEST_BASE_URL,
        common_job_parameters,
    )
    for realm in realms:
        cartography.intel.keycloak.realms.migrate_legacy_realm(
            neo4j_session, realm, common_job_parameters
        )

    # Assert: the realm is keyed on the server URL, and the legacy nodes are gone.
    expected_nodes = {
        (TEST_REALM_ID, realm_uuid, "simpson-corp"),
    }
    assert (
        check_nodes(neo4j_session, "KeycloakRealm", ["id", "keycloak_id", "name"])
        == expected_nodes
    )
    assert check_nodes(neo4j_session, "KeycloakUser", ["id"]) == set()

    # Act and assert: renaming the realm keeps its node.
    mock_api.return_value = [
        {**tests.data.keycloak.realms.KEYCLOAK_REALMS[0], "realm": "springfield-corp"}
    ]
    cartography.intel.keycloak.realms.sync(
        neo4j_session,
        api_session,
        TEST_BASE_URL,
        {"UPDATE_TAG": TEST_UPDATE_TAG + 1},
    )
    assert check_nodes(neo4j_session, "KeycloakRealm", ["id", "name"]) == {
        (TEST_REALM_ID, "springfield-corp"),
    }
