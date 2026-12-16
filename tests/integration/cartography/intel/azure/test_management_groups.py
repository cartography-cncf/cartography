from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.azure.management_groups as management_groups
from tests.data.azure.management_groups import AZURE_MANAGEMENT_GROUPS
from tests.data.azure.management_groups import TEST_CHILD_MANAGEMENT_GROUP_ID
from tests.data.azure.management_groups import TEST_PARENT_MANAGEMENT_GROUP_ID
from tests.data.azure.management_groups import TEST_TENANT_ID
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
PARENT_NODE_ID = f"/tenants/{TEST_TENANT_ID}{TEST_PARENT_MANAGEMENT_GROUP_ID}"
CHILD_NODE_ID = f"/tenants/{TEST_TENANT_ID}{TEST_CHILD_MANAGEMENT_GROUP_ID}"


@patch("cartography.intel.azure.management_groups.get_azure_management_groups")
def test_sync_management_groups_happy_path(
    mock_get,
    neo4j_session,
):
    """
    Test that we can correctly sync Azure management groups and hierarchy relationships.
    """
    # Arrange
    mock_get.return_value = AZURE_MANAGEMENT_GROUPS

    neo4j_session.run(
        """
        MERGE (t:AzureTenant{id: $tenant_id})
        SET t.lastupdated = $update_tag
        """,
        tenant_id=TEST_TENANT_ID,
        update_tag=TEST_UPDATE_TAG,
    )
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "TENANT_ID": TEST_TENANT_ID,
    }

    # Act
    management_groups.sync(
        neo4j_session,
        MagicMock(),
        TEST_TENANT_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert
    actual_nodes = check_nodes(
        neo4j_session,
        "AzureManagementGroup",
        ["id", "resource_id", "name"],
    )
    assert actual_nodes == {
        (PARENT_NODE_ID, TEST_PARENT_MANAGEMENT_GROUP_ID, "test-management-group"),
        (CHILD_NODE_ID, TEST_CHILD_MANAGEMENT_GROUP_ID, "test-child-mgmt-group"),
    }

    tenant_resource_rels = check_rels(
        neo4j_session,
        "AzureTenant",
        "id",
        "AzureManagementGroup",
        "id",
        "RESOURCE",
    )
    assert tenant_resource_rels == {
        (TEST_TENANT_ID, PARENT_NODE_ID),
        (TEST_TENANT_ID, CHILD_NODE_ID),
    }

    management_group_parent_rels = check_rels(
        neo4j_session,
        "AzureManagementGroup",
        "id",
        "AzureManagementGroup",
        "id",
        "PARENT",
    )
    assert management_group_parent_rels == {
        (CHILD_NODE_ID, PARENT_NODE_ID),
    }

    tenant_parent_rels = check_rels(
        neo4j_session,
        "AzureManagementGroup",
        "id",
        "AzureTenant",
        "id",
        "PARENT",
    )
    assert tenant_parent_rels == {
        (PARENT_NODE_ID, TEST_TENANT_ID),
    }


def _management_groups_named_platform(neo4j_session):
    return neo4j_session.run(
        """
        MATCH (t:AzureTenant)-[:RESOURCE]->(mg:AzureManagementGroup {name: 'platform'})
        RETURN t.id, mg.id, mg.displayname
        ORDER BY t.id
        """,
    ).values()


@patch("cartography.intel.azure.management_groups.get_azure_management_groups")
def test_each_tenant_holds_its_own_management_group_node(mock_get, neo4j_session):
    platform_id = "/providers/Microsoft.Management/managementGroups/platform"

    def sync_tenant(tenant_id, update_tag, display_names):
        neo4j_session.run(
            "MERGE (t:AzureTenant {id: $tenant_id}) SET t.lastupdated = $update_tag",
            tenant_id=tenant_id,
            update_tag=update_tag,
        )
        mock_get.return_value = [
            {
                "id": platform_id,
                "name": "platform",
                "displayName": display_name,
                "tenantId": tenant_id,
                "type": "Microsoft.Management/managementGroups",
            }
            for display_name in display_names
        ]
        common_job_parameters = {"UPDATE_TAG": update_tag, "TENANT_ID": tenant_id}
        management_groups.sync(
            neo4j_session,
            MagicMock(),
            tenant_id,
            update_tag,
            common_job_parameters,
        )
        management_groups.cleanup(neo4j_session, common_job_parameters)

    sync_tenant("tenant-a", 1, ["Platform A"])
    sync_tenant("tenant-b", 2, ["Platform B"])

    assert _management_groups_named_platform(neo4j_session) == [
        ["tenant-a", f"/tenants/tenant-a{platform_id}", "Platform A"],
        ["tenant-b", f"/tenants/tenant-b{platform_id}", "Platform B"],
    ]

    sync_tenant("tenant-a", 3, [])

    assert _management_groups_named_platform(neo4j_session) == [
        ["tenant-b", f"/tenants/tenant-b{platform_id}", "Platform B"],
    ]
