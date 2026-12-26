from unittest.mock import MagicMock
from unittest.mock import patch

from workos import NotFoundError

import cartography.intel.workos.roles
import cartography.intel.workos.util
import tests.data.workos.roles
from tests.integration.cartography.intel.workos.test_organizations import (
    _ensure_local_neo4j_has_test_environment,
)
from tests.integration.cartography.intel.workos.test_organizations import (
    _ensure_local_neo4j_has_test_organizations,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_CLIENT_ID = "client_1234567890abcdef"


def _ensure_local_neo4j_has_test_roles(neo4j_session):
    # Transform expects a dict mapping org_id to list of roles
    roles_by_org = {
        "org_01HXYZ1234567890ABCDEFGHIJ": tests.data.workos.roles.WORKOS_ROLES
    }
    transformed_roles = cartography.intel.workos.roles.transform(roles_by_org)
    cartography.intel.workos.roles.load_roles(
        neo4j_session,
        transformed_roles,
        TEST_CLIENT_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.workos.roles,
    "get",
    return_value=tests.data.workos.roles.WORKOS_ROLES,
)
def test_load_workos_roles(mock_api, neo4j_session):
    """
    Ensure that roles actually get loaded
    """
    # Arrange
    _ensure_local_neo4j_has_test_environment(neo4j_session)
    _ensure_local_neo4j_has_test_organizations(neo4j_session)
    client = MagicMock()
    org_ids = ["org_01HXYZ1234567890ABCDEFGHIJ"]
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "WORKOS_CLIENT_ID": TEST_CLIENT_ID,
    }

    # Act
    cartography.intel.workos.roles.sync(
        neo4j_session,
        client,
        org_ids,
        common_job_parameters,
    )

    # Assert Roles exist
    expected_nodes = {
        ("role_01HXYZ1234567890ABCDEFGHIJ", "admin"),
        ("role_02HXYZ0987654321ZYXWVUTSRQ", "member"),
    }
    assert check_nodes(neo4j_session, "WorkOSRole", ["id", "slug"]) == expected_nodes

    # Assert roles are linked to the environment
    expected_rels = {
        ("role_01HXYZ1234567890ABCDEFGHIJ", TEST_CLIENT_ID),
        ("role_02HXYZ0987654321ZYXWVUTSRQ", TEST_CLIENT_ID),
    }
    assert (
        check_rels(
            neo4j_session,
            "WorkOSRole",
            "id",
            "WorkOSEnvironment",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )

    # Assert only org-scoped roles are linked to the organization
    # (environment roles should NOT have an org relationship)
    expected_rels = {
        ("role_02HXYZ0987654321ZYXWVUTSRQ", "org_01HXYZ1234567890ABCDEFGHIJ"),
    }
    assert (
        check_rels(
            neo4j_session,
            "WorkOSRole",
            "id",
            "WorkOSOrganization",
            "id",
            "HAS",
            rel_direction_right=False,
        )
        == expected_rels
    )


@patch.object(
    cartography.intel.workos.roles,
    "get",
    return_value=tests.data.workos.roles.WORKOS_ROLES_WITH_OVERSIZED_NAMES,
)
def test_load_workos_roles_with_oversized_names(mock_api, neo4j_session):
    """
    A role name over Neo4j's ~8 KB index value limit must not fail the sync:
    the name is truncated before it reaches the indexed _ont_name.
    """
    _ensure_local_neo4j_has_test_environment(neo4j_session)
    _ensure_local_neo4j_has_test_organizations(neo4j_session)
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "WORKOS_CLIENT_ID": TEST_CLIENT_ID,
    }

    cartography.intel.workos.roles.sync(
        neo4j_session,
        MagicMock(),
        ["org_01HXYZ1234567890ABCDEFGHIJ"],
        common_job_parameters,
    )

    max_length = cartography.intel.workos.util.MAX_INDEXED_NAME_LENGTH
    expected = {
        (role_id, name[:max_length], name[:max_length])
        for role_id, name in tests.data.workos.roles.OVERSIZED_ROLE_NAMES.items()
    }
    assert expected <= check_nodes(
        neo4j_session, "WorkOSRole", ["id", "name", "_ont_name"]
    )


def test_sync_workos_roles_skips_organization_deleted_during_sync(neo4j_session):
    """
    An organization deleted after it was listed answers 404 for its roles. The sync
    must still load the roles of the organizations that remain.
    """
    _ensure_local_neo4j_has_test_environment(neo4j_session)
    _ensure_local_neo4j_has_test_organizations(neo4j_session)
    neo4j_session.run("MATCH (r:WorkOSRole) DETACH DELETE r")

    def list_organization_roles(organization_id):
        if organization_id == "org_deleted":
            raise NotFoundError("Organization not found: 'org_deleted'.")
        return tests.data.workos.roles.WORKOS_ROLES

    client = MagicMock()
    client.authorization.list_organization_roles.side_effect = list_organization_roles

    cartography.intel.workos.roles.sync(
        neo4j_session,
        client,
        ["org_deleted", "org_01HXYZ1234567890ABCDEFGHIJ"],
        {"UPDATE_TAG": TEST_UPDATE_TAG, "WORKOS_CLIENT_ID": TEST_CLIENT_ID},
    )

    assert check_nodes(neo4j_session, "WorkOSRole", ["id"]) == {
        ("role_01HXYZ1234567890ABCDEFGHIJ",),
        ("role_02HXYZ0987654321ZYXWVUTSRQ",),
    }
