import json
import logging
from unittest.mock import patch
from urllib.parse import parse_qs
from urllib.parse import urlsplit

import pytest
import requests

import cartography.intel.hex
import cartography.intel.ontology.users
from cartography.intel.hex.client import HexAPIError
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

WORKSPACE_A = "workspace-a"
WORKSPACE_B = "workspace-b"
API_TOKEN = "hxtw_fixture"
API_ORIGIN = "https://fixture.hex.tech"
API_URL = f"{API_ORIGIN}/api/v1"
TOP_LEVEL_SECRET = "hex-fixture-password-do-not-store"
NESTED_SECRET = "hex-fixture-token-do-not-store"
CREATED_AT = "2024-01-01T00:00:00.000Z"

USER_IDS = ("user-kept", "user-revoked", "user-stale")
GROUP_IDS = ("group-kept", "group-stale")
CONNECTION_IDS = ("connection-kept", "connection-stale")
SEED_MEMBERSHIPS = (
    ("group-kept", "user-kept"),
    ("group-kept", "user-revoked"),
    ("group-stale", "user-stale"),
)


def _page(values, after=None):
    return {"values": values, "pagination": {"before": None, "after": after}}


def _routes(workspace, *, pruned=False):
    groups = GROUP_IDS[:-1] if pruned else GROUP_IDS
    connections = CONNECTION_IDS[:-1] if pruned else CONNECTION_IDS
    group_access = {
        "connection-kept": "NONE" if pruned else "QUERY",
        "connection-stale": "VIEW_RESULTS",
    }
    users = {
        user: {
            "id": user,
            "name": user,
            "email": f"{workspace}-{user}@example.com",
            "role": "MEMBER",
            "lastLoginDate": None,
        }
        for user in (USER_IDS[:-1] if pruned else USER_IDS)
    }
    group_records = [
        {"id": group, "name": f"{workspace} {group}", "createdAt": CREATED_AT}
        for group in groups
    ]
    routes = {
        ("users/me", None, None): {"org": {"id": workspace}},
        ("users", None, None): _page(list(users.values())),
        ("groups", None, None): _page(group_records),
        **{(f"groups/{group['id']}", None, None): group for group in group_records},
        ("users", "group-kept", None): _page(
            [users["user-kept"]],
            after=None if pruned else "member-page-2",
        ),
        ("data-connections", None, None): _page(
            [
                {
                    "id": conn,
                    "name": f"{workspace} {conn}",
                    "type": "postgres",
                    "sharing": {
                        "workspace": {
                            "public": "NONE",
                            "guests": "NONE",
                            "members": "QUERY",
                        },
                        "groups": [
                            {"group": group_records[0], "access": group_access[conn]}
                        ],
                    },
                    "password": TOP_LEVEL_SECRET,
                    "config": {"credentials": {"accessToken": NESTED_SECRET}},
                }
                for conn in connections
            ],
        ),
    }
    if not pruned:
        routes["users", "group-kept", "member-page-2"] = _page([users["user-revoked"]])
        routes["users", "group-stale", None] = _page([users["user-stale"]])
    return routes


def _sync(neo4j_session, workspace, tag, routes):
    def get(url, *, params=None, **kwargs):
        parsed = urlsplit(url)
        assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}".startswith(
            f"{API_URL}/",
        ), url
        path = parsed.path.removeprefix(f"{urlsplit(API_URL).path}/")
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        query.update(params or {})
        payload = routes[path, query.get("groupId"), query.get("after")]
        if isinstance(payload, Exception):
            raise payload
        response = requests.Response()
        response.url = url
        response.status_code = payload if isinstance(payload, int) else 200
        response.encoding = "utf-8"
        response._content = json.dumps(payload).encode()
        return response

    with (
        patch.object(requests.Session, "get", side_effect=get),
        patch.object(
            requests.Session,
            "send",
            side_effect=AssertionError("Unexpected live request"),
        ),
    ):
        cartography.intel.hex.sync(
            neo4j_session,
            API_TOKEN,
            workspace,
            tag,
            api_url=API_ORIGIN,
        )


def _assert_graph(neo4j_session, tags, scopes):
    assert check_nodes(neo4j_session, "HexWorkspace", ["id", "lastupdated"]) == {
        (workspace, tag) for workspace, tag in tags.items()
    }
    for label, ids in (
        ("HexUser", USER_IDS),
        ("HexGroup", GROUP_IDS),
        ("HexDataConnection", CONNECTION_IDS),
    ):
        expected = {
            (workspace, provider_id)
            for workspace, include_stale in scopes.items()
            for provider_id in (ids if include_stale else ids[:-1])
        }
        assert check_nodes(
            neo4j_session,
            label,
            ["id", "provider_id", "lastupdated"],
        ) == {
            (f"{workspace}/{provider_id}", provider_id, tags[workspace])
            for workspace, provider_id in expected
        }
        assert check_rels(
            neo4j_session,
            "HexWorkspace",
            "id",
            label,
            "id",
            "RESOURCE",
        ) == {
            (workspace, f"{workspace}/{provider_id}")
            for workspace, provider_id in expected
        }
    assert check_rels(
        neo4j_session,
        "HexUser",
        "id",
        "HexGroup",
        "id",
        "MEMBER_OF",
    ) == {
        (f"{workspace}/{user}", f"{workspace}/{group}")
        for workspace, include_stale in scopes.items()
        for group, user in (SEED_MEMBERSHIPS if include_stale else SEED_MEMBERSHIPS[:1])
    }

    grants = neo4j_session.run(
        """
        MATCH (g:HexGroup)-[r:CAN_ACCESS]->(c:HexDataConnection)
        RETURN g.id, c.id, r.access, r.lastupdated
        """
    )
    assert {tuple(record) for record in grants} == {
        (f"{workspace}/group-kept", f"{workspace}/{conn}", access, tags[workspace])
        for workspace, include_stale in scopes.items()
        if include_stale
        for conn, access in (
            ("connection-kept", "QUERY"),
            ("connection-stale", "VIEW_RESULTS"),
        )
    }


def _snapshot(neo4j_session, workspace):
    return (
        neo4j_session.run(
            """
            MATCH (n)
            WHERE n.id = $workspace OR n.id STARTS WITH $workspace + '/'
            RETURN labels(n) AS labels, properties(n) AS props ORDER BY n.id
            """,
            workspace=workspace,
        ).data(),
        neo4j_session.run(
            """
            MATCH (a)-[r]->(b)
            WHERE a.id = $workspace OR a.id STARTS WITH $workspace + '/'
               OR b.id = $workspace OR b.id STARTS WITH $workspace + '/'
            RETURN a.id AS source, b.id AS target, type(r) AS rel_type, properties(r) AS props
            ORDER BY source, target, rel_type, elementId(r)
            """,
            workspace=workspace,
        ).data(),
    )


def _assert_no_secrets(neo4j_session):
    graph_properties = repr(
        neo4j_session.run(
            """
            MATCH (n) RETURN properties(n) AS props
            UNION ALL
            MATCH ()-[r]->() RETURN properties(r) AS props
            """,
        ).data(),
    )
    assert TOP_LEVEL_SECRET not in graph_properties
    assert NESTED_SECRET not in graph_properties
    assert API_TOKEN not in graph_properties


@pytest.mark.parametrize(
    "outcome, expected_error",
    [
        pytest.param("empty", None, id="empty"),
        pytest.param("denied", "HTTP 403", id="denied"),
        pytest.param("timeout", "complete response", id="mid-listing-timeout"),
        pytest.param(
            "malformed-listing", "resource ID is invalid", id="malformed-listing"
        ),
        pytest.param(
            "unknown-grant-group",
            "group missing from the workspace listing",
            id="unknown-grant-group",
        ),
        pytest.param("malformed-members", "invalid listing", id="malformed-members"),
    ],
)
def test_hex_sync_reconciles_only_complete_workspaces(
    neo4j_session, outcome, expected_error
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    _sync(neo4j_session, WORKSPACE_A, 1, _routes(WORKSPACE_A))
    _sync(neo4j_session, WORKSPACE_B, 1, _routes(WORKSPACE_B))
    seeded = {WORKSPACE_A: True, WORKSPACE_B: True}
    _assert_graph(neo4j_session, {WORKSPACE_A: 1, WORKSPACE_B: 1}, seeded)
    assert check_nodes(neo4j_session, "HexUser", ["id", "email"]) == {
        (f"{workspace}/{user}", f"{workspace}-{user}@example.com")
        for workspace in seeded
        for user in USER_IDS
    }
    _assert_no_secrets(neo4j_session)
    a_before = _snapshot(neo4j_session, WORKSPACE_A)
    routes = _routes(WORKSPACE_A, pruned=True)
    connection_route = ("data-connections", None, None)
    if outcome == "empty":
        for path in ("users", "groups", "data-connections"):
            routes[path, None, None] = _page([])
    elif outcome == "denied":
        routes[connection_route] = 403
    elif outcome == "timeout":
        routes[connection_route]["pagination"]["after"] = "connection-page-2"
        routes["data-connections", None, "connection-page-2"] = requests.Timeout(
            "fixture timeout",
        )
    elif outcome == "unknown-grant-group":
        routes[connection_route]["values"][0]["sharing"]["groups"][0]["group"] = {
            "id": "absent"
        }
    elif outcome == "malformed-listing":
        routes[connection_route]["values"].append({"name": "missing an ID"})
    else:
        routes["users", "group-kept", None] = {
            "pagination": {"before": None, "after": None}
        }

    # Act
    _sync(neo4j_session, WORKSPACE_B, 2, _routes(WORKSPACE_B, pruned=True))

    # Assert
    assert _snapshot(neo4j_session, WORKSPACE_A) == a_before
    after_b = {WORKSPACE_A: True, WORKSPACE_B: False}
    _assert_graph(neo4j_session, {WORKSPACE_A: 1, WORKSPACE_B: 2}, after_b)

    # Arrange
    b_after = _snapshot(neo4j_session, WORKSPACE_B)

    # Act
    if outcome == "empty":
        _sync(neo4j_session, WORKSPACE_A, 2, routes)
    else:
        with pytest.raises(HexAPIError, match=expected_error):
            _sync(neo4j_session, WORKSPACE_A, 2, routes)

    # Assert
    if outcome == "empty":
        _assert_graph(
            neo4j_session,
            {WORKSPACE_A: 2, WORKSPACE_B: 2},
            {WORKSPACE_B: False},
        )
    else:
        assert _snapshot(neo4j_session, WORKSPACE_A) == a_before
        _assert_graph(neo4j_session, {WORKSPACE_A: 1, WORKSPACE_B: 2}, after_b)
    assert _snapshot(neo4j_session, WORKSPACE_B) == b_after
    _assert_no_secrets(neo4j_session)


@pytest.mark.parametrize(
    "unreported, revoked_access",
    [
        pytest.param(False, None, id="empty-list"),
        pytest.param(False, "NONE", id="none"),
        pytest.param(True, None, id="unreported"),
    ],
)
def test_hex_sync_cleans_grants_only_when_every_connection_reports_them(
    neo4j_session, caplog, unreported, revoked_access
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    _sync(neo4j_session, WORKSPACE_A, 1, _routes(WORKSPACE_A))
    _sync(neo4j_session, WORKSPACE_B, 1, _routes(WORKSPACE_B))
    _assert_graph(
        neo4j_session,
        {WORKSPACE_A: 1, WORKSPACE_B: 1},
        {WORKSPACE_A: True, WORKSPACE_B: True},
    )
    b_before = _snapshot(neo4j_session, WORKSPACE_B)
    routes = _routes(WORKSPACE_A)
    kept, revoked = routes["data-connections", None, None]["values"]
    if unreported:
        del kept["sharing"]
    if revoked_access is None:
        revoked["sharing"]["groups"] = []
    else:
        revoked["sharing"]["groups"][0]["access"] = revoked_access

    # Act
    with caplog.at_level(logging.WARNING, logger="cartography.intel.hex.graph"):
        _sync(neo4j_session, WORKSPACE_A, 2, routes)

    # Assert
    assert check_nodes(neo4j_session, "HexDataConnection", ["id", "lastupdated"]) == {
        (f"{workspace}/{conn}", tag)
        for workspace, tag in ((WORKSPACE_A, 2), (WORKSPACE_B, 1))
        for conn in CONNECTION_IDS
    }
    grants = neo4j_session.run(
        """
        MATCH (g:HexGroup)-[r:CAN_ACCESS]->(c:HexDataConnection)
        WHERE r._sub_resource_id = $workspace
        RETURN g.id, c.id, r.access, r.lastupdated
        """,
        workspace=WORKSPACE_A,
    )
    group = f"{WORKSPACE_A}/group-kept"
    if unreported:
        expected_grants = {
            (group, f"{WORKSPACE_A}/connection-kept", "QUERY", 1),
            (group, f"{WORKSPACE_A}/connection-stale", "VIEW_RESULTS", 1),
        }
    else:
        expected_grants = {(group, f"{WORKSPACE_A}/connection-kept", "QUERY", 2)}
    assert {tuple(record) for record in grants} == expected_grants
    assert ("skipping stale group grant cleanup" in caplog.text) is unreported
    assert _snapshot(neo4j_session, WORKSPACE_B) == b_before


def test_hex_users_and_groups_project_into_the_ontology(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    routes = _routes(WORKSPACE_A)
    del routes["users", None, None]["values"][-1]["email"]
    routes["groups/group-kept", None, None] = {"id": "group-kept"}
    _sync(neo4j_session, WORKSPACE_A, 1, routes)

    # Act
    cartography.intel.ontology.users.sync(neo4j_session, ["hex"], 1, {"UPDATE_TAG": 1})

    # Assert
    expected_accounts = {
        (f"{WORKSPACE_A}-{user}@example.com", f"{WORKSPACE_A}/{user}")
        for user in USER_IDS[:-1]
    }
    assert check_nodes(
        neo4j_session, "HexUser:UserAccount", ["_ont_email", "id"]
    ) == expected_accounts | {(None, f"{WORKSPACE_A}/{USER_IDS[-1]}")}
    assert (
        check_rels(
            neo4j_session,
            "User",
            "email",
            "HexUser",
            "id",
            "HAS_ACCOUNT",
        )
        == expected_accounts
    )
    assert check_nodes(neo4j_session, "HexGroup:UserGroup", ["id", "_ont_name"]) == {
        (f"{WORKSPACE_A}/{group}", f"{WORKSPACE_A} {group}") for group in GROUP_IDS
    }
