from contextlib import ExitStack
from datetime import datetime
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.aws.iam
from cartography.intel.aws.iam import AccountAuthorizationDetails
from cartography.intel.aws.iam import sync
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_UPDATE_TAG = 123456789
USER_ARN = f"arn:aws:iam::{TEST_ACCOUNT_ID}:user/bounded-user"
ROLE_ARN = f"arn:aws:iam::{TEST_ACCOUNT_ID}:role/bounded-role"
FREE_ROLE_ARN = f"arn:aws:iam::{TEST_ACCOUNT_ID}:role/unbounded-role"
BOUNDARY_ARN = f"arn:aws:iam::{TEST_ACCOUNT_ID}:policy/developer-boundary"
BOUNDARY_STATEMENTS = [
    {"Effect": "Allow", "Action": ["s3:*", "logs:*"], "Resource": "*"},
]
_BOUNDARY = {
    "PermissionsBoundaryType": "Policy",
    "PermissionsBoundaryArn": BOUNDARY_ARN,
}
_TRUST = {
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }
    ]
}
USERS = {
    "Users": [
        {
            "Path": "/",
            "UserName": "bounded-user",
            "UserId": "AIDA00000000000000001",
            "Arn": USER_ARN,
            "CreateDate": datetime(2024, 1, 1),
        },
    ]
}
ROLES = {
    "Roles": [
        {
            "Path": "/",
            "RoleName": "bounded-role",
            "RoleId": "AROA00000000000000001",
            "Arn": ROLE_ARN,
            "CreateDate": datetime(2024, 1, 1),
            "AssumeRolePolicyDocument": _TRUST,
        },
        {
            "Path": "/",
            "RoleName": "unbounded-role",
            "RoleId": "AROA00000000000000002",
            "Arn": FREE_ROLE_ARN,
            "CreateDate": datetime(2024, 1, 1),
            "AssumeRolePolicyDocument": _TRUST,
        },
    ]
}


def _details(with_boundaries: bool) -> AccountAuthorizationDetails:
    return AccountAuthorizationDetails(
        user_inline_policies={USER_ARN: {}},
        user_managed_policies={USER_ARN: {}},
        group_inline_policies={},
        group_managed_policies={},
        group_memberships={},
        role_inline_policies={ROLE_ARN: {}, FREE_ROLE_ARN: {}},
        role_managed_policies={ROLE_ARN: {}, FREE_ROLE_ARN: {}},
        role_last_used={},
        user_permissions_boundaries=({USER_ARN: _BOUNDARY} if with_boundaries else {}),
        role_permissions_boundaries=({ROLE_ARN: _BOUNDARY} if with_boundaries else {}),
        permissions_boundary_policies=(
            {BOUNDARY_ARN: BOUNDARY_STATEMENTS} if with_boundaries else {}
        ),
    )


def _sync(neo4j_session, details, update_tag, users, roles):
    getters = {
        "get_account_authorization_details": details,
        "get_server_certificates": [],
        "get_saml_providers": [],
        "get_account_summary": {},
        "get_user_list_data": users,
        "get_group_list_data": {"Groups": []},
        "get_role_list_data": roles,
        "get_user_access_keys_data": {},
        "get_mfa_devices": [],
        # Per-principal getters, used only when `details` is None.
        "get_group_memberships": {},
        "get_user_policy_data": {},
        "get_user_managed_policy_data": {},
        "get_group_policy_data": {},
        "get_group_managed_policy_data": {},
        "get_role_policy_data": {},
        "get_role_managed_policy_data": {},
    }
    with ExitStack() as stack:
        for name, value in getters.items():
            stack.enter_context(
                patch.object(cartography.intel.aws.iam, name, return_value=value)
            )
        stack.enter_context(
            patch.object(
                cartography.intel.aws.iam, "sync_service_last_accessed_details"
            )
        )
        sync(
            neo4j_session,
            MagicMock(),
            ["us-east-1"],
            TEST_ACCOUNT_ID,
            update_tag,
            {"UPDATE_TAG": update_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )


@pytest.fixture
def clean_graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    yield
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def _boundary_rels(neo4j_session):
    return check_rels(
        neo4j_session,
        "AWSPrincipal",
        "arn",
        "AWSPolicy",
        "id",
        "HAS_PERMISSIONS_BOUNDARY",
        rel_direction_right=True,
    )


def test_sync_iam_loads_permissions_boundaries(neo4j_session, clean_graph):
    # Act
    _sync(neo4j_session, _details(True), TEST_UPDATE_TAG, USERS, ROLES)

    # Assert: the user and the role point to their boundary policy.
    assert _boundary_rels(neo4j_session) == {
        (USER_ARN, BOUNDARY_ARN),
        (ROLE_ARN, BOUNDARY_ARN),
    }
    # Assert: the principals carry the boundary as properties.
    assert check_nodes(
        neo4j_session,
        "AWSRole",
        ["arn", "permissions_boundary_arn", "permissions_boundary_type"],
    ) == {
        (ROLE_ARN, BOUNDARY_ARN, "Policy"),
        (FREE_ROLE_ARN, None, None),
    }
    assert check_nodes(
        neo4j_session,
        "AWSUser",
        ["arn", "permissions_boundary_arn", "permissions_boundary_type"],
    ) == {(USER_ARN, BOUNDARY_ARN, "Policy")}
    # Assert: the boundary statements are in the graph.
    assert check_rels(
        neo4j_session,
        "AWSPolicy",
        "id",
        "AWSPolicyStatement",
        "id",
        "STATEMENT",
        rel_direction_right=True,
    ) == {(BOUNDARY_ARN, f"{BOUNDARY_ARN}/statement/1")}
    # Assert: a boundary limits permissions and grants none, so it is never a POLICY edge.
    assert (
        check_rels(
            neo4j_session,
            "AWSPrincipal",
            "arn",
            "AWSPolicy",
            "id",
            "POLICY",
            rel_direction_right=True,
        )
        == set()
    )


def test_sync_iam_removes_stale_permissions_boundary(neo4j_session, clean_graph):
    # Arrange: a first sync sees the boundaries.
    _sync(neo4j_session, _details(True), TEST_UPDATE_TAG, USERS, ROLES)

    # Act: the boundaries are removed in AWS, and a later sync runs.
    later_tag = TEST_UPDATE_TAG + 1
    _sync(neo4j_session, _details(False), later_tag, USERS, ROLES)

    # Assert
    assert _boundary_rels(neo4j_session) == set()
    assert check_nodes(
        neo4j_session,
        "AWSRole",
        ["arn", "permissions_boundary_arn"],
    ) == {(ROLE_ARN, None), (FREE_ROLE_ARN, None)}


def test_sync_iam_loads_unreadable_boundary_without_statements(
    neo4j_session, clean_graph
):
    # Arrange: the boundary policy document could not be read.
    details = _details(True)._replace(
        permissions_boundary_policies={BOUNDARY_ARN: None}
    )

    # Act
    _sync(neo4j_session, details, TEST_UPDATE_TAG, USERS, ROLES)

    # Assert: the edges and the policy node exist, with no statements.
    assert _boundary_rels(neo4j_session) == {
        (USER_ARN, BOUNDARY_ARN),
        (ROLE_ARN, BOUNDARY_ARN),
    }
    assert check_nodes(neo4j_session, "AWSPolicy", ["id"]) == {(BOUNDARY_ARN,)}
    assert check_nodes(neo4j_session, "AWSPolicyStatement", ["id"]) == set()


def _statement_ids(neo4j_session):
    return check_rels(
        neo4j_session,
        "AWSPolicy",
        "id",
        "AWSPolicyStatement",
        "id",
        "STATEMENT",
        rel_direction_right=True,
    )


def test_sync_iam_keeps_statements_of_unreadable_customer_boundary(
    neo4j_session, clean_graph
):
    # Arrange: a first sync reads the customer managed boundary document.
    _sync(neo4j_session, _details(True), TEST_UPDATE_TAG, USERS, ROLES)

    # Act: a later sync cannot read the document.
    later_tag = TEST_UPDATE_TAG + 1
    details = _details(True)._replace(
        permissions_boundary_policies={BOUNDARY_ARN: None}
    )
    _sync(neo4j_session, details, later_tag, USERS, ROLES)

    # Assert: the edges remain, and the last-known-good statements are kept.
    assert _boundary_rels(neo4j_session) == {
        (USER_ARN, BOUNDARY_ARN),
        (ROLE_ARN, BOUNDARY_ARN),
    }
    assert _statement_ids(neo4j_session) == {
        (BOUNDARY_ARN, f"{BOUNDARY_ARN}/statement/1")
    }


@pytest.mark.parametrize(
    "boundary_arn",
    [BOUNDARY_ARN, "arn:aws:iam::aws:policy/PowerUserAccess"],
)
def test_sync_iam_replaces_statements_of_readable_boundary(
    neo4j_session, clean_graph, boundary_arn
):
    # Arrange: a first sync reads a boundary document with two statements.
    boundary = {
        "PermissionsBoundaryType": "Policy",
        "PermissionsBoundaryArn": boundary_arn,
    }
    details = _details(True)._replace(
        user_permissions_boundaries={USER_ARN: boundary},
        role_permissions_boundaries={ROLE_ARN: boundary},
        permissions_boundary_policies={
            boundary_arn: [
                *BOUNDARY_STATEMENTS,
                {"Effect": "Allow", "Action": "ec2:*", "Resource": "*"},
            ]
        },
    )
    _sync(neo4j_session, details, TEST_UPDATE_TAG, USERS, ROLES)
    assert _statement_ids(neo4j_session) == {
        (boundary_arn, f"{boundary_arn}/statement/1"),
        (boundary_arn, f"{boundary_arn}/statement/2"),
    }

    # Act: the document loses its second statement, and a later sync reads it.
    later_tag = TEST_UPDATE_TAG + 1
    _sync(
        neo4j_session,
        details._replace(
            permissions_boundary_policies={boundary_arn: BOUNDARY_STATEMENTS}
        ),
        later_tag,
        USERS,
        ROLES,
    )

    # Assert: only the statement that is still in the document remains.
    assert _statement_ids(neo4j_session) == {
        (boundary_arn, f"{boundary_arn}/statement/1")
    }
    assert check_nodes(neo4j_session, "AWSPolicyStatement", ["id"]) == {
        (f"{boundary_arn}/statement/1",)
    }


def test_sync_iam_keeps_boundaries_without_authorization_details(
    neo4j_session, clean_graph
):
    # Arrange: a first sync reads the boundaries from the authorization snapshot.
    _sync(neo4j_session, _details(True), TEST_UPDATE_TAG, USERS, ROLES)

    # Act: a later sync cannot call GetAccountAuthorizationDetails.
    later_tag = TEST_UPDATE_TAG + 1
    _sync(neo4j_session, None, later_tag, USERS, ROLES)

    # Assert: the last-known-good boundaries, edges, and statements are kept.
    assert _boundary_rels(neo4j_session) == {
        (USER_ARN, BOUNDARY_ARN),
        (ROLE_ARN, BOUNDARY_ARN),
    }
    assert check_nodes(
        neo4j_session,
        "AWSRole",
        ["arn", "permissions_boundary_arn", "permissions_boundary_type"],
    ) == {
        (ROLE_ARN, BOUNDARY_ARN, "Policy"),
        (FREE_ROLE_ARN, None, None),
    }
    assert check_nodes(
        neo4j_session,
        "AWSUser",
        ["arn", "permissions_boundary_arn", "permissions_boundary_type"],
    ) == {(USER_ARN, BOUNDARY_ARN, "Policy")}
    assert _statement_ids(neo4j_session) == {
        (BOUNDARY_ARN, f"{BOUNDARY_ARN}/statement/1")
    }
