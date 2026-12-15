import copy
from contextlib import ExitStack
from typing import Any
from unittest.mock import patch

import pytest

import cartography.intel.zitadel
import cartography.intel.zitadel.administrators
import cartography.intel.zitadel.applications
import cartography.intel.zitadel.authorizations
import cartography.intel.zitadel.credentials
import cartography.intel.zitadel.instance
import cartography.intel.zitadel.organizations
import cartography.intel.zitadel.project_grants
import cartography.intel.zitadel.projects
import cartography.intel.zitadel.users
import tests.data.zitadel.zitadel as data
from cartography.config import Config
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
OTHER_INSTANCE_ID = "300000000000000002"

INSTANCE = data.INSTANCE_ID


def _api(**overrides: Any) -> dict[str, Any]:
    api = {
        "instance": data.GET_INSTANCE_RESPONSE,
        "organizations": data.LIST_ORGANIZATIONS_RESPONSE,
        "humans": data.LIST_HUMAN_USERS_RESPONSE,
        "machines": data.LIST_MACHINE_USERS_RESPONSE,
        "projects": data.LIST_PROJECTS_RESPONSE,
        "roles": data.LIST_PROJECT_ROLES_RESPONSE,
        "applications": data.LIST_APPLICATIONS_RESPONSE,
        "project_grants": data.LIST_PROJECT_GRANTS_RESPONSE,
        "authorizations": data.LIST_AUTHORIZATIONS_RESPONSE,
        "administrators": data.LIST_ADMINISTRATORS_RESPONSE,
        "pats": data.LIST_PERSONAL_ACCESS_TOKENS_RESPONSE,
        "keys": data.LIST_MACHINE_KEYS_RESPONSE,
    }
    api.update(overrides)
    return api


def _sync(neo4j_session, api: dict[str, Any], update_tag: int) -> None:
    """Run the module entry point against a fake ZITADEL API."""
    zitadel = cartography.intel.zitadel
    credential_pages = {
        cartography.intel.zitadel.credentials._PERSONAL_ACCESS_TOKENS: [api["pats"]],
        cartography.intel.zitadel.credentials._MACHINE_KEYS: [api["keys"]],
    }
    with ExitStack() as stack:
        for module, return_value in (
            (zitadel.instance, api["instance"]),
            (zitadel.organizations, [api["organizations"]]),
            (zitadel.projects, [api["projects"]]),
            (zitadel.project_grants, [api["project_grants"]]),
            (zitadel.authorizations, [api["authorizations"]]),
            (zitadel.administrators, [api["administrators"]]),
        ):
            stack.enter_context(patch.object(module, "get", return_value=return_value))
        stack.enter_context(
            patch.object(
                zitadel.users,
                "get",
                side_effect=lambda _s, _u, user_type: [
                    (
                        api["humans"]
                        if user_type == zitadel.users.HUMAN
                        else api["machines"]
                    )
                ],
            )
        )
        stack.enter_context(
            patch.object(
                zitadel.projects,
                "get_roles",
                side_effect=lambda _s, _u, project_id: [
                    [r for r in api["roles"] if r["projectId"] == project_id]
                ],
            )
        )
        stack.enter_context(
            patch.object(
                zitadel.applications,
                "get",
                side_effect=lambda _s, _u, project_id: [
                    api["applications"] if project_id == data.PROJECT_ID else []
                ],
            )
        )
        stack.enter_context(
            patch.object(
                zitadel.credentials,
                "get",
                side_effect=lambda _s, _u, path: credential_pages[path],
            )
        )
        cartography.intel.zitadel.start_zitadel_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=update_tag,
                zitadel_url="https://auth.example.com/",
                zitadel_token="test-token",
            ),
        )


def _instance(instance_id: str) -> dict[str, Any]:
    instance = copy.deepcopy(data.GET_INSTANCE_RESPONSE)
    instance["id"] = instance_id
    return instance


@pytest.fixture(autouse=True)
def _empty_graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def test_sync_zitadel(neo4j_session):
    _sync(neo4j_session, _api(), TEST_UPDATE_TAG)

    assert check_nodes(
        neo4j_session, "ZitadelInstance", ["id", "primary_domain", "url"]
    ) == {(INSTANCE, "auth.example.com", "https://auth.example.com")}
    assert check_nodes(neo4j_session, "ZitadelOrganization", ["id", "name"]) == {
        (f"{INSTANCE}/{data.DEFAULT_ORG_ID}", "Example"),
        (f"{INSTANCE}/{data.PARTNER_ORG_ID}", "Partner"),
    }
    assert check_nodes(
        neo4j_session, "ZitadelUser", ["username", "email", "_ont_active"]
    ) == {
        ("alice", "alice@example.com", True),
        ("bob", "bob@partner.example.com", False),
    }
    assert check_nodes(
        neo4j_session, "ZitadelServiceUser", ["username", "access_token_type"]
    ) == {("billing-svc", "ACCESS_TOKEN_TYPE_BEARER")}
    # ListProjects also returns the granted copy, dated when the grant was made.
    assert check_nodes(
        neo4j_session, "ZitadelProject", ["id", "name", "creation_date"]
    ) == {
        (f"{INSTANCE}/{data.PROJECT_ID}", "Ledger", "2026-12-01T10:00:00Z"),
    }
    assert check_nodes(
        neo4j_session,
        "ZitadelApplication",
        ["name", "protocol", "app_type", "auth_method_type", "dev_mode", "enabled"],
    ) == {
        ("ledger-api", "api", None, "API_AUTH_METHOD_TYPE_PRIVATE_KEY_JWT", None, True),
        (
            "ledger-web",
            "oidc",
            "OIDC_APP_TYPE_WEB",
            "OIDC_AUTH_METHOD_TYPE_BASIC",
            False,
            True,
        ),
        (
            "ledger-spa",
            "oidc",
            "OIDC_APP_TYPE_USER_AGENT",
            "OIDC_AUTH_METHOD_TYPE_NONE",
            True,
            True,
        ),
        ("wiki", "saml", None, None, None, False),
    }

    assert check_rels(
        neo4j_session,
        "ZitadelOrganization",
        "name",
        "ZitadelUser",
        "username",
        "CONTAINS",
    ) == {("Example", "alice"), ("Partner", "bob")}
    assert check_rels(
        neo4j_session,
        "ZitadelProject",
        "name",
        "ZitadelApplication",
        "name",
        "CONTAINS",
    ) == {
        ("Ledger", "ledger-api"),
        ("Ledger", "ledger-web"),
        ("Ledger", "ledger-spa"),
        ("Ledger", "wiki"),
    }
    assert check_rels(
        neo4j_session,
        "ZitadelUser",
        "username",
        "ZitadelProjectRole",
        "key",
        "HAS_ROLE",
    ) == {("alice", "reader"), ("alice", "writer"), ("bob", "reader")}
    assert check_rels(
        neo4j_session,
        "ZitadelServiceUser",
        "username",
        "ZitadelProjectRole",
        "key",
        "HAS_ROLE",
    ) == {("billing-svc", "writer")}
    assert check_rels(
        neo4j_session,
        "ZitadelProjectGrant",
        "project_name",
        "ZitadelOrganization",
        "name",
        "GRANTED_TO",
    ) == {("Ledger", "Partner")}
    assert check_rels(
        neo4j_session,
        "ZitadelProjectGrant",
        "project_name",
        "ZitadelProjectRole",
        "key",
        "GRANTS_ROLE",
    ) == {("Ledger", "reader")}

    administered = neo4j_session.run(
        """
        MATCH (a:ZitadelAdministrator)-[:ASSIGNED_TO]->(u)
        MATCH (a)-[:ADMINISTERS]->(r)
        RETURN u.username AS user,
            [l IN labels(r) WHERE l STARTS WITH 'Zitadel'][0] AS resource,
            a.roles AS roles
        """
    )
    assert {(r["user"], r["resource"], tuple(r["roles"])) for r in administered} == {
        ("alice", "ZitadelInstance", ("IAM_OWNER",)),
        ("bob", "ZitadelOrganization", ("ORG_OWNER",)),
        ("billing-svc", "ZitadelProject", ("PROJECT_OWNER",)),
        ("bob", "ZitadelProjectGrant", ("PROJECT_GRANT_OWNER",)),
    }

    for label in ("ZitadelPersonalAccessToken", "ZitadelMachineKey"):
        assert check_rels(
            neo4j_session,
            label,
            "credential_id",
            "ZitadelServiceUser",
            "username",
            "OWNED_BY",
        ) == {
            (
                (
                    data.PAT_ID
                    if label == "ZitadelPersonalAccessToken"
                    else data.MACHINE_KEY_ID
                ),
                "billing-svc",
            )
        }


def test_resync_removes_revoked_authorization(neo4j_session):
    _sync(neo4j_session, _api(), TEST_UPDATE_TAG)

    _sync(
        neo4j_session,
        _api(authorizations=data.LIST_AUTHORIZATIONS_RESPONSE[1:]),
        TEST_UPDATE_TAG + 1,
    )

    assert check_rels(
        neo4j_session,
        "ZitadelUser",
        "username",
        "ZitadelProjectRole",
        "key",
        "HAS_ROLE",
    ) == {("bob", "reader")}


def test_each_instance_holds_its_own_user_node(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _sync(neo4j_session, _api(), TEST_UPDATE_TAG)
    _sync(
        neo4j_session,
        _api(instance=_instance(OTHER_INSTANCE_ID)),
        TEST_UPDATE_TAG + 1,
    )

    # The first instance stops returning Alice.
    _sync(
        neo4j_session,
        _api(humans=data.LIST_HUMAN_USERS_RESPONSE[1:]),
        TEST_UPDATE_TAG + 2,
    )

    assert check_rels(
        neo4j_session,
        "ZitadelInstance",
        "id",
        "ZitadelUser",
        "username",
        "RESOURCE",
    ) == {
        (INSTANCE, "bob"),
        (OTHER_INSTANCE_ID, "alice"),
        (OTHER_INSTANCE_ID, "bob"),
    }
