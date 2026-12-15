import pytest
import requests

from cartography.intel.fivetran.client import FivetranError
from cartography.intel.fivetran.governance import sync
from cartography.intel.ontology.users import sync as sync_users
from tests.data.fivetran.governance import account_payloads
from tests.data.fivetran.governance import mock_api
from tests.data.fivetran.governance import optional_payloads
from tests.data.fivetran.governance import SECRET_FIELDS
from tests.integration.util import check_nodes


def _nodes(session, account):
    return {
        (row["label"], row["id"], row["tag"])
        for row in session.run(
            "MATCH (:FivetranAccount {id: $account})-[:RESOURCE]->(n) "
            "UNWIND [label IN labels(n) WHERE label STARTS WITH 'Fivetran'] AS label "
            "RETURN label, n.id AS id, n.lastupdated AS tag",
            account=account,
        )
    }


def _edges(session):
    return {
        (row["start"], row["kind"], row["end"], row["label"], row["tag"], row["role"])
        for row in session.run(
            "MATCH (a)-[r]->(b) "
            "WHERE any(l IN labels(a) WHERE l STARTS WITH 'Fivetran') "
            "AND any(l IN labels(b) WHERE l STARTS WITH 'Fivetran') "
            "UNWIND [l IN labels(b) WHERE l STARTS WITH 'Fivetran'] AS label "
            "RETURN a.id AS start, type(r) AS kind, b.id AS end, label, r.lastupdated AS tag, r.role AS role",
        )
    }


def _expected_nodes(account, tag):
    return {
        ("FivetranUser", f"{account}/user", tag),
        ("FivetranRole", f"{account}/Account Reviewer", tag),
        ("FivetranGroup", f"{account}/group", tag),
        ("FivetranDestination", f"{account}/group", tag),
        ("FivetranConnection", f"{account}/connection", tag),
    }


def _expected_edges(account, tag):
    user, group, connection, role = (
        f"{account}/{name}"
        for name in ("user", "group", "connection", "Account Reviewer")
    )
    return {
        (account, "RESOURCE", resource, f"Fivetran{label}", tag, None)
        for resource, label in (
            (user, "User"),
            (group, "Group"),
            (group, "Destination"),
            (connection, "Connection"),
            (role, "Role"),
        )
    } | {
        (group, "RESOURCE", connection, "FivetranConnection", tag, None),
        (group, "RESOURCE", group, "FivetranDestination", tag, None),
        (user, "MEMBER_OF", group, "FivetranGroup", tag, "Destination Reviewer"),
        (user, "HAS_ROLE", role, "FivetranRole", tag, None),
        (connection, "CONNECTED_BY", user, "FivetranUser", tag, None),
    }


@pytest.mark.parametrize(
    "outcome", ["empty", "denied", "timeout", "malformed", "destinations_denied"]
)
def test_snapshot_failure_and_cleanup_are_account_scoped(
    neo4j_session, mocker, outcome
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    payloads = account_payloads("one")
    mock_api(mocker, payloads)
    sync(neo4j_session, "one", "key", "secret", 10)
    payloads.update(account_payloads("two"))
    sync(neo4j_session, "two", "key", "secret", 10)
    assert _nodes(neo4j_session, "one") == _expected_nodes("one", 10)
    assert _nodes(neo4j_session, "two") == _expected_nodes("two", 10)
    assert _edges(neo4j_session) == _expected_edges("one", 10) | _expected_edges(
        "two", 10
    )
    payloads.update(account_payloads("one"))
    listing = "/v1/groups/group/connections"
    if outcome == "empty":
        for path in ("/v1/groups", "/v1/users", "/v1/roles"):
            payloads[path] = {"items": []}
    elif outcome == "denied":
        payloads[listing] = 403
    elif outcome == "destinations_denied":
        payloads["/v1/destinations"] = 403
    else:
        payloads[listing]["next_cursor"] = "next"
        payloads[listing + "?cursor=next"] = (
            requests.Timeout() if outcome == "timeout" else {"items": [{}]}
        )

    # Act
    if outcome == "empty":
        sync(neo4j_session, "one", "key", "secret", 20)
    else:
        with pytest.raises(FivetranError):
            sync(neo4j_session, "one", "key", "secret", 20)
    payloads.update(account_payloads("two"))
    for path in (listing, "/v1/groups/group/users", "/v1/roles"):
        payloads[path] = {"items": []}
    sync(neo4j_session, "two", "key", "secret", 20)

    # Assert
    assert _nodes(neo4j_session, "one") == (
        set() if outcome == "empty" else _expected_nodes("one", 10)
    )
    assert _nodes(neo4j_session, "two") == {
        node
        for node in _expected_nodes("two", 20)
        if node[0] not in ("FivetranRole", "FivetranConnection")
    }
    two_edges = {
        ("two", "RESOURCE", "two/user", "FivetranUser", 20, None),
        ("two", "RESOURCE", "two/group", "FivetranGroup", 20, None),
        ("two", "RESOURCE", "two/group", "FivetranDestination", 20, None),
        ("two/group", "RESOURCE", "two/group", "FivetranDestination", 20, None),
    }
    assert _edges(neo4j_session) == two_edges | (
        set() if outcome == "empty" else _expected_edges("one", 10)
    )
    assert dict(
        neo4j_session.run(
            "MATCH (a:FivetranAccount) RETURN a.id, a.lastupdated"
        ).values()
    ) == {
        "one": 20 if outcome == "empty" else 10,
        "two": 20,
    }


def test_group_without_destination_syncs_and_drops_stale_destination(
    neo4j_session, mocker
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    payloads = account_payloads("tenant")
    mock_api(mocker, payloads)
    sync(neo4j_session, "tenant", "key", "secret", 10)
    payloads["/v1/destinations"] = {"items": []}

    # Act
    sync(neo4j_session, "tenant", "key", "secret", 20)

    # Assert
    assert _nodes(neo4j_session, "tenant") == {
        node
        for node in _expected_nodes("tenant", 20)
        if node[0] != "FivetranDestination"
    }
    assert _edges(neo4j_session) == {
        edge
        for edge in _expected_edges("tenant", 20)
        if edge[3] != "FivetranDestination"
    }


def test_graph_stores_only_allowlisted_metadata_and_links_canonical_user(
    neo4j_session, mocker
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    payloads = account_payloads("tenant")
    payloads["/v1/users"]["items"][0]["has_api_key"] = False
    payloads["/v1/groups/group/connections"]["items"][0].update(
        networking_method="PrivateLink",
        private_link_id="pl-1",
        proxy_agent_id="proxy-1",
        hybrid_deployment_agent_id="hybrid-1",
    )
    mock_api(mocker, payloads)

    # Act
    sync(neo4j_session, "tenant", "key", "secret", 10)
    sync_users(neo4j_session, ["fivetran"], 10, {"UPDATE_TAG": 10})

    # Assert
    rows = neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Fivetran') "
        "RETURN properties(n) AS props UNION ALL "
        "MATCH (:FivetranUser)-[r:MEMBER_OF]->(:FivetranGroup) RETURN properties(r) AS props",
    ).value("props")
    assert len(rows) == 7
    assert neo4j_session.run(
        "MATCH (c:FivetranConnection)-[:CONNECTED_BY]->(u:FivetranUser) "
        "RETURN u.has_api_key, c.networking_method, c.private_link_id, "
        "c.proxy_agent_id, c.hybrid_deployment_agent_id"
    ).values() == [[False, "PrivateLink", "pl-1", "proxy-1", "hybrid-1"]]
    assert all(
        SECRET_FIELDS.keys().isdisjoint(props) and "fixture-" not in repr(props)
        for props in rows
    )
    assert neo4j_session.run(
        "MATCH (:FivetranAccount:Tenant {id: 'tenant', _ont_name: 'TENANT'}) "
        "MATCH (u:User)-[:HAS_ACCOUNT]->(a:FivetranUser:UserAccount {id: 'tenant/user'}) "
        "RETURN u.email, a.email, a._ont_email, a.provider_id",
    ).values() == [
        ["tenant@example.test", "tenant@example.test", "tenant@example.test", "user"]
    ]


def test_optional_inventory_updates_and_preserves_incomplete_account(
    neo4j_session, mocker
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    payloads = optional_payloads("one")
    payloads["/v1/groups/group/connections"]["items"].append(
        {"id": "unassigned", "group_id": "group", "status": {}}
    )
    mock_api(mocker, payloads)
    # Act
    sync(neo4j_session, "one", "key", "secret", 10)
    payloads.update(optional_payloads("two"))
    sync(neo4j_session, "two", "key", "secret", 10)

    def optional_edges():
        return set(
            map(
                tuple,
                neo4j_session.run(
                    "MATCH (a)-[r]->(b) WHERE b:FivetranTeam OR b:FivetranGroupLogService "
                    "OR b:FivetranAccountLogService OR type(r) STARTS WITH 'HAS_TEAM_' "
                    "OR type(r) = 'HAS_DIRECT_CONNECTION_ROLE' "
                    "RETURN a.id, type(r), b.id, r.role, r.lastupdated"
                ).values(),
            )
        )

    def expected(account, tag):
        return {
            (account, "RESOURCE", f"{account}/team", None, tag),
            (account, "RESOURCE", f"{account}/group", None, tag),
            (f"{account}/user", "MEMBER_OF", f"{account}/team", "Team Member", tag),
            (
                f"{account}/team",
                "HAS_TEAM_GROUP_ROLE",
                f"{account}/group",
                "Manage Destination",
                tag,
            ),
            (
                f"{account}/team",
                "HAS_TEAM_CONNECTION_ROLE",
                f"{account}/connection",
                "View Connection",
                tag,
            ),
            (
                f"{account}/user",
                "HAS_DIRECT_CONNECTION_ROLE",
                f"{account}/connection",
                "Manage Connection",
                tag,
            ),
            (f"{account}/group", "FORWARDS_LOGS_TO", f"{account}/group", None, tag),
        }

    # Assert
    assert optional_edges() == expected("one", 10) | expected("two", 10)
    assert ("FivetranConnection", "one/unassigned", 10) in _nodes(neo4j_session, "one")
    assert set(
        map(
            tuple,
            neo4j_session.run(
                "MATCH (n) WHERE n:FivetranGroupLogService OR n:FivetranAccountLogService "
                "RETURN n.id, n.service, n.enabled"
            ).values(),
        )
    ) == {
        (f"{account}/group", service, enabled)
        for account in ("one", "two")
        for service, enabled in (("cloudwatch", True), ("datadog_log", False))
    }
    assert all(
        SECRET_FIELDS.keys().isdisjoint(props) and "fixture-" not in repr(props)
        for props in neo4j_session.run(
            "MATCH (n) WHERE n:FivetranTeam OR n:FivetranGroupLogService OR n:FivetranAccountLogService "
            "RETURN properties(n) AS props"
        ).value("props")
    )

    # Arrange
    payloads.update(optional_payloads("one"))
    payloads["/v1/teams/team/connections"] = 403
    payloads["/v1/users/user/connections"] = 404
    payloads["/v1/external-logging"] = 403
    payloads["/v1/external-logging/account"] = 404
    payloads["/v1/groups/group/connections"] = {"items": []}
    # Act
    sync(neo4j_session, "one", "key", "secret", 20)

    # Assert
    assert optional_edges() == expected("one", 10) | expected("two", 10)
    assert neo4j_session.run(
        "MATCH (c:FivetranConnection) OPTIONAL MATCH (a:FivetranAccount)-[r:RESOURCE]->(c) "
        "RETURN c.id, c.lastupdated, a.id, r.lastupdated ORDER BY c.id"
    ).values() == [["one/connection", 10, "one", 10], ["two/connection", 10, "two", 10]]
    assert not any(
        start == "one/connection" and kind == "CONNECTED_BY"
        for start, kind, *_ in _edges(neo4j_session)
    )
    assert neo4j_session.run(
        "MATCH (a:FivetranAccount {id: 'one'}) "
        "RETURN a.lastupdated, a.team_access_collected, a.direct_connection_roles_collected, "
        "a.group_log_forwarding_collected, a.account_log_forwarding_collected"
    ).values() == [[20, False, False, False, False]]

    # Arrange
    payloads.update(optional_payloads("one"))
    for path in (
        "/v1/teams",
        "/v1/users/user/connections",
        "/v1/groups/group/connections",
        "/v1/external-logging",
    ):
        payloads[path] = {"items": []}
    payloads["/v1/external-logging/account"]["id"] = "replacement"
    payloads["/v1/external-logging/account"]["enabled"] = False
    # Act
    sync(neo4j_session, "one", "key", "secret", 30)

    # Assert
    assert check_nodes(neo4j_session, "FivetranConnection", ["id"]) == {
        ("two/connection",)
    }
    assert optional_edges() == expected("two", 10) | {
        ("one", "RESOURCE", "one/replacement", None, 30)
    }
    assert neo4j_session.run(
        "MATCH (:FivetranAccount {id: 'one'})-[:RESOURCE]->(n:FivetranAccountLogService) "
        "RETURN n.enabled"
    ).values() == [[False]]
