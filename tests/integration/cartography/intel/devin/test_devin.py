import json
from urllib.parse import urlsplit

import pytest
import requests

from cartography.config import Config
from cartography.intel.devin import start_devin_ingestion
from tests.integration.util import check_nodes

API = "https://api.example.invalid"
BASE = "/v3/enterprise"
ORGS = f"{BASE}/organizations"
CONNS = f"{BASE}/git-providers/connections"
GRANTS = f"{ORGS}/org-a/git-providers/permissions"
SERVICE_USERS = f"{ORGS}/org-a/members/service-users"
DIRECT = {"role_id": "reader", "role_type": "org", "role_name": "Reader"}
INHERITED = {"role_id": "developer", "role_type": "org", "role_name": "Developer"}
ENTERPRISE_ROLE = {
    "role_id": "reader",
    "role_type": "enterprise",
    "role_name": "Reader",
}


def inventory():
    def repo(connection):
        return {
            "git_connection_id": connection,
            "provider_repository_id": "repo-1",
            "repo_path": "team/repo",
            "repo_full_name": "team/repo",
        }

    def grant(permission, read_only):
        return {
            "git_permission_id": permission,
            "git_connection_id": "connection-1",
            "repo_path": "team/repo",
            "read_only": read_only,
        }

    result = {
        ORGS: [{"org_id": f"org-{suffix}", "name": suffix} for suffix in ("a", "b")],
        f"{BASE}/roles": [DIRECT, INHERITED, ENTERPRISE_ROLE],
        f"{BASE}/members/users": [
            {"user_id": "user", "role_assignments": [{"role": ENTERPRISE_ROLE}]}
        ],
        f"{BASE}/members/idp-users": [],
        f"{BASE}/members/idp-groups": [],
        f"{BASE}/members/service-users": [],
        CONNS: [
            {
                "git_connection_id": connection,
                "host": "git.example.invalid",
                "git_provider_type": "github_app",
                "name": None,
            }
            for connection in ("connection-1", "connection-2")
        ],
        f"{CONNS}/connection-1/repositories": [repo("connection-1")],
        f"{CONNS}/connection-2/repositories": [repo("connection-2")],
        GRANTS: [
            grant("read", True),
            grant("write", False),
            {
                "git_permission_id": "prefix",
                "git_connection_id": "connection-1",
                "group_prefix": "team",
                "read_only": True,
            },
        ],
        f"{ORGS}/org-b/git-providers/permissions": [],
    }
    for org in ("org-a", "org-b"):
        root = f"{ORGS}/{org}/members"
        result[f"{root}/users"] = [
            {"user_id": "user", "role_assignments": [{"role": DIRECT, "org_id": org}]}
        ]
        result[f"{root}/idp-users"] = [
            {
                "user_id": "user",
                "idp_role_assignments": [
                    {"idp_group_name": "group", "role": INHERITED, "org_id": org}
                ],
            }
        ]
        result[f"{root}/idp-groups"] = [
            {
                "idp_group_name": "group",
                "role_assignments": [{"role": INHERITED, "org_id": org}],
            }
        ]
        result[f"{root}/service-users"] = [
            {
                "service_user_id": "svc",
                "role_assignments": [{"role": DIRECT, "org_id": org}],
            }
        ]
    return result


@pytest.fixture
def api(neo4j_session, monkeypatch):
    rows = inventory()

    def get(self, url, *, params, **kwargs):
        assert urlsplit(url).netloc == urlsplit(API).netloc
        items = rows[urlsplit(url).path]
        if isinstance(items, dict):
            items = items[params.get("after")]
        if isinstance(items, requests.Timeout):
            raise items
        if isinstance(items, int):
            status, body = items, {}
        elif isinstance(items, dict):
            status, body = 200, items
        else:
            status, body = 200, {"items": items, "has_next_page": False}
        response = requests.Response()
        response.url = url
        response.status_code = status
        response._content = json.dumps(body).encode()
        return response

    def run(enterprise, update_tag):
        start_devin_ingestion(
            neo4j_session,
            Config(
                neo4j_uri=None,
                update_tag=update_tag,
                devin_api_url=API,
                devin_api_key="synthetic-token",
                devin_enterprise_id=enterprise,
            ),
        )

    monkeypatch.setattr(requests.Session, "get", get)
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    return run, rows


def test_scoped_memberships_and_repository_grants(neo4j_session, api):
    # Arrange
    run, _ = api

    # Act
    run("tenant-a", 100)

    # Assert
    assert check_nodes(neo4j_session, "DevinOrganization", ["org_id"]) == {
        ("org-a",),
        ("org-b",),
    }
    assert {
        tuple(row.values())
        for row in neo4j_session.run(
            "MATCH (p)-[:HAS_MEMBERSHIP]->(m:DevinMembership)-[:HAS_ROLE]->(r:DevinRole) "
            "OPTIONAL MATCH (o:DevinOrganization)-[:RESOURCE]->(m) "
            "OPTIONAL MATCH (m)-[:VIA_IDP_GROUP]->(g:DevinIdpGroup) "
            "RETURN o.org_id, m.source, coalesce(p.user_id, p.service_user_id), "
            "r.role_type, r.role_id, g.org_id",
        )
    } == {
        (None, "direct", "user", "enterprise", "reader", None),
        *((org, "direct", "user", "org", "reader", None) for org in ("org-a", "org-b")),
        *(
            (org, "service_user", "svc", "org", "reader", None)
            for org in ("org-a", "org-b")
        ),
        *((org, "idp", "user", "org", "developer", org) for org in ("org-a", "org-b")),
    }
    assert {
        tuple(row.values())
        for row in neo4j_session.run(
            "MATCH (o:DevinOrganization)-[:RESOURCE]->(p:DevinRepositoryGrant)"
            "-[:USES_GIT_CONNECTION]->(c:DevinGitConnection) "
            "OPTIONAL MATCH (p)-[:GRANTS_REPOSITORY]->(r:DevinRepository)"
            "-[:USES_GIT_CONNECTION]->(rc:DevinGitConnection) "
            "RETURN o.org_id, p.git_permission_id, p.read_only, c.git_connection_id, rc.git_connection_id, r.repo_path",
        )
    } == {
        ("org-a", "read", True, "connection-1", "connection-1", "team/repo"),
        ("org-a", "write", False, "connection-1", "connection-1", "team/repo"),
        ("org-a", "prefix", True, "connection-1", None, None),
    }


def scoped_records(neo4j_session, enterprise):
    org = f"{enterprise}/org/org-a"
    rows = neo4j_session.run(
        "MATCH (n) WHERE n.id STARTS WITH $scope AND "
        "(n:DevinRepositoryGrant OR (n:DevinMembership AND n.source = 'service_user')) "
        "OPTIONAL MATCH (n)-[r]-(other) "
        "RETURN n.id AS id, n.read_only AS read_only, collect([type(r), other.id]) AS edges",
        scope=f"{org}/",
    )
    return {
        row["id"]: (row["read_only"], {tuple(edge) for edge in row["edges"]})
        for row in rows
    }


def expected_records(enterprise):
    org = f"{enterprise}/org/org-a"
    attached = {("RESOURCE", enterprise), ("RESOURCE", org)}
    connection = {("USES_GIT_CONNECTION", f"{enterprise}/connection-1")}
    repository = {("GRANTS_REPOSITORY", f"{enterprise}/connection-1/repo-1")}
    return {
        f"{org}/service_user/svc/": (
            None,
            attached
            | {
                ("HAS_ROLE", f"{enterprise}/org/reader"),
                ("HAS_MEMBERSHIP", f"{enterprise}/service_user/svc"),
            },
        ),
        f"{org}/read": (True, attached | connection | repository),
        f"{org}/write": (False, attached | connection | repository),
        f"{org}/prefix": (True, attached | connection),
    }


@pytest.mark.parametrize(
    "endpoint", [SERVICE_USERS, GRANTS], ids=["service-users", "git-grants"]
)
@pytest.mark.parametrize(
    ("first_page", "status"),
    [
        (True, None),
        (True, 404),
        (False, 403),
        (False, 200),
    ],
    ids=["timeout", "not-found", "denied-after-page", "truncated-after-page"],
)
def test_cleanup_requires_complete_enterprise_snapshot(
    neo4j_session, api, endpoint, first_page, status
):
    # Arrange
    run, rows = api
    run("tenant-a", 100)
    run("tenant-b", 200)
    assert scoped_records(neo4j_session, "tenant-a") == expected_records("tenant-a")
    assert scoped_records(neo4j_session, "tenant-b") == expected_records("tenant-b")
    rows[ORGS][0]["name"] = "Updated before failed read"
    fallback_rows = rows[endpoint]
    rows[SERVICE_USERS] = []
    rows[GRANTS] = []
    if status is None:
        error = requests.Timeout
        outcome = requests.Timeout("read timed out")
    elif status == 200:
        error = ValueError
        outcome = {"items": [], "has_next_page": False, "total": 2}
    else:
        error = requests.HTTPError
        outcome = status
    rows[endpoint] = (
        {None: outcome}
        if first_page
        else {
            None: {
                "items": fallback_rows[:1],
                "has_next_page": True,
                "end_cursor": "next",
                "total": 2,
            },
            "next": outcome,
        }
    )

    # Act and assert
    with pytest.raises(error) as exc:
        run("tenant-a", 300)
    if status in (403, 404):
        assert exc.value.response.status_code == status
        assert urlsplit(exc.value.response.url).path == endpoint
    if status == 200:
        assert str(exc.value) == "Incomplete Devin collection"
    assert neo4j_session.run(
        "MATCH (o:DevinOrganization {id: 'tenant-a/org/org-a'}) RETURN o.name, o.lastupdated",
    ).single().values() == ["Updated before failed read", 300]
    assert scoped_records(neo4j_session, "tenant-a") == expected_records("tenant-a")
    assert scoped_records(neo4j_session, "tenant-b") == expected_records("tenant-b")

    # Arrange
    rows[SERVICE_USERS] = []
    rows[GRANTS] = [{**inventory()[GRANTS][0], "read_only": False}]
    rows[f"{ORGS}/org-a/members/users"][0]["role_assignments"] = [
        {"role": INHERITED, "org_id": "org-a"},
    ]
    expected_b = expected_records("tenant-b")
    read_grant = "tenant-b/org/org-a/read"

    # Act
    run("tenant-b", 400)

    # Assert
    assert scoped_records(neo4j_session, "tenant-a") == expected_records("tenant-a")
    assert scoped_records(neo4j_session, "tenant-b") == {
        read_grant: (False, expected_b[read_grant][1]),
    }
    assert {
        tuple(row.values())
        for row in neo4j_session.run(
            "MATCH (t:DevinEnterprise)-[:RESOURCE]->"
            "(m:DevinMembership {org_id: 'org-a', source: 'direct'})"
            "-[:HAS_ROLE]->(r:DevinRole) RETURN t.id, r.role_id",
        )
    } == {("tenant-a", "reader"), ("tenant-b", "developer")}
