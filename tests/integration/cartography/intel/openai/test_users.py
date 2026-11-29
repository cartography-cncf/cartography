from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock
from unittest.mock import patch

import neo4j
import pytest
import requests

import cartography.intel.openai.users
import tests.data.openai.users
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "org-iwai3meew4phaeNgu8ae"


def _ensure_local_neo4j_has_test_users(neo4j_session):
    cartography.intel.openai.users.load_users(
        neo4j_session,
        tests.data.openai.users.OPENAI_USERS,
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.openai.users,
    "get",
    return_value=tests.data.openai.users.OPENAI_USERS,
)
def test_load_openai_users(mock_api, neo4j_session):
    """
    Ensure that users actually get loaded
    """
    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": "https://api.openai.com/v1",
        "ORG_ID": TEST_ORG_ID,
    }

    # Act
    cartography.intel.openai.users.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        TEST_ORG_ID,
    )

    # Assert Organization exists
    assert check_nodes(neo4j_session, "OpenAIOrganization", ["id"]) == {(TEST_ORG_ID,)}

    # Assert Users exist
    expected_nodes = {
        (
            "user-ou3doohoeX6xie1Quiem",
            "hjsimpson@simpson.corp",
        ),
        (
            "user-uJeighaeFair8shaa2av",
            "mbsimpson@simpson.corp",
        ),
    }
    assert check_nodes(neo4j_session, "OpenAIUser", ["id", "email"]) == expected_nodes

    # Assert users are linked to the correct org
    expected_rels = {
        (
            "user-ou3doohoeX6xie1Quiem",
            TEST_ORG_ID,
        ),
        (
            "user-uJeighaeFair8shaa2av",
            TEST_ORG_ID,
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "OpenAIUser",
            "id",
            "OpenAIOrganization",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )


@pytest.mark.parametrize("order", [("org-a", "org-b"), ("org-b", "org-a")])  # type: ignore[misc]
@patch.object(cartography.intel.openai.users, "get")
def test_shared_user_memberships(
    get_users: Mock, neo4j_session: neo4j.Session, order: tuple[str, str]
) -> None:
    # Arrange
    rows = {
        "org-a": {"id": "shared", "role": "reader", "added_at": 1700000000},
        "org-b": {"id": "shared", "role": "owner", "added_at": 1710000000},
    }
    query = """
        MATCH (org:OpenAIOrganization)-[r:RESOURCE]->(u:OpenAIUser{id: 'shared'})
        RETURN org.id, r.role, r.added_at, u.role, u.added_at ORDER BY org.id
    """

    def sync(org: str, present: bool, tag: int) -> None:
        get_users.return_value = [rows[org]] if present else []
        cartography.intel.openai.users.sync(
            neo4j_session,
            requests.Session(),
            {"ORG_ID": org, "BASE_URL": "", "UPDATE_TAG": tag},
            org,
        )

    # Act
    for org in order:
        sync(org, True, 1)

    # Assert: highest-privilege role (owner > reader) and earliest added_at win regardless of order.
    assert neo4j_session.run(query).values() == [
        ["org-a", "reader", 1700000000, "owner", 1700000000],
        ["org-b", "owner", 1710000000, "owner", 1700000000],
    ]

    # Act and assert: removing the owner org falls back to the remaining membership's values.
    sync("org-b", False, 2)
    assert neo4j_session.run(query).values() == [
        ["org-a", "reader", 1700000000, "reader", 1700000000]
    ]
    sync("org-a", False, 3)
    assert (
        neo4j_session.run("MATCH (u:OpenAIUser{id: 'shared'}) RETURN u").values() == []
    )


def test_concurrent_reconcile_with_different_update_tags(
    neo4j_url: str, neo4j_session: neo4j.Session
) -> None:
    # Arrange: seed 50 users shared across two orgs, then run overlapping syncs
    # with distinct UPDATE_TAGs where org-a drops half of the users while org-b
    # keeps all 50 as owners.
    user_ids = [f"concurrent-{i:02d}" for i in range(50)]
    kept_in_a = set(user_ids[25:])
    cartography.intel.openai.users.load_users(
        neo4j_session,
        [{"id": uid, "role": "reader", "added_at": 1700000000} for uid in user_ids],
        "parallel-a",
        1,
    )
    cartography.intel.openai.users.load_users(
        neo4j_session,
        [{"id": uid, "role": "owner", "added_at": 1710000000} for uid in user_ids],
        "parallel-b",
        1,
    )

    barrier = Barrier(2)
    with neo4j.GraphDatabase.driver(neo4j_url) as driver:

        def sync(org: str, ids: list[str], role: str, added_at: int, tag: int) -> None:
            with driver.session() as session:
                rows = [{"id": uid, "role": role, "added_at": added_at} for uid in ids]
                barrier.wait(timeout=30)
                cartography.intel.openai.users.load_users(session, rows, org, tag)
                cartography.intel.openai.users.cleanup(
                    session, {"ORG_ID": org, "UPDATE_TAG": tag}
                )

        # Act
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [
                pool.submit(
                    sync, "parallel-a", sorted(kept_in_a), "reader", 1700000000, 2
                ),
                pool.submit(sync, "parallel-b", user_ids, "owner", 1710000000, 3),
            ]
            for job in jobs:
                job.result()

    # Assert: all 50 users survive, org-a's dropped memberships are removed, and
    # compatibility fields reflect each user's remaining memberships deterministically.
    records = neo4j_session.run(
        """
        MATCH (u:OpenAIUser) WHERE u.id IN $ids
        OPTIONAL MATCH (org:OpenAIOrganization)-[m:RESOURCE]->(u)
        WITH u, org, m ORDER BY org.id
        RETURN u.id, u.role, u.added_at, collect([org.id, m.role]) ORDER BY u.id
        """,
        ids=user_ids,
    ).values()
    expected = [
        [
            uid,
            "owner",
            1700000000 if uid in kept_in_a else 1710000000,
            (
                [["parallel-a", "reader"], ["parallel-b", "owner"]]
                if uid in kept_in_a
                else [["parallel-b", "owner"]]
            ),
        ]
        for uid in sorted(user_ids)
    ]
    assert records == expected
