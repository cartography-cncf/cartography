import copy
from unittest.mock import patch

import pytest
import requests

import cartography.intel.datadog
from cartography.config import Config
from cartography.intel.datadog.util import DatadogIncompleteListError
from tests.data.datadog import api as fixtures
from tests.data.datadog.api import FakeDatadogAPI
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
SECOND_UPDATE_TAG = 223456789

DATADOG_LABELS = [
    "DatadogOrganization",
    "DatadogRole",
    "DatadogPermission",
    "DatadogUser",
    "DatadogServiceAccount",
    "DatadogTeam",
    "DatadogAuthNMapping",
    "DatadogAPIKey",
    "DatadogApplicationKey",
    "DatadogAccessToken",
    "DatadogAWSIntegration",
    "DatadogGCPIntegration",
    "DatadogAzureIntegration",
]

OPTIONAL_PATHS = (
    "/api/v2/team",
    "/api/v2/authn_mappings?resource_type=role",
    "/api/v2/api_keys",
    "/api/v2/application_keys",
    "/api/v2/personal_access_tokens",
    "/api/v2/integration/aws/accounts",
    "/api/v2/integration/gcp/accounts",
    "/api/v1/integration/azure",
)

USER_PROPERTIES = {
    "id",
    "provider_id",
    "status",
    "disabled",
    "created_at",
    "modified_at",
    "lastupdated",
    "firstseen",
}


def _config(update_tag: int) -> Config:
    return Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=update_tag,
        datadog_api_key="fake-api-key",
        datadog_app_key="fake-app-key",
        datadog_site="datadoghq.com",
    )


def _run(neo4j_session, fake_api: FakeDatadogAPI, update_tag: int) -> None:
    with patch.object(
        cartography.intel.datadog,
        "build_session",
        return_value=fake_api,
    ):
        cartography.intel.datadog.start_datadog_ingestion(
            neo4j_session,
            _config(update_tag),
        )


def _reset(neo4j_session) -> None:
    for label in DATADOG_LABELS:
        neo4j_session.run(f"MATCH (n:{label}) DETACH DELETE n")


def _count(neo4j_session, label: str, update_tag: int | None = None) -> int:
    query = f"MATCH (n:{label})"
    if update_tag is not None:
        query += " WHERE n.lastupdated = $tag"
    query += " RETURN count(n) AS c"
    return neo4j_session.run(query, tag=update_tag).single()["c"]


def _snapshot(neo4j_session) -> dict[str, set]:
    snapshot: dict[str, set] = {
        label: {
            record["id"]
            for record in neo4j_session.run(
                f"MATCH (n:{label}) RETURN coalesce(n.provider_id, n.id) AS id"
            )
        }
        for label in DATADOG_LABELS
    }
    snapshot["HAS_ROLE"] = {
        (record["a"], record["r"])
        for record in neo4j_session.run(
            "MATCH (a)-[:HAS_ROLE]->(r:DatadogRole) RETURN a.provider_id AS a, r.provider_id AS r",
        )
    }
    for rel in ("GRANTS", "ASSIGNS", "MEMBER_OF", "ADMIN_OF", "OWNED_BY", "CREATED"):
        snapshot[rel] = {
            (record["a"], record["b"], record["tag"])
            for record in neo4j_session.run(
                f"""
                MATCH (a)-[r:{rel}]->(b)
                WHERE any(label IN labels(a) + labels(b) WHERE label STARTS WITH 'Datadog')
                RETURN a.id AS a, b.id AS b, r.lastupdated AS tag
                """,
            )
        }
    snapshot["RESOURCE"] = {
        (record["org"], record["id"])
        for record in neo4j_session.run(
            "MATCH (o:DatadogOrganization)-[:RESOURCE]->(n) RETURN o.id AS org, n.id AS id",
        )
    }
    return snapshot


def _paginated_without(path: str, item_id: str) -> dict:
    paginated = copy.deepcopy(fixtures.PAGINATED_PATHS)
    paginated[path] = [item for item in paginated[path] if item["id"] != item_id]
    return paginated


def test_sync_datadog(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    fake_api = FakeDatadogAPI()

    # Act
    _run(neo4j_session, fake_api, TEST_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "DatadogOrganization",
        ["id", "name", "public_id", "api_base_url"],
    ) == {
        (fixtures.ORG_ID, "Example Corp", "abc123def", "https://api.datadoghq.com"),
    }
    assert check_nodes(neo4j_session, "DatadogRole", ["provider_id", "name"]) == {
        (fixtures.ADMIN_ROLE_ID, "Datadog Admin Role"),
        (fixtures.STANDARD_ROLE_ID, "Datadog Standard Role"),
        (fixtures.READ_ONLY_ROLE_ID, "Datadog Read Only Role"),
        (fixtures.AUDITOR_ROLE_ID, "Access auditor"),
    }
    auditor = neo4j_session.run(
        "MATCH (r:DatadogRole {provider_id: $id}) RETURN r.permissions AS p",
        id=fixtures.AUDITOR_ROLE_ID,
    ).single()["p"]
    assert auditor == [
        "api_keys_read",
        "org_app_keys_read",
        "perm-9999",
        "user_access_read",
    ]

    # Every page of users is read: 3 named people plus 230 generated users.
    assert _count(neo4j_session, "DatadogUser") == 3 + fixtures.GENERATED_USER_COUNT
    named_users = {
        row
        for row in check_nodes(
            neo4j_session,
            "DatadogUser",
            ["provider_id", "status", "disabled"],
        )
        if not row[0].startswith("user-gen-")
    }
    assert named_users == {
        (fixtures.ALICE_ID, "Active", False),
        (fixtures.BOB_ID, "Disabled", True),
        (fixtures.CAROL_ID, "Pending", False),
    }
    assert check_nodes(
        neo4j_session,
        "DatadogServiceAccount",
        ["provider_id", "name", "email", "disabled"],
    ) == {
        (fixtures.CI_SA_ID, "ci-deployer", "ci-deployer@example.com", False),
        (
            fixtures.CARTOGRAPHY_SA_ID,
            "cartography-readonly",
            "security@example.com",
            False,
        ),
    }
    # People carry no email, so they aren't mapped to the UserAccount ontology.
    assert _count(neo4j_session, "DatadogUser:UserAccount") == 0
    assert _count(neo4j_session, "DatadogServiceAccount:ServiceAccount") == 2
    assert _count(neo4j_session, "DatadogRole:PermissionRole") == 4

    user_roles = {
        row
        for row in check_rels(
            neo4j_session,
            "DatadogUser",
            "provider_id",
            "DatadogRole",
            "provider_id",
            "HAS_ROLE",
        )
        if not row[0].startswith("user-gen-")
    }
    assert user_roles == {
        (fixtures.ALICE_ID, fixtures.ADMIN_ROLE_ID),
        (fixtures.ALICE_ID, fixtures.READ_ONLY_ROLE_ID),
        (fixtures.BOB_ID, fixtures.STANDARD_ROLE_ID),
    }
    generated_memberships = neo4j_session.run(
        """
        MATCH (u:DatadogUser)-[:HAS_ROLE]->(:DatadogRole {provider_id: $role})
        WHERE u.provider_id STARTS WITH 'user-gen-'
        RETURN count(u) AS c
        """,
        role=fixtures.READ_ONLY_ROLE_ID,
    ).single()["c"]
    assert generated_memberships == fixtures.GENERATED_USER_COUNT
    assert check_rels(
        neo4j_session,
        "DatadogServiceAccount",
        "provider_id",
        "DatadogRole",
        "provider_id",
        "HAS_ROLE",
    ) == {
        (fixtures.CI_SA_ID, fixtures.STANDARD_ROLE_ID),
        (fixtures.CARTOGRAPHY_SA_ID, fixtures.AUDITOR_ROLE_ID),
    }

    resource_targets = neo4j_session.run(
        """
        MATCH (:DatadogOrganization {id: $org})-[:RESOURCE]->(n)
        RETURN count(n) AS c
        """,
        org=fixtures.ORG_ID,
    ).single()["c"]
    assert resource_targets == (
        4 + 3 + fixtures.GENERATED_USER_COUNT + 2 + 6 + 2 + 2 + 6 + 4
    )

    # The module sends only GET requests, never asks for related objects, and
    # reads only the documented access-governance endpoints.
    assert {method for method, _, _ in fake_api.requests} == {"GET"}
    assert not any("include" in params for _, _, params in fake_api.requests)
    assert {url for _, url, _ in fake_api.requests} == {
        f"{FakeDatadogAPI.base_url}{path}"
        for path in (
            "/api/v2/current_user",
            "/api/v2/roles",
            "/api/v2/permissions",
            "/api/v2/users",
            "/api/v2/team",
            f"/api/v2/team/{fixtures.PLATFORM_TEAM_ID}/memberships",
            f"/api/v2/team/{fixtures.SECURITY_TEAM_ID}/memberships",
            "/api/v2/team-hierarchy-links",
            "/api/v2/authn_mappings",
            "/api/v2/api_keys",
            "/api/v2/application_keys",
            "/api/v2/personal_access_tokens",
            "/api/v2/integration/aws/accounts",
            "/api/v2/integration/gcp/accounts",
            "/api/v1/integration/azure",
        )
    }


def test_sync_datadog_stores_no_profile_details(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    for record in neo4j_session.run(
        "MATCH (u:DatadogUser) RETURN properties(u) AS props",
    ):
        props = record["props"]
        assert {key for key in props if not key.startswith("_")} <= USER_PROPERTIES
        assert not set(fixtures.PROFILE_ATTRIBUTES) & set(props)
        for value in props.values():
            assert str(value) not in fixtures.PROFILE_SENTINELS


def test_sync_datadog_stores_no_human_email(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    # No property on any Datadog node or relationship, including derived
    # ontology fields, holds a person's address. Other modules' test data can
    # reuse the same example addresses, so the scan is limited to Datadog.
    records = neo4j_session.run(
        """
        MATCH (n)
        WHERE any(label IN labels(n) WHERE label STARTS WITH 'Datadog')
        RETURN properties(n) AS props
        UNION ALL
        MATCH (a)-[r]->(b)
        WHERE any(label IN labels(a) + labels(b) WHERE label STARTS WITH 'Datadog')
        RETURN properties(r) AS props
        """,
    ).data()
    assert records
    stored = " ".join(
        str(value) for record in records for value in record["props"].values()
    )
    for email in fixtures.HUMAN_EMAILS:
        assert email not in stored
    # Human memberships are keyed by the opaque Datadog user ID.
    assert check_rels(
        neo4j_session,
        "DatadogUser",
        "provider_id",
        "DatadogRole",
        "provider_id",
        "HAS_ROLE",
    ) >= {
        (fixtures.ALICE_ID, fixtures.ADMIN_ROLE_ID),
        (fixtures.BOB_ID, fixtures.STANDARD_ROLE_ID),
    }
    # Service accounts keep their notification address.
    assert check_nodes(neo4j_session, "DatadogServiceAccount", ["email"]) == {
        ("ci-deployer@example.com",),
        ("security@example.com",),
    }


def _org_graph(neo4j_session, org_id):
    return neo4j_session.run(
        """
        MATCH (o:DatadogOrganization {id: $org_id})-[resource:RESOURCE]->(n)
        OPTIONAL MATCH (n)-[membership:HAS_ROLE]->(r:DatadogRole)
        RETURN properties(o) AS org, properties(n) AS node,
               properties(resource) AS resource, properties(membership) AS membership,
               r.id AS role_id
        ORDER BY n.id, role_id
        """,
        org_id=org_id,
    ).data()


def _memberships(rows):
    return {
        (row["node"]["provider_id"], row["role_id"])
        for row in rows
        if row["membership"]
    }


def test_successful_org_rescan_does_not_prune_org_with_mid_listing_timeout(
    neo4j_session,
):
    # Arrange
    _reset(neo4j_session)
    successful_org_seed = fixtures.other_org_api()
    seed_users = successful_org_seed.paginated["/api/v2/users"]
    stale_user_id = "user-other-stale"
    seed_users.append(dict(seed_users[0], id=stale_user_id))
    _run(neo4j_session, successful_org_seed, TEST_UPDATE_TAG)
    assert any(
        user_id == stale_user_id
        for user_id, _ in _memberships(_org_graph(neo4j_session, fixtures.OTHER_ORG_ID))
    )
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    failed_org_before = _org_graph(neo4j_session, fixtures.ORG_ID)
    paginated = _paginated_without("/api/v2/users", fixtures.BOB_ID)
    paginated["/api/v2/roles"] = [
        role
        for role in paginated["/api/v2/roles"]
        if role["id"] != fixtures.AUDITOR_ROLE_ID
    ]
    failing_api = FakeDatadogAPI(
        paginated=paginated,
        failures={("/api/v2/users", 1): requests.ReadTimeout("synthetic timeout")},
    )
    successful_api = fixtures.other_org_api()
    successful_api.paginated["/api/v2/users"][0]["relationships"]["roles"]["data"] = []

    # Act
    _run(neo4j_session, successful_api, SECOND_UPDATE_TAG)
    with pytest.raises(requests.ReadTimeout, match="synthetic timeout"):
        _run(neo4j_session, failing_api, SECOND_UPDATE_TAG)

    # Assert
    assert any(row["membership"] for row in failed_org_before)
    assert _org_graph(neo4j_session, fixtures.ORG_ID) == failed_org_before
    successful_org = _org_graph(neo4j_session, fixtures.OTHER_ORG_ID)
    assert len(successful_org) == 2 + len(fixtures.PERMISSIONS)
    assert (stale_user_id,) not in check_nodes(
        neo4j_session,
        "DatadogUser",
        ["provider_id"],
    )
    assert all(
        row["resource"]["lastupdated"] == SECOND_UPDATE_TAG for row in successful_org
    )
    assert all(row["membership"] is None for row in successful_org)
    assert [
        params["page[number]"]
        for _, url, params in failing_api.requests
        if url.endswith("/api/v2/users")
    ] == [0, 1]


def test_role_id_collisions_and_revocations_are_org_scoped(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    other = fixtures.other_org_api()
    other.paginated = copy.deepcopy(fixtures.PAGINATED_PATHS)
    other.paginated["/api/v2/roles"][0]["attributes"]["name"] = "Other admin role"

    # Act
    _run(neo4j_session, other, SECOND_UPDATE_TAG)

    # Assert
    org_a = _org_graph(neo4j_session, fixtures.ORG_ID)
    org_b = _org_graph(neo4j_session, fixtures.OTHER_ORG_ID)

    for org_id, rows in [(fixtures.ORG_ID, org_a), (fixtures.OTHER_ORG_ID, org_b)]:
        edges = _memberships(rows)
        assert (fixtures.ALICE_ID, f"{org_id}/{fixtures.ADMIN_ROLE_ID}") in edges
        assert (fixtures.CI_SA_ID, f"{org_id}/{fixtures.STANDARD_ROLE_ID}") in edges
        assert all(role_id.startswith(f"{org_id}/") for _, role_id in edges)
    assert any(row["node"].get("name") == "Other admin role" for row in org_b)
    assert not any(row["node"].get("name") == "Other admin role" for row in org_a)

    # Arrange
    paginated = _paginated_without("/api/v2/users", fixtures.BOB_ID)
    paginated["/api/v2/roles"] = [
        role
        for role in paginated["/api/v2/roles"]
        if role["id"] != fixtures.AUDITOR_ROLE_ID
    ]
    for user in paginated["/api/v2/users"]:
        if user["id"] in {fixtures.ALICE_ID, fixtures.CI_SA_ID}:
            user["relationships"]["roles"]["data"] = [
                {"type": "roles", "id": fixtures.AUDITOR_ROLE_ID},
            ]

    # Act
    _run(neo4j_session, FakeDatadogAPI(paginated=paginated), SECOND_UPDATE_TAG + 1)

    # Assert
    rescanned = _org_graph(neo4j_session, fixtures.ORG_ID)
    assert {row["node"]["provider_id"] for row in rescanned} == {
        row["node"]["provider_id"] for row in org_a
    } - {fixtures.BOB_ID, fixtures.AUDITOR_ROLE_ID}
    assert _memberships(rescanned) == {
        edge
        for edge in _memberships(org_a)
        if edge[0] not in {fixtures.ALICE_ID, fixtures.CI_SA_ID, fixtures.BOB_ID}
        and edge[1] != f"{fixtures.ORG_ID}/{fixtures.AUDITOR_ROLE_ID}"
    }
    assert _org_graph(neo4j_session, fixtures.OTHER_ORG_ID) == org_b


def test_complete_resync_removes_stale_nodes(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    paginated = _paginated_without("/api/v2/users", fixtures.BOB_ID)
    paginated["/api/v2/roles"] = [
        role
        for role in paginated["/api/v2/roles"]
        if role["id"] != fixtures.AUDITOR_ROLE_ID
    ]
    for user in paginated["/api/v2/users"]:
        if user["id"] == fixtures.ALICE_ID:
            user["relationships"]["roles"]["data"] = [
                {"type": "roles", "id": fixtures.READ_ONLY_ROLE_ID},
            ]
        if user["id"] == fixtures.CARTOGRAPHY_SA_ID:
            user["relationships"]["roles"]["data"] = [
                {"type": "roles", "id": fixtures.READ_ONLY_ROLE_ID},
            ]

    # Act
    _run(neo4j_session, FakeDatadogAPI(paginated=paginated), SECOND_UPDATE_TAG)

    # Assert
    snapshot = _snapshot(neo4j_session)
    assert fixtures.BOB_ID not in snapshot["DatadogUser"]
    assert fixtures.ALICE_ID in snapshot["DatadogUser"]
    assert fixtures.AUDITOR_ROLE_ID not in snapshot["DatadogRole"]
    assert (fixtures.ALICE_ID, fixtures.ADMIN_ROLE_ID) not in snapshot["HAS_ROLE"]
    assert (fixtures.ALICE_ID, fixtures.READ_ONLY_ROLE_ID) in snapshot["HAS_ROLE"]
    assert (fixtures.CARTOGRAPHY_SA_ID, fixtures.READ_ONLY_ROLE_ID) in snapshot[
        "HAS_ROLE"
    ]
    assert _count(neo4j_session, "DatadogUser", TEST_UPDATE_TAG) == 0
    assert _count(neo4j_session, "DatadogRole", TEST_UPDATE_TAG) == 0


@pytest.mark.parametrize(
    "fake_api",
    [
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                failures={
                    ("/api/v2/users", 1): requests.ReadTimeout("synthetic timeout")
                },
            ),
            id="users-timeout-mid-listing",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                failures={("/api/v2/users", 0): 403},
            ),
            id="users-denied",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                failures={("/api/v2/users", 1): 403},
            ),
            id="users-denied-mid-listing",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                failures={("/api/v2/users", 2): 500},
            ),
            id="server-error-on-last-page",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                failures={("/api/v2/users", 1): 429},
            ),
            id="rate-limited-mid-listing",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                total_overrides={"/api/v2/users": 400},
            ),
            id="fewer-items-than-reported-total",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
                duplicate_pages={("/api/v2/users", 1)},
            ),
            id="page-shifted-during-listing",
        ),
        pytest.param(
            FakeDatadogAPI(
                paginated={**fixtures.PAGINATED_PATHS, "/api/v2/users": []},
            ),
            id="empty-user-listing",
        ),
    ],
)
def test_denied_failed_or_partial_user_listing_keeps_graph(neo4j_session, fake_api):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)

    # Act and assert
    with pytest.raises(
        (requests.HTTPError, requests.ReadTimeout, DatadogIncompleteListError)
    ):
        _run(neo4j_session, fake_api, SECOND_UPDATE_TAG)

    # Assert
    assert _snapshot(neo4j_session) == before
    assert fixtures.BOB_ID in before["DatadogUser"]
    assert _count(neo4j_session, "DatadogUser", SECOND_UPDATE_TAG) == 0
    assert _count(neo4j_session, "DatadogServiceAccount", SECOND_UPDATE_TAG) == 0


@pytest.mark.parametrize(
    "fake_api",
    [
        pytest.param(
            FakeDatadogAPI(
                paginated={**fixtures.PAGINATED_PATHS, "/api/v2/roles": []},
            ),
            id="empty-role-listing",
        ),
        pytest.param(
            FakeDatadogAPI(failures={("/api/v2/roles", 0): 403}),
            id="roles-denied",
        ),
        pytest.param(
            FakeDatadogAPI(failures={("/api/v2/permissions", 0): 403}),
            id="permissions-denied",
        ),
        pytest.param(
            FakeDatadogAPI(failures={("/api/v2/current_user", 0): 401}),
            id="credential-rejected",
        ),
    ],
)
def test_denied_or_empty_role_reads_keep_graph(neo4j_session, fake_api):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)

    # Act and assert
    with pytest.raises((requests.HTTPError, DatadogIncompleteListError)):
        _run(neo4j_session, fake_api, SECOND_UPDATE_TAG)

    # Assert
    assert _snapshot(neo4j_session) == before
    assert _count(neo4j_session, "DatadogRole", TEST_UPDATE_TAG) == 4
    assert _count(neo4j_session, "DatadogUser", TEST_UPDATE_TAG) == (
        3 + fixtures.GENERATED_USER_COUNT
    )


def test_cleanup_is_scoped_to_the_organization(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)

    # Act
    _run(neo4j_session, fixtures.other_org_api(), SECOND_UPDATE_TAG)

    # Assert
    assert check_nodes(neo4j_session, "DatadogOrganization", ["id"]) == {
        (fixtures.ORG_ID,),
        (fixtures.OTHER_ORG_ID,),
    }
    after = _snapshot(neo4j_session)
    assert before["DatadogUser"] <= after["DatadogUser"]
    assert before["DatadogRole"] <= after["DatadogRole"]
    assert before["HAS_ROLE"] <= after["HAS_ROLE"]
    assert _count(neo4j_session, "DatadogUser", TEST_UPDATE_TAG) == (
        3 + fixtures.GENERATED_USER_COUNT
    )
    assert check_rels(
        neo4j_session,
        "DatadogOrganization",
        "id",
        "DatadogUser",
        "provider_id",
        "RESOURCE",
    ) >= {(fixtures.OTHER_ORG_ID, "user-other-0001")}
    other_org_users = neo4j_session.run(
        """
        MATCH (:DatadogOrganization {id: $org})-[:RESOURCE]->(u:DatadogUser)
        RETURN count(u) AS c
        """,
        org=fixtures.OTHER_ORG_ID,
    ).single()["c"]
    assert other_org_users == 1


def test_sync_datadog_permissions_and_authn_mappings(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    assert (
        "perm-0002",
        "user_access_manage",
        "Access Management",
        "write",
        True,
    ) in check_nodes(
        neo4j_session,
        "DatadogPermission",
        ["provider_id", "name", "group_name", "display_type", "restricted"],
    )
    assert _count(neo4j_session, "DatadogPermission") == len(fixtures.PERMISSIONS)
    assert {
        perm
        for role, perm in check_rels(
            neo4j_session,
            "DatadogRole",
            "provider_id",
            "DatadogPermission",
            "name",
            "GRANTS",
        )
        if role == fixtures.AUDITOR_ROLE_ID
    } == {"user_access_read", "api_keys_read", "org_app_keys_read"}
    assert check_nodes(
        neo4j_session,
        "DatadogAuthNMapping",
        ["provider_id", "resource_type", "attribute_key", "attribute_value"],
    ) == {
        (fixtures.ROLE_MAPPING_ID, "role", "member-of", "Engineering"),
        (fixtures.TEAM_MAPPING_ID, "team", "member-of", "Platform"),
    }
    assert check_rels(
        neo4j_session,
        "DatadogAuthNMapping",
        "provider_id",
        "DatadogRole",
        "provider_id",
        "ASSIGNS",
    ) == {(fixtures.ROLE_MAPPING_ID, fixtures.STANDARD_ROLE_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogAuthNMapping",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "ASSIGNS",
    ) == {(fixtures.TEAM_MAPPING_ID, fixtures.PLATFORM_TEAM_ID)}


def test_sync_datadog_teams(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "DatadogTeam",
        ["provider_id", "name", "handle", "is_managed"],
    ) == {
        (fixtures.PLATFORM_TEAM_ID, "Platform", "platform", False),
        (fixtures.SECURITY_TEAM_ID, "Security", "security", True),
    }
    assert check_rels(
        neo4j_session,
        "DatadogUser",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "MEMBER_OF",
    ) == {
        (fixtures.ALICE_ID, fixtures.PLATFORM_TEAM_ID),
        (fixtures.GENERATED_MEMBER_ID, fixtures.PLATFORM_TEAM_ID),
    }
    assert check_rels(
        neo4j_session,
        "DatadogServiceAccount",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "MEMBER_OF",
    ) == {
        (fixtures.CI_SA_ID, fixtures.PLATFORM_TEAM_ID),
        (fixtures.CARTOGRAPHY_SA_ID, fixtures.SECURITY_TEAM_ID),
    }
    assert check_rels(
        neo4j_session,
        "DatadogUser",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "ADMIN_OF",
    ) == {(fixtures.ALICE_ID, fixtures.PLATFORM_TEAM_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogServiceAccount",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "ADMIN_OF",
    ) == {(fixtures.CARTOGRAPHY_SA_ID, fixtures.SECURITY_TEAM_ID)}


def test_sync_datadog_credentials(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "DatadogAPIKey",
        ["provider_id", "name", "last_used_at", "remote_config_read_enabled"],
    ) == {
        (
            fixtures.METRICS_API_KEY_ID,
            "Metrics submission",
            "2026-11-30T00:00:00+00:00",
            True,
        ),
        (fixtures.CI_API_KEY_ID, "CI pipeline", None, False),
    }
    assert check_rels(
        neo4j_session,
        "DatadogUser",
        "provider_id",
        "DatadogAPIKey",
        "provider_id",
        "CREATED",
    ) == {(fixtures.ALICE_ID, fixtures.METRICS_API_KEY_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogServiceAccount",
        "provider_id",
        "DatadogAPIKey",
        "provider_id",
        "CREATED",
    ) == {(fixtures.CI_SA_ID, fixtures.CI_API_KEY_ID)}

    app_keys = {
        record["id"]: record
        for record in neo4j_session.run(
            """
            MATCH (k:DatadogApplicationKey)
            RETURN k.provider_id AS id, k.scopes AS scopes, k.unscoped AS unscoped
            """,
        ).data()
    }
    assert app_keys[fixtures.UNSCOPED_APP_KEY_ID]["unscoped"] is True
    assert app_keys[fixtures.UNSCOPED_APP_KEY_ID]["scopes"] == []
    assert app_keys[fixtures.SCOPED_APP_KEY_ID]["unscoped"] is False
    assert app_keys[fixtures.SCOPED_APP_KEY_ID]["scopes"] == [
        "teams_read",
        "user_access_read",
    ]
    assert check_rels(
        neo4j_session,
        "DatadogApplicationKey",
        "provider_id",
        "DatadogUser",
        "provider_id",
        "OWNED_BY",
    ) == {(fixtures.UNSCOPED_APP_KEY_ID, fixtures.ALICE_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogApplicationKey",
        "provider_id",
        "DatadogServiceAccount",
        "provider_id",
        "OWNED_BY",
    ) == {(fixtures.SCOPED_APP_KEY_ID, fixtures.CARTOGRAPHY_SA_ID)}

    assert check_nodes(
        neo4j_session,
        "DatadogAccessToken",
        ["provider_id", "token_type", "leaked", "expires_at"],
    ) == {
        (fixtures.SERVICE_TOKEN_ID, "service", False, None),
        (
            fixtures.PERSONAL_TOKEN_ID,
            "personal",
            True,
            "2026-01-01T00:00:00+00:00",
        ),
    }
    assert check_rels(
        neo4j_session,
        "DatadogAccessToken",
        "provider_id",
        "DatadogServiceAccount",
        "provider_id",
        "OWNED_BY",
    ) == {(fixtures.SERVICE_TOKEN_ID, fixtures.CARTOGRAPHY_SA_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogAccessToken",
        "provider_id",
        "DatadogUser",
        "provider_id",
        "OWNED_BY",
    ) == {(fixtures.PERSONAL_TOKEN_ID, fixtures.BOB_ID)}
    assert _count(neo4j_session, "APIKey") >= 6
    assert (
        neo4j_session.run(
            """
            MATCH (k:APIKey)
            WHERE k:DatadogAPIKey OR k:DatadogApplicationKey OR k:DatadogAccessToken
            RETURN collect(DISTINCT k._ont_source) AS sources
            """,
        ).single()["sources"]
        == ["datadog"]
    )


def test_sync_datadog_stores_no_secrets(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    records = neo4j_session.run(
        """
        MATCH (n)
        WHERE any(label IN labels(n) WHERE label STARTS WITH 'Datadog')
        RETURN properties(n) AS props
        """,
    ).data()
    stored = " ".join(
        str(value) for record in records for value in record["props"].values()
    )
    for secret in fixtures.SECRET_SENTINELS:
        assert secret not in stored
    keys = set()
    for record in records:
        keys |= set(record["props"])
    assert not {"last4", "public_portion", "external_id", "client_secret"} & keys


def _seed_cloud_principals(neo4j_session) -> None:
    neo4j_session.run(
        """
        MATCH (n)
        WHERE n.id IN $ids OR n.arn = $role_arn OR n.accesskeyid = $key_id
           OR n.email = $email OR n.app_id = $client_id
        DETACH DELETE n
        """,
        ids=[
            fixtures.ROLE_AWS_ACCOUNT_ID,
            fixtures.KEY_AWS_ACCOUNT_ID,
            fixtures.AZURE_TENANT_ID,
            "decoy-azure-tenant",
        ],
        role_arn=ROLE_ARN,
        key_id=fixtures.AWS_ACCESS_KEY_ID,
        email=fixtures.GCP_CLIENT_EMAIL,
        client_id=fixtures.AZURE_CLIENT_ID,
    )
    neo4j_session.run(
        """
        CREATE (:AWSAccount {id: $role_account})
        CREATE (:AWSAccount {id: $key_account})
        CREATE (:AWSRole:AWSPrincipal {id: $role_arn, arn: $role_arn})
        CREATE (:AWSAccountAccessKey {id: $key_id, accesskeyid: $key_id})
        CREATE (:GCPServiceAccount {id: $email, email: $email})
        CREATE (tenant:AzureTenant {id: $tenant})
        CREATE (decoy:AzureTenant {id: 'decoy-azure-tenant'})
        CREATE (tenant)-[:RESOURCE]->(:EntraServicePrincipal {id: 'entra-local-sp', app_id: $client_id})
        CREATE (decoy)-[:RESOURCE]->(:EntraServicePrincipal {id: 'entra-decoy-sp', app_id: $client_id})
        """,
        role_account=fixtures.ROLE_AWS_ACCOUNT_ID,
        key_account=fixtures.KEY_AWS_ACCOUNT_ID,
        role_arn=ROLE_ARN,
        key_id=fixtures.AWS_ACCESS_KEY_ID,
        email=fixtures.GCP_CLIENT_EMAIL,
        client_id=fixtures.AZURE_CLIENT_ID,
        tenant=fixtures.AZURE_TENANT_ID,
    )


ROLE_ARN = f"arn:aws:iam::{fixtures.ROLE_AWS_ACCOUNT_ID}:role/{fixtures.AWS_ROLE_NAME}"


def test_sync_datadog_cloud_integrations_link_to_cloud_principals(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _seed_cloud_principals(neo4j_session)

    # Act
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)

    # Assert
    assert check_nodes(
        neo4j_session,
        "DatadogAWSIntegration",
        ["provider_id", "aws_account_id", "auth_type", "role_arn", "access_key_id"],
    ) == {
        (
            fixtures.AWS_ROLE_INTEGRATION_ID,
            fixtures.ROLE_AWS_ACCOUNT_ID,
            "role",
            ROLE_ARN,
            None,
        ),
        (
            fixtures.AWS_KEY_INTEGRATION_ID,
            fixtures.KEY_AWS_ACCOUNT_ID,
            "access_key",
            None,
            fixtures.AWS_ACCESS_KEY_ID,
        ),
    }
    assert check_rels(
        neo4j_session,
        "DatadogAWSIntegration",
        "provider_id",
        "AWSPrincipal",
        "arn",
        "ASSUMES_ROLE",
    ) == {(fixtures.AWS_ROLE_INTEGRATION_ID, ROLE_ARN)}
    assert check_rels(
        neo4j_session,
        "DatadogAWSIntegration",
        "provider_id",
        "AWSAccountAccessKey",
        "accesskeyid",
        "USES_ACCESS_KEY",
    ) == {(fixtures.AWS_KEY_INTEGRATION_ID, fixtures.AWS_ACCESS_KEY_ID)}
    assert check_rels(
        neo4j_session,
        "DatadogAWSIntegration",
        "provider_id",
        "AWSAccount",
        "id",
        "IN_ACCOUNT",
    ) == {
        (fixtures.AWS_ROLE_INTEGRATION_ID, fixtures.ROLE_AWS_ACCOUNT_ID),
        (fixtures.AWS_KEY_INTEGRATION_ID, fixtures.KEY_AWS_ACCOUNT_ID),
    }
    assert check_rels(
        neo4j_session,
        "DatadogGCPIntegration",
        "provider_id",
        "GCPServiceAccount",
        "email",
        "IMPERSONATES",
    ) == {(fixtures.GCP_INTEGRATION_ID, fixtures.GCP_CLIENT_EMAIL)}
    assert check_rels(
        neo4j_session,
        "DatadogAzureIntegration",
        "client_id",
        "EntraServicePrincipal",
        "id",
        "AUTHENTICATES_AS",
    ) == {(fixtures.AZURE_CLIENT_ID, "entra-local-sp")}
    assert check_rels(
        neo4j_session,
        "DatadogAzureIntegration",
        "client_id",
        "AzureTenant",
        "id",
        "IN_TENANT",
    ) == {(fixtures.AZURE_CLIENT_ID, fixtures.AZURE_TENANT_ID)}

    assert check_nodes(
        neo4j_session,
        "DatadogAWSIntegration",
        [
            "provider_id",
            "extended_resource_collection_enabled",
            "cspm_enabled",
            "regions_include_all",
        ],
    ) == {
        (fixtures.AWS_ROLE_INTEGRATION_ID, True, False, None),
        (fixtures.AWS_KEY_INTEGRATION_ID, None, None, True),
    }
    assert neo4j_session.run(
        "MATCH (i:DatadogAWSIntegration {provider_id: $id}) RETURN i.regions_include_only AS regions",
        id=fixtures.AWS_ROLE_INTEGRATION_ID,
    ).single()["regions"] == ["us-east-1", "us-west-2"]
    assert (
        neo4j_session.run(
            """
        MATCH (i:DatadogGCPIntegration)
        RETURN i.resource_collection_enabled, i.is_org_folder_resource_collection_enabled,
               i.is_security_command_center_enabled, i.accessible_project_ids
        """,
        )
        .single()
        .values()
        == [False, True, False, ["project-a", "project-b"]]
    )
    assert check_nodes(
        neo4j_session,
        "DatadogAzureIntegration",
        ["client_id", "resource_collection_enabled"],
    ) == {(fixtures.AZURE_CLIENT_ID, False)}

    neo4j_session.run(
        """
        MATCH (:AzureTenant)-[rel:RESOURCE]->(:EntraServicePrincipal {id: 'entra-local-sp'})
        DELETE rel
    """
    )
    refreshed = FakeDatadogAPI()
    refreshed.objects["/api/v2/integration/gcp/accounts"]["data"][0]["meta"] = {
        "accessible_projects": [],
    }
    del refreshed.objects["/api/v1/integration/azure"][0]["resource_collection_enabled"]
    _run(neo4j_session, refreshed, SECOND_UPDATE_TAG)
    assert (
        neo4j_session.run(
            "MATCH (i:DatadogGCPIntegration) RETURN i.accessible_project_ids AS projects",
        ).single()["projects"]
        == []
    )
    assert check_nodes(
        neo4j_session,
        "DatadogAzureIntegration",
        ["client_id", "resource_collection_enabled"],
    ) == {(fixtures.AZURE_CLIENT_ID, None)}
    assert not check_rels(
        neo4j_session,
        "DatadogAzureIntegration",
        "client_id",
        "EntraServicePrincipal",
        "id",
        "AUTHENTICATES_AS",
    )


def test_incomplete_cloud_listing_keeps_existing_graph(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)
    objects = {
        **fixtures.OBJECT_PATHS,
        "/api/v2/integration/gcp/accounts": {
            "data": [],
            "links": {"next": "unexpected"},
        },
    }

    # Act and assert
    with pytest.raises(DatadogIncompleteListError, match="integration list envelope"):
        _run(neo4j_session, FakeDatadogAPI(objects=objects), SECOND_UPDATE_TAG)
    assert _snapshot(neo4j_session) == before
    assert _count(neo4j_session, "DatadogAWSIntegration", SECOND_UPDATE_TAG) == 0


@pytest.mark.parametrize("status", [403, 404])
@pytest.mark.parametrize("path", OPTIONAL_PATHS)
def test_unreadable_optional_source_is_skipped_and_kept(neo4j_session, path, status):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)
    paginated = _paginated_without("/api/v2/users", fixtures.BOB_ID)
    for listing in (
        "/api/v2/team",
        "/api/v2/authn_mappings?resource_type=role",
        "/api/v2/authn_mappings?resource_type=team",
        "/api/v2/api_keys",
        "/api/v2/application_keys",
        "/api/v2/personal_access_tokens",
    ):
        paginated[listing] = []
    objects = copy.deepcopy(fixtures.OBJECT_PATHS)
    objects["/api/v2/integration/aws/accounts"] = {"data": []}
    objects["/api/v2/integration/gcp/accounts"] = {"data": []}
    objects["/api/v1/integration/azure"] = []
    fake_api = FakeDatadogAPI(
        paginated=paginated,
        objects=objects,
        failures={(path, 0): status},
    )

    # Act
    _run(neo4j_session, fake_api, SECOND_UPDATE_TAG)

    # Assert
    after = _snapshot(neo4j_session)
    assert fixtures.BOB_ID not in after["DatadogUser"]
    skipped = {
        "/api/v2/team": {"DatadogTeam"},
        "/api/v2/authn_mappings?resource_type=role": {"DatadogAuthNMapping"},
        "/api/v2/api_keys": {"DatadogAPIKey"},
        "/api/v2/application_keys": {
            "DatadogApplicationKey",
            "DatadogAccessToken",
        },
        "/api/v2/personal_access_tokens": {"DatadogAccessToken"},
        "/api/v2/integration/aws/accounts": {"DatadogAWSIntegration"},
        "/api/v2/integration/gcp/accounts": {"DatadogGCPIntegration"},
        "/api/v1/integration/azure": {"DatadogAzureIntegration"},
    }[path]
    for label in DATADOG_LABELS[5:]:
        if label in skipped:
            assert after[label] == before[label]
            assert after[label]
            assert _count(neo4j_session, label, SECOND_UPDATE_TAG) == 0
        else:
            assert after[label] == set()


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(500, id="server-error"),
        pytest.param(requests.ReadTimeout("synthetic timeout"), id="timeout"),
    ],
)
@pytest.mark.parametrize("path", OPTIONAL_PATHS)
def test_failed_optional_read_stops_sync_before_writes(neo4j_session, path, failure):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)
    fake_api = FakeDatadogAPI(
        paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
        failures={(path, 0): failure},
    )

    # Act and assert
    with pytest.raises((requests.HTTPError, requests.ReadTimeout)):
        _run(neo4j_session, fake_api, SECOND_UPDATE_TAG)

    # Assert
    assert _snapshot(neo4j_session) == before
    assert _count(neo4j_session, "DatadogUser", SECOND_UPDATE_TAG) == 0


@pytest.mark.parametrize(
    ("path", "label", "count", "body", "message"),
    [
        (
            "/api/v2/api_keys",
            "DatadogAPIKey",
            len(fixtures.API_KEYS),
            {"data": {}},
            "without a data list",
        ),
        (
            "/api/v2/permissions",
            "DatadogPermission",
            len(fixtures.PERMISSIONS),
            {"data": {}},
            "without a data list",
        ),
        (
            "/api/v2/permissions",
            "DatadogPermission",
            len(fixtures.PERMISSIONS),
            {"data": []},
            "no permissions",
        ),
    ],
    ids=["api-keys-not-a-list", "permissions-not-a-list", "permissions-empty"],
)
def test_listing_page_without_data_list_stops_sync_before_writes(
    neo4j_session, path, label, count, body, message
):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    before = _snapshot(neo4j_session)
    fake_api = FakeDatadogAPI(
        paginated=_paginated_without("/api/v2/users", fixtures.BOB_ID),
        objects={**fixtures.OBJECT_PATHS, path: body},
    )

    # Act and assert
    with pytest.raises(DatadogIncompleteListError, match=message):
        _run(neo4j_session, fake_api, SECOND_UPDATE_TAG)

    # Assert
    assert _snapshot(neo4j_session) == before
    assert _count(neo4j_session, label, TEST_UPDATE_TAG) == count
    assert _count(neo4j_session, "DatadogUser", SECOND_UPDATE_TAG) == 0


def test_rescan_removes_revoked_credentials_and_team_memberships(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    paginated = copy.deepcopy(fixtures.PAGINATED_PATHS)
    paginated["/api/v2/application_keys"] = [
        key
        for key in paginated["/api/v2/application_keys"]
        if key["id"] != fixtures.UNSCOPED_APP_KEY_ID
    ]
    platform_memberships = f"/api/v2/team/{fixtures.PLATFORM_TEAM_ID}/memberships"
    paginated[platform_memberships] = [
        membership
        for membership in paginated[platform_memberships]
        if membership["relationships"]["user"]["data"]["id"] != fixtures.ALICE_ID
    ]

    # Act
    _run(neo4j_session, FakeDatadogAPI(paginated=paginated), SECOND_UPDATE_TAG)

    # Assert
    assert check_nodes(neo4j_session, "DatadogApplicationKey", ["provider_id"]) == {
        (fixtures.SCOPED_APP_KEY_ID,),
    }
    assert (fixtures.ALICE_ID, fixtures.PLATFORM_TEAM_ID) not in check_rels(
        neo4j_session,
        "DatadogUser",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "MEMBER_OF",
    )
    assert (
        check_rels(
            neo4j_session,
            "DatadogUser",
            "provider_id",
            "DatadogTeam",
            "provider_id",
            "ADMIN_OF",
        )
        == set()
    )
    assert (fixtures.CI_SA_ID, fixtures.PLATFORM_TEAM_ID) in check_rels(
        neo4j_session,
        "DatadogServiceAccount",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "MEMBER_OF",
    )


def test_credential_ids_are_org_scoped(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    _run(neo4j_session, FakeDatadogAPI(), TEST_UPDATE_TAG)
    other = fixtures.other_org_api()
    other.paginated["/api/v2/application_keys"] = copy.deepcopy(
        fixtures.APPLICATION_KEYS,
    )
    other.paginated["/api/v2/application_keys"][0]["attributes"]["name"] = "Other key"

    # Act
    _run(neo4j_session, other, SECOND_UPDATE_TAG)

    # Assert
    rows = neo4j_session.run(
        """
        MATCH (o:DatadogOrganization)-[:RESOURCE]->(k:DatadogApplicationKey {provider_id: $id})
        RETURN o.id AS org, k.name AS name, k.lastupdated AS tag
        """,
        id=fixtures.UNSCOPED_APP_KEY_ID,
    ).data()
    assert {(row["org"], row["name"], row["tag"]) for row in rows} == {
        (fixtures.ORG_ID, "Alice laptop", TEST_UPDATE_TAG),
        (fixtures.OTHER_ORG_ID, "Other key", SECOND_UPDATE_TAG),
    }


@pytest.mark.parametrize(
    "failure",
    [
        "denied",
        "membership-denied",
        "missing-total",
        "malformed-link",
        "missing-team",
        "complete",
    ],
)
def test_team_hierarchy_requires_complete_paginated_read(
    neo4j_session, monkeypatch, failure
):
    # Arrange
    _reset(neo4j_session)
    monkeypatch.setattr(cartography.intel.datadog.util, "PAGE_SIZE", 1)
    path = "/api/v2/team-hierarchy-links"
    parent, child, third = (
        fixtures.PLATFORM_TEAM_ID,
        fixtures.SECURITY_TEAM_ID,
        "team-third",
    )
    paginated = copy.deepcopy(fixtures.PAGINATED_PATHS)
    paginated["/api/v2/team"].append(fixtures._team(third, "Third", "third", 0))
    paginated[f"/api/v2/team/{third}/memberships"] = []
    paginated[path] = [
        {
            "id": f"link-{subteam}",
            "relationships": {
                "parent_team": {"data": {"id": parent}},
                "sub_team": {"data": {"id": subteam}},
            },
        }
        for subteam in (child, third)
    ]
    initial = FakeDatadogAPI(paginated=paginated)
    _run(neo4j_session, initial, TEST_UPDATE_TAG)
    assert [
        params["page[number]"]
        for _, url, params in initial.requests
        if url.endswith(path)
    ] == [0, 1]
    before = {(parent, child), (parent, third)}
    assert (
        check_rels(
            neo4j_session,
            "DatadogTeam",
            "provider_id",
            "DatadogTeam",
            "provider_id",
            "HAS_SUBTEAM",
        )
        == before
    )

    # Act
    if failure == "complete":
        paginated[path] = []
    elif failure == "malformed-link":
        del paginated[path][1]["relationships"]
    elif failure == "missing-team":
        paginated[path][1]["relationships"]["sub_team"]["data"]["id"] = "missing"
    second = FakeDatadogAPI(
        paginated=paginated,
        failures={
            "denied": {(path, 1): 403},
            "membership-denied": {(f"/api/v2/team/{parent}/memberships", 1): 403},
        }.get(failure),
        omit_totals={path} if failure == "missing-total" else None,
    )
    if failure in {"denied", "membership-denied", "complete"}:
        _run(neo4j_session, second, SECOND_UPDATE_TAG)
    else:
        with pytest.raises(DatadogIncompleteListError):
            _run(neo4j_session, second, SECOND_UPDATE_TAG)
        assert _count(neo4j_session, "DatadogTeam", SECOND_UPDATE_TAG) == 0

    # Assert
    if failure == "membership-denied":
        assert not any(url.endswith(path) for _, url, _ in second.requests)
        assert _count(neo4j_session, "DatadogTeam", SECOND_UPDATE_TAG) == 0
    assert check_rels(
        neo4j_session,
        "DatadogTeam",
        "provider_id",
        "DatadogTeam",
        "provider_id",
        "HAS_SUBTEAM",
    ) == (set() if failure == "complete" else before)


def _subteam_links(neo4j_session) -> set[tuple[str, str, str, int]]:
    return {
        (record["org"], record["parent"], record["child"], record["tag"])
        for record in neo4j_session.run(
            """
            MATCH (o:DatadogOrganization)-[:RESOURCE]->(p:DatadogTeam)
                  -[r:HAS_SUBTEAM]->(c:DatadogTeam)<-[:RESOURCE]-(o)
            RETURN o.id AS org, p.provider_id AS parent, c.provider_id AS child,
                   r.lastupdated AS tag
            """,
        )
    }


def test_team_hierarchy_cleanup_is_scoped_to_the_organization(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    path = "/api/v2/team-hierarchy-links"
    link = {
        "id": "link-security",
        "relationships": {
            "parent_team": {"data": {"id": fixtures.PLATFORM_TEAM_ID}},
            "sub_team": {"data": {"id": fixtures.SECURITY_TEAM_ID}},
        },
    }
    paginated = copy.deepcopy(fixtures.PAGINATED_PATHS)
    paginated[path] = [link]
    _run(neo4j_session, FakeDatadogAPI(paginated=paginated), TEST_UPDATE_TAG)
    other = fixtures.other_org_api()
    other.paginated["/api/v2/team"] = copy.deepcopy(fixtures.TEAMS)
    for team in fixtures.TEAMS:
        other.paginated[f"/api/v2/team/{team['id']}/memberships"] = []
    other.paginated[path] = [copy.deepcopy(link)]
    _run(neo4j_session, other, SECOND_UPDATE_TAG)
    assert _subteam_links(neo4j_session) == {
        (
            fixtures.ORG_ID,
            fixtures.PLATFORM_TEAM_ID,
            fixtures.SECURITY_TEAM_ID,
            TEST_UPDATE_TAG,
        ),
        (
            fixtures.OTHER_ORG_ID,
            fixtures.PLATFORM_TEAM_ID,
            fixtures.SECURITY_TEAM_ID,
            SECOND_UPDATE_TAG,
        ),
    }
    other.paginated[path] = []

    # Act
    _run(neo4j_session, other, SECOND_UPDATE_TAG + 1)

    # Assert
    assert _subteam_links(neo4j_session) == {
        (
            fixtures.ORG_ID,
            fixtures.PLATFORM_TEAM_ID,
            fixtures.SECURITY_TEAM_ID,
            TEST_UPDATE_TAG,
        ),
    }
