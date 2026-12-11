from contextlib import ExitStack
from datetime import datetime
from typing import Any
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.aws.iam
from cartography.analysis.aws.analysis import AWS_IAM_PRINCIPAL_PRIVILEGES
from cartography.intel.aws.iam import AccountAuthorizationDetails
from cartography.intel.aws.iam import load_role_data
from cartography.intel.aws.iam import sync
from cartography.util import run_typed_analysis_job
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes

TEST_ACCOUNT_ID = "000000000000"
OTHER_ACCOUNT_ID = "111111111111"
TEST_UPDATE_TAG = 123456789
ADMIN_ACCESS_ARN = "arn:aws:iam::aws:policy/AdministratorAccess"
GOV_ADMIN_ACCESS_ARN = "arn:aws-us-gov:iam::aws:policy/AdministratorAccess"
GOV_IAM_FULL_ACCESS_ARN = "arn:aws-us-gov:iam::aws:policy/IAMFullAccess"
_PREFIX = f"arn:aws:iam::{TEST_ACCOUNT_ID}"
# A customer managed policy that only has the name of the AWS managed policy.
LOCAL_ADMIN_NAME_ARN = f"{_PREFIX}:policy/AdministratorAccess"

# principal name -> (label, [(policy id, [(effect, actions, resources, extra)])])
# extra holds the optional "condition", "notaction", "notresource" or "lastupdated"
# values. A statement is loaded by the current run unless "lastupdated" says otherwise.
_Statement = tuple[str, list[str] | None, list[str] | None, dict[str, Any]]
_PRINCIPALS: dict[str, tuple[str, list[tuple[str, list[_Statement]]]]] = {
    "star-admin": ("AWSRole", [("p-star", [("Allow", ["*"], ["*"], {})])]),
    "colon-admin": ("AWSUser", [("p-colon", [("Allow", ["*:*"], ["*"], {})])]),
    "iam-full": ("AWSRole", [("p-iam", [("Allow", ["iam:*"], ["*"], {})])]),
    "sts-full": ("AWSRole", [("p-sts", [("Allow", ["sts:*"], ["*"], {})])]),
    "managed-admin": ("AWSRole", [(ADMIN_ACCESS_ARN, [])]),
    "gov-managed-admin": ("AWSRole", [(GOV_ADMIN_ACCESS_ARN, [])]),
    "gov-managed-iam": ("AWSRole", [(GOV_IAM_FULL_ACCESS_ARN, [])]),
    "mixed-case-iam": ("AWSRole", [("p-mixed", [("Allow", ["IAM:*"], ["*"], {})])]),
    "scoped-star": (
        "AWSRole",
        [("p-scoped", [("Allow", ["*"], [f"{_PREFIX}:bucket/x"], {})])],
    ),
    "read-only": ("AWSRole", [("p-ro", [("Allow", ["s3:Get*"], ["*"], {})])]),
    "conditional-admin": (
        "AWSRole",
        [
            (
                "p-cond",
                [("Allow", ["*"], ["*"], {"condition": '[{"Bool": {"x": "true"}}]'})],
            )
        ],
    ),
    "notaction-admin": (
        "AWSRole",
        [("p-notaction", [("Allow", None, ["*"], {"notaction": ["iam:*"]})])],
    ),
    "notresource-admin": (
        "AWSRole",
        [("p-notres", [("Allow", ["*"], None, {"notresource": ["arn:aws:s3:::x"]})])],
    ),
    "denied-admin": (
        "AWSRole",
        [
            ("p-denied-allow", [("Allow", ["*"], ["*"], {})]),
            ("p-denied-deny", [("Deny", ["*"], ["*"], {})]),
        ],
    ),
    "iam-denied": (
        "AWSRole",
        [
            ("p-iamd-allow", [("Allow", ["iam:*"], ["*"], {})]),
            ("p-iamd-deny", [("Deny", ["iam:*"], ["*"], {})]),
        ],
    ),
    "conditional-deny": (
        "AWSRole",
        [
            ("p-cd-allow", [("Allow", ["*"], ["*"], {})]),
            (
                "p-cd-deny",
                [("Deny", ["*"], ["*"], {"condition": '[{"Bool": {"x": "true"}}]'})],
            ),
        ],
    ),
    "partly-denied-admin": (
        "AWSRole",
        [
            ("p-pd-allow", [("Allow", ["*"], ["*"], {})]),
            ("p-pd-deny", [("Deny", ["s3:*"], ["*"], {})]),
        ],
    ),
    "notaction-deny": (
        "AWSRole",
        [
            ("p-nad-allow", [("Allow", ["*"], ["*"], {})]),
            ("p-nad-deny", [("Deny", None, ["*"], {"notaction": ["s3:Get*"]})]),
        ],
    ),
    "notresource-deny": (
        "AWSRole",
        [
            ("p-nrd-allow", [("Allow", ["*"], ["*"], {})]),
            (
                "p-nrd-deny",
                [
                    (
                        "Deny",
                        ["s3:DeleteBucket"],
                        None,
                        {"notresource": ["arn:aws:s3:::x"]},
                    )
                ],
            ),
        ],
    ),
    "scoped-deny": (
        "AWSRole",
        [
            ("p-sd-allow", [("Allow", ["*"], ["*"], {})]),
            ("p-sd-deny", [("Deny", ["*"], ["arn:aws:s3:::x"], {})]),
        ],
    ),
    "empty-condition-deny": (
        "AWSRole",
        [
            ("p-ecd-allow", [("Allow", ["*"], ["*"], {})]),
            ("p-ecd-deny", [("Deny", ["*"], ["*"], {"condition": "[{}]"})]),
        ],
    ),
    "stale-statement": (
        "AWSRole",
        [
            (
                "p-stale",
                [("Allow", ["*"], ["*"], {"lastupdated": TEST_UPDATE_TAG - 1})],
            )
        ],
    ),
    "stale-deny": (
        "AWSRole",
        [
            ("p-stale-deny-allow", [("Allow", ["*"], ["*"], {})]),
            (
                "p-stale-deny",
                [("Deny", ["*"], ["*"], {"lastupdated": TEST_UPDATE_TAG - 1})],
            ),
        ],
    ),
    "local-admin-name": ("AWSRole", [(LOCAL_ADMIN_NAME_ARN, [])]),
    "no-policy": ("AWSRole", []),
    "admin-group": ("AWSGroup", [("p-group", [("Allow", ["*"], ["*"], {})])]),
    "group-member": ("AWSUser", []),
    "plain-group": ("AWSGroup", []),
    "plain-member": ("AWSUser", []),
    "deny-group": ("AWSGroup", [("p-dg", [("Deny", ["*"], ["*"], {})])]),
    "denied-member": ("AWSUser", [("p-dm", [("Allow", ["*"], ["*"], {})])]),
}


def _arn(name: str, label: str) -> str:
    kind = {"AWSRole": "role", "AWSUser": "user", "AWSGroup": "group"}[label]
    return f"{_PREFIX}:{kind}/{name}"


def _seed(neo4j_session) -> None:
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    create_test_account(neo4j_session, OTHER_ACCOUNT_ID, TEST_UPDATE_TAG)
    for name, (label, policies) in _PRINCIPALS.items():
        arn = _arn(name, label)
        neo4j_session.run(
            f"""
            MATCH (a:AWSAccount {{id: $account}})
            CREATE (a)-[:RESOURCE]->(p:{label}:AWSPrincipal {{id: $arn, arn: $arn}})
            """,
            account=TEST_ACCOUNT_ID,
            arn=arn,
        )
        for policy_id, statements in policies:
            neo4j_session.run(
                """
                MATCH (p:AWSPrincipal {arn: $arn})
                MERGE (pol:AWSPolicy {id: $policy_id})
                ON CREATE SET pol.arn = CASE WHEN $policy_id STARTS WITH 'arn:'
                                             THEN $policy_id END
                MERGE (p)-[:POLICY]->(pol)
                """,
                arn=arn,
                policy_id=policy_id,
            )
            for index, (effect, actions, resources, extra) in enumerate(statements):
                neo4j_session.run(
                    """
                    MATCH (pol:AWSPolicy {id: $policy_id})
                    CREATE (pol)-[:STATEMENT]->(:AWSPolicyStatement {
                        id: $policy_id + '/statement/' + toString($index),
                        effect: $effect, action: $actions, resource: $resources,
                        condition: $condition, notaction: $notaction,
                        notresource: $notresource, lastupdated: $lastupdated
                    })
                    """,
                    policy_id=policy_id,
                    index=index,
                    effect=effect,
                    actions=actions,
                    resources=resources,
                    condition=extra.get("condition"),
                    notaction=extra.get("notaction"),
                    notresource=extra.get("notresource"),
                    lastupdated=extra.get("lastupdated", TEST_UPDATE_TAG),
                )
    for member, group in (
        ("group-member", "admin-group"),
        ("plain-member", "plain-group"),
        ("denied-member", "deny-group"),
    ):
        neo4j_session.run(
            """
            MATCH (u:AWSUser {arn: $user}), (g:AWSGroup {arn: $group})
            CREATE (u)-[:MEMBER_OF]->(g)
            """,
            user=_arn(member, "AWSUser"),
            group=_arn(group, "AWSGroup"),
        )
    # A principal in another account: the scoped job must not touch it.
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account})
        CREATE (a)-[:RESOURCE]->(p:AWSRole:AWSPrincipal {
            id: $arn, arn: $arn, is_admin: 'untouched'
        })
        MERGE (pol:AWSPolicy {id: 'p-star'})
        MERGE (p)-[:POLICY]->(pol)
        """,
        account=OTHER_ACCOUNT_ID,
        arn=f"arn:aws:iam::{OTHER_ACCOUNT_ID}:role/other-admin",
    )


def _flags(neo4j_session) -> dict[str, tuple]:
    result = neo4j_session.run(
        """
        MATCH (:AWSAccount {id: $account})-[:RESOURCE]->(p:AWSPrincipal)
        RETURN p.arn AS arn, p.is_admin AS is_admin,
               p.has_high_privileges AS high
        """,
        account=TEST_ACCOUNT_ID,
    )
    return {
        record["arn"].split("/")[-1]: (record["is_admin"], record["high"])
        for record in result
    }


def _run(neo4j_session, update_tag=TEST_UPDATE_TAG) -> None:
    run_typed_analysis_job(
        AWS_IAM_PRINCIPAL_PRIVILEGES,
        neo4j_session,
        {"UPDATE_TAG": update_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )


@pytest.fixture
def seeded_graph(neo4j_session):
    _seed(neo4j_session)
    yield
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def test_privilege_analysis_sets_admin_and_high_privilege_flags(
    neo4j_session, seeded_graph
):
    # Act
    _run(neo4j_session)

    # Assert
    assert _flags(neo4j_session) == {
        "star-admin": (True, True),
        "colon-admin": (True, True),
        "iam-full": (None, True),
        "sts-full": (None, True),
        "managed-admin": (True, True),
        # The managed-policy match works in every partition.
        "gov-managed-admin": (True, True),
        "gov-managed-iam": (None, True),
        # IAM action names are not case-sensitive.
        "mixed-case-iam": (None, True),
        "scoped-star": (None, None),
        "read-only": (None, None),
        # Conservative: a condition, NotAction or NotResource never proves admin.
        "conditional-admin": (None, None),
        "notaction-admin": (None, None),
        "notresource-admin": (None, None),
        # An unconditional Deny of the same scope cancels the grant.
        "denied-admin": (None, None),
        "iam-denied": (None, None),
        # A conditional Deny may not apply, so the grant stands.
        "conditional-deny": (True, True),
        # Any unconditional Deny on every resource means the access is no longer
        # full, but what is left is still high privilege.
        "partly-denied-admin": (None, True),
        # A Deny with NotAction touches every scope.
        "notaction-deny": (None, None),
        # A Deny with NotResource counts as a Deny on every resource.
        "notresource-deny": (None, True),
        # A Deny on one resource does not cancel the grant.
        "scoped-deny": (True, True),
        # An empty Condition block limits nothing, so the Deny applies.
        "empty-condition-deny": (None, None),
        # An Allow that the current run did not load proves nothing.
        "stale-statement": (None, None),
        # A Deny counts whatever run loaded it.
        "stale-deny": (None, None),
        # Only the AWS managed policy matches, not a policy with the same name.
        "local-admin-name": (None, None),
        "no-policy": (None, None),
        "admin-group": (True, True),
        "group-member": (True, True),
        "plain-group": (None, None),
        "plain-member": (None, None),
        # A Deny in a group applies to the grant in the user's own policy.
        "deny-group": (None, None),
        "denied-member": (None, None),
    }
    other = neo4j_session.run(
        "MATCH (p:AWSRole {arn: $arn}) RETURN p.is_admin AS is_admin",
        arn=f"arn:aws:iam::{OTHER_ACCOUNT_ID}:role/other-admin",
    ).single()
    assert other["is_admin"] == "untouched"
    # The job never writes false: an unproven grant leaves the property unset.
    assert (
        neo4j_session.run(
            """
            MATCH (p:AWSPrincipal)
            WHERE p.is_admin = false OR p.has_high_privileges = false
            RETURN count(p) AS count
            """
        ).single()["count"]
        == 0
    )


def test_privilege_analysis_clears_flag_when_grant_is_removed(
    neo4j_session, seeded_graph
):
    # Arrange: a later sync loads every statement again and detaches one policy.
    _run(neo4j_session)
    neo4j_session.run(
        "MATCH (statement:AWSPolicyStatement) SET statement.lastupdated = $tag",
        tag=TEST_UPDATE_TAG + 1,
    )
    neo4j_session.run(
        "MATCH (:AWSRole {arn: $arn})-[r:POLICY]->() DELETE r",
        arn=_arn("star-admin", "AWSRole"),
    )

    # Act
    _run(neo4j_session, TEST_UPDATE_TAG + 1)

    # Assert
    flags = _flags(neo4j_session)
    assert flags["star-admin"] == (None, None)
    assert flags["colon-admin"] == (True, True)


def test_privilege_analysis_unsets_is_admin_when_only_high_privilege_remains(
    neo4j_session, seeded_graph
):
    # Arrange: a later sync loads every statement again, and an unconditional Deny
    # of one action now takes part of the role's admin access away.
    _run(neo4j_session)
    neo4j_session.run(
        "MATCH (statement:AWSPolicyStatement) SET statement.lastupdated = $tag",
        tag=TEST_UPDATE_TAG + 1,
    )
    neo4j_session.run(
        """
        MATCH (p:AWSRole {arn: $arn})
        CREATE (p)-[:POLICY]->(:AWSPolicy {id: 'p-deny-s3'})-[:STATEMENT]->(
            :AWSPolicyStatement {
                id: 'p-deny-s3/statement/0', effect: 'Deny',
                action: ['s3:DeleteBucket'], resource: ['*'], lastupdated: $tag
            }
        )
        """,
        arn=_arn("star-admin", "AWSRole"),
        tag=TEST_UPDATE_TAG + 1,
    )

    # Act
    _run(neo4j_session, TEST_UPDATE_TAG + 1)

    # Assert
    assert _flags(neo4j_session)["star-admin"] == (None, True)


def test_privilege_flags_survive_a_later_iam_load(neo4j_session, seeded_graph):
    """load() never writes the analysis-owned flags, so a re-sync keeps them."""
    # Arrange
    _run(neo4j_session)
    role_arn = _arn("star-admin", "AWSRole")

    # Act: the IAM sync loads the role again with no flag in its data.
    load_role_data(
        neo4j_session,
        [
            {
                "arn": role_arn,
                "roleid": "AROA00000000000000009",
                "name": "star-admin",
                "path": "/",
                "createdate": "2024-01-01",
                "createdate_dt": None,
                "account_id": TEST_ACCOUNT_ID,
            }
        ],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG + 1,
    )

    # Assert
    assert _flags(neo4j_session)["star-admin"] == (True, True)


E2E_USER_ARN = f"{_PREFIX}:user/e2e-member"
E2E_GROUP_ARN = f"{_PREFIX}:group/e2e-admins"
E2E_POLICY_ARN = f"{_PREFIX}:policy/e2e-policy"
_ADMIN_DOCUMENT = [{"Sid": "Admin", "Effect": "Allow", "Action": "*", "Resource": "*"}]
_READ_ONLY_DOCUMENT = [
    {"Sid": "ReadOnly", "Effect": "Allow", "Action": "s3:Get*", "Resource": "*"}
]


def _sync_iam(neo4j_session, policy_document, update_tag) -> None:
    """Run the IAM sync for one user in one group that holds one managed policy."""
    details = AccountAuthorizationDetails(
        user_inline_policies={E2E_USER_ARN: {}},
        user_managed_policies={E2E_USER_ARN: {}},
        group_inline_policies={E2E_GROUP_ARN: {}},
        group_managed_policies={E2E_GROUP_ARN: {E2E_POLICY_ARN: policy_document}},
        group_memberships={E2E_GROUP_ARN: [E2E_USER_ARN]},
        role_inline_policies={},
        role_managed_policies={},
        role_last_used={},
    )
    getters = {
        "get_account_authorization_details": details,
        "get_server_certificates": [],
        "get_saml_providers": [],
        "get_account_summary": {},
        "get_user_list_data": {
            "Users": [
                {
                    "Path": "/",
                    "UserName": "e2e-member",
                    "UserId": "AIDA00000000000000009",
                    "Arn": E2E_USER_ARN,
                    "CreateDate": datetime(2024, 1, 1),
                }
            ]
        },
        "get_group_list_data": {
            "Groups": [
                {
                    "Path": "/",
                    "GroupName": "e2e-admins",
                    "GroupId": "AGPA00000000000000009",
                    "Arn": E2E_GROUP_ARN,
                    "CreateDate": datetime(2024, 1, 1),
                }
            ]
        },
        "get_role_list_data": {"Roles": []},
        "get_user_access_keys_data": {},
        "get_mfa_devices": [],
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


def _e2e_flags(neo4j_session) -> set[tuple]:
    properties = ["arn", "is_admin", "has_high_privileges"]
    users = check_nodes(neo4j_session, "AWSUser", properties) or set()
    groups = check_nodes(neo4j_session, "AWSGroup", properties) or set()
    return users | groups


@pytest.fixture
def empty_account(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    yield
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def test_privilege_analysis_reads_what_the_iam_sync_loads(neo4j_session, empty_account):
    # Arrange
    _sync_iam(neo4j_session, _ADMIN_DOCUMENT, TEST_UPDATE_TAG)

    # Act
    _run(neo4j_session)

    # Assert: the group holds the policy, and the user holds it through the group.
    assert _e2e_flags(neo4j_session) == {
        (E2E_GROUP_ARN, True, True),
        (E2E_USER_ARN, True, True),
    }


def test_privilege_analysis_ignores_a_statement_the_policy_no_longer_holds(
    neo4j_session, empty_account
):
    # Arrange: the managed policy loses its admin statement between two syncs. The
    # sync keeps the old statement node, because cleanup_iam does not delete the
    # statements of a managed policy.
    _sync_iam(neo4j_session, _ADMIN_DOCUMENT, TEST_UPDATE_TAG)
    _run(neo4j_session)
    _sync_iam(neo4j_session, _READ_ONLY_DOCUMENT, TEST_UPDATE_TAG + 1)
    assert check_nodes(neo4j_session, "AWSPolicyStatement", ["id", "lastupdated"]) == {
        (f"{E2E_POLICY_ARN}/statement/Admin", TEST_UPDATE_TAG),
        (f"{E2E_POLICY_ARN}/statement/ReadOnly", TEST_UPDATE_TAG + 1),
    }

    # Act
    _run(neo4j_session, TEST_UPDATE_TAG + 1)

    # Assert
    assert _e2e_flags(neo4j_session) == {
        (E2E_GROUP_ARN, None, None),
        (E2E_USER_ARN, None, None),
    }
