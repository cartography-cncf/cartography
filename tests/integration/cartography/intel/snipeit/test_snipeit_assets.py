import logging
from unittest.mock import patch

import cartography.intel.snipeit
import tests.data.snipeit.assets
import tests.data.snipeit.tenants
import tests.data.snipeit.users
from cartography.config import Config
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

logger = logging.getLogger(__name__)
TEST_UPDATE_TAG = 1234
TEST_SNIPEIT_TENANT_ID = tests.data.snipeit.tenants.TENANTS["simpson_corp"]["id"]
TEST_SNIPEIT_BASE_URI = tests.data.snipeit.tenants.TENANTS["simpson_corp"]["base_uri"]


def _load_tenant_assets(neo4j_session, tenant_name, update_tag):
    tenant = tests.data.snipeit.tenants.TENANTS[tenant_name]
    cartography.intel.snipeit.asset.load_assets(
        neo4j_session,
        {"UPDATE_TAG": update_tag, "TENANT_ID": tenant["id"]},
        cartography.intel.snipeit.asset.transform(
            tests.data.snipeit.assets.ASSETS[tenant_name],
            tenant["base_uri"],
        ),
    )


def _ensure_local_neo4j_has_test_snipeit_assets(neo4j_session):
    """Helper function to populate Neo4j with test SnipeIt assets."""
    _load_tenant_assets(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)


def test_load_snipeit_assets_relationship(neo4j_session):
    # Arrange
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }

    # Load test users for the relationship
    cartography.intel.snipeit.user.load_users(
        neo4j_session,
        common_job_parameters,
        cartography.intel.snipeit.user.transform(
            tests.data.snipeit.users.USERS["simpson_corp"],
            TEST_SNIPEIT_BASE_URI,
        ),
    )

    # Act
    _load_tenant_assets(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)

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

    # Make sure the expected assets are created
    expected_nodes = {
        (
            f"{TEST_SNIPEIT_BASE_URI}/hardware/{asset_id}",
            asset_id,
            serial,
            "Ready to Deploy",
        )
        for asset_id, serial in [
            (1373, "SIMP-MAC-HOMER-01"),
            (1375, "SIMP-IOS-HOMER-01"),
            (1372, "SIMP-WIN-MARGE-01"),
            (1376, "SIMP-ANDROID-MARGE-01"),
            (1371, "SIMP-LINUX-MARGE-017"),
        ]
    }
    assert (
        check_nodes(
            neo4j_session,
            "SnipeitAsset",
            ["id", "asset_id", "serial", "status"],
        )
        == expected_nodes
    )

    # Make sure the expected relationships are created
    expected_nodes_relationships = {
        ("SimpsonCorp", "SIMP-ANDROID-MARGE-01"),
        ("SimpsonCorp", "SIMP-MAC-HOMER-01"),
        ("SimpsonCorp", "SIMP-WIN-MARGE-01"),
        ("SimpsonCorp", "SIMP-LINUX-MARGE-017"),
        ("SimpsonCorp", "SIMP-IOS-HOMER-01"),
    }
    assert (
        check_rels(
            neo4j_session,
            "SnipeitTenant",
            "id",
            "SnipeitAsset",
            "serial",
            "RESOURCE",
            rel_direction_right=True,
        )
        == expected_nodes_relationships
    )

    expected_nodes_relationships = {
        ("mbsimpson@simpson.corp", "SIMP-LINUX-MARGE-017"),
        ("mbsimpson@simpson.corp", "SIMP-WIN-MARGE-01"),
        ("mbsimpson@simpson.corp", "SIMP-ANDROID-MARGE-01"),
        ("hjsimpson@simpson.corp", "SIMP-MAC-HOMER-01"),
        ("hjsimpson@simpson.corp", "SIMP-IOS-HOMER-01"),
    }
    assert (
        check_rels(
            neo4j_session,
            "SnipeitUser",
            "email",
            "SnipeitAsset",
            "serial",
            "HAS_CHECKED_OUT",
            rel_direction_right=True,
        )
        == expected_nodes_relationships
    )

    # Cleanup test data
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG + 1234,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }
    cartography.intel.snipeit.asset.cleanup(
        neo4j_session,
        common_job_parameters,
    )


def test_cleanup_snipeit_assets(neo4j_session):
    # Arrange
    _load_tenant_assets(neo4j_session, "simpson_corp", TEST_UPDATE_TAG)

    # Arrange: load in an unrelated data with different UPDATE_TAG
    UNRELATED_UPDATE_TAG = TEST_UPDATE_TAG + 1
    _load_tenant_assets(neo4j_session, "south_park", UNRELATED_UPDATE_TAG)

    # # [Pre-test] Assert

    # [Pre-test] Assert that the unrelated data exists
    expected_nodes_relationships = {
        ("SimpsonCorp", 1373),
        ("SimpsonCorp", 1372),
        ("SimpsonCorp", 1375),
        ("SimpsonCorp", 1376),
        ("SimpsonCorp", 1371),
        ("SouthPark", 2598),
    }
    assert (
        check_rels(
            neo4j_session,
            "SnipeitTenant",
            "id",
            "SnipeitAsset",
            "asset_id",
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
    cartography.intel.snipeit.asset.cleanup(
        neo4j_session,
        common_job_parameters,
    )

    # Assert: Expect unrelated data nodes remains
    expected_nodes_unrelated = {
        (2598,),
    }

    assert (
        check_nodes(
            neo4j_session,
            "SnipeitAsset",
            ["asset_id"],
        )
        == expected_nodes_unrelated
    )

    # Cleanup all test data
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG + 9999,
        "TENANT_ID": TEST_SNIPEIT_TENANT_ID,
    }
    cartography.intel.snipeit.asset.cleanup(
        neo4j_session,
        common_job_parameters,
    )


@patch.object(cartography.intel.snipeit.user, "get")
@patch.object(cartography.intel.snipeit.asset, "get")
def test_each_snipeit_server_holds_its_own_asset_node(
    mock_get_assets, mock_get_users, neo4j_session
):
    # Arrange: two Snipe-IT servers configured with the same tenant id both number an
    # asset 1373, checked out to their user 2. An earlier version keyed the tenant on
    # that id alone and left an asset under its old id.
    asset = tests.data.snipeit.assets.ASSETS["simpson_corp"][0]
    user = tests.data.snipeit.users.USERS["simpson_corp"][1]
    springfield = "https://snipeit.springfield.example.com/tenants/prod"
    shelbyville = "https://snipeit.shelbyville.example.com/tenants/prod"
    neo4j_session.run(
        """
        CREATE (:SnipeitTenant {id: 'prod'})-[:RESOURCE]->(:SnipeitAsset {
            id: 1373, serial: 'SIMP-MAC-HOMER-01', name: 'legacy-mac', lastupdated: 0
        })
        """
    )
    query = """
        MATCH (t:SnipeitTenant)-[:RESOURCE]->(a:SnipeitAsset {serial: 'SIMP-MAC-HOMER-01'})
        WHERE t.id IN ['prod', $springfield, $shelbyville]
        OPTIONAL MATCH (u:SnipeitUser)-[:HAS_CHECKED_OUT]->(a)
        RETURN t.id, a.name, collect(u.username) ORDER BY t.id
    """

    def sync(town, assets, update_tag):
        mock_get_users.return_value = [{**user, "username": f"{town}-homer"}]
        mock_get_assets.return_value = [{**a, "name": f"{town}-mac"} for a in assets]
        cartography.intel.snipeit.start_snipeit_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=update_tag,
                snipeit_base_uri=f"https://snipeit.{town.lower()}.example.com",
                snipeit_token="token",
                snipeit_tenant_id="prod",
            ),
        )

    def holdings():
        return neo4j_session.run(
            query, springfield=springfield, shelbyville=shelbyville
        ).values()

    # Act: each server syncs on its own, with its own update tag.
    sync("Springfield", [asset], 1)
    sync("Shelbyville", [asset], 2)

    # Assert: the first server took over the old tenant node and deleted the asset it
    # held under its old id, and each server holds its own asset and user.
    assert holdings() == [
        [shelbyville, "Shelbyville-mac", ["Shelbyville-homer"]],
        [springfield, "Springfield-mac", ["Springfield-homer"]],
    ]

    # Act and assert: dropping the asset from one server leaves the other's node.
    sync("Springfield", [], 3)
    assert holdings() == [
        [shelbyville, "Shelbyville-mac", ["Shelbyville-homer"]],
    ]
