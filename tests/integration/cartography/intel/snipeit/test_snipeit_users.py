import logging

import cartography.intel.snipeit
import tests.data.snipeit.tenants
import tests.data.snipeit.users
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

logger = logging.getLogger(__name__)
TEST_UPDATE_TAG = 1234
TEST_SNIPEIT_TENANT_ID = tests.data.snipeit.tenants.TENANTS["simpson_corp"]["id"]


def _load_tenant_users(neo4j_session, tenant_name, update_tag):
    tenant = tests.data.snipeit.tenants.TENANTS[tenant_name]
    cartography.intel.snipeit.user.load_users(
        neo4j_session,
        {"UPDATE_TAG": update_tag, "TENANT_ID": tenant["id"]},
        cartography.intel.snipeit.user.transform(
            tests.data.snipeit.users.USERS[tenant_name],
            tenant["base_uri"],
        ),
    )


def _ensure_local_neo4j_has_test_snipeit_users(neo4j_session):
    """Helper function to populate Neo4j with test SnipeIt users."""
    _load_tenant_users(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)


def test_load_snipeit_user_relationship(neo4j_session):
    # Act
    _load_tenant_users(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)

    # Assert
    # Make sure the expected Tenant is created
    expected_nodes = {
        ("SimpsonCorp",),
    }
    assert (
        check_nodes(
            neo4j_session,
            "SnipeitTenant",
            ["id"],
        )
        == expected_nodes
    )

    # Make sure the expected Devices are created
    expected_nodes = {
        ("https://snipeit.simpson.corp/users/1", 1, "mbsimpson@simpson.corp"),
        ("https://snipeit.simpson.corp/users/2", 2, "hjsimpson@simpson.corp"),
    }
    assert (
        check_nodes(
            neo4j_session,
            "SnipeitUser",
            ["id", "user_id", "email"],
        )
        == expected_nodes
    )

    # Make sure the expected relationships are created
    expected_nodes_relationships = {
        ("SimpsonCorp", 1),
        ("SimpsonCorp", 2),
    }
    assert (
        check_rels(
            neo4j_session,
            "SnipeitTenant",
            "id",
            "SnipeitUser",
            "user_id",
            "RESOURCE",
            rel_direction_right=True,
        )
        == expected_nodes_relationships
    )

    # Cleanup test data
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG + 1234,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }
    cartography.intel.snipeit.user.cleanup(
        neo4j_session,
        common_job_parameters,
    )


def test_cleanup_snipeit_users(neo4j_session):
    # Arrange
    _load_tenant_users(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)

    # Arrange: load in an unrelated data with different UPDATE_TAG
    UNRELATED_UPDATE_TAG = TEST_UPDATE_TAG + 1
    _load_tenant_users(neo4j_session, "south_park", UNRELATED_UPDATE_TAG)

    # # [Pre-test] Assert

    # [Pre-test] Assert that the related and unrelated data exists
    expected_nodes_relationships = {
        ("SimpsonCorp", 1),
        ("SimpsonCorp", 2),
        ("SouthPark", 3),
        ("SouthPark", 4),
    }
    assert (
        check_rels(
            neo4j_session,
            "SnipeitTenant",
            "id",
            "SnipeitUser",
            "user_id",
            "RESOURCE",
            rel_direction_right=True,
        )
        == expected_nodes_relationships
    )

    # Act: run the cleanup job to remove all nodes except the unrelated data
    common_job_parameters = {
        "UPDATE_TAG": UNRELATED_UPDATE_TAG,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }
    cartography.intel.snipeit.user.cleanup(
        neo4j_session,
        common_job_parameters,
    )

    # Assert: Expect unrelated data nodes remains
    expected_nodes_unrelated = {
        (3, "kbroflovski@south.park"),
        (4, "ecartman@south.park"),
    }

    assert (
        check_nodes(
            neo4j_session,
            "SnipeitUser",
            ["user_id", "email"],
        )
        == expected_nodes_unrelated
    )

    # Cleanup test data
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG + 9999,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }
    cartography.intel.snipeit.user.cleanup(
        neo4j_session,
        common_job_parameters,
    )
