from datetime import datetime
from datetime import timedelta
from datetime import timezone
from unittest.mock import patch

import pytest

import cartography.intel.langsmith
from cartography.config import Config
from cartography.rules.data.rules import langsmith_security
from cartography.rules.spec.model import Rule
from tests.data.langsmith.deployments import SUPPORT_DEPLOYMENT_ID
from tests.data.langsmith.deployments import TRIAGE_AGENT_ID
from tests.data.langsmith.deployments import TRIAGE_DEPLOYMENT_ID
from tests.data.langsmith.fake_client import FakeLangSmithClient
from tests.data.langsmith.fake_client import SIMPSON_CORP_ROUTES
from tests.data.langsmith.organizations import LANGSMITH_ORG_ID
from tests.data.langsmith.organizations import LANGSMITH_ORG_INFO
from tests.data.langsmith.roles import CUSTOM_ROLE_ID
from tests.data.langsmith.workspace_resources import PUBLIC_REPO_ID
from tests.data.langsmith.workspace_resources import PUBLIC_RUN_ID
from tests.data.langsmith.workspaces import WORKSPACE_DEV_ID
from tests.data.langsmith.workspaces import WORKSPACE_PROD_ID

FACTS = {
    fact.id: fact
    for rule in vars(langsmith_security).values()
    if isinstance(rule, Rule)
    for fact in rule.facts
}

SSO_PROVIDER_ID = "9a9a9a9a-0001-4001-8001-9a9a9a9a9a9a"
PAT_ID = "7a7a7a7a-0001-4001-8001-7a7a7a7a7a7a"
TRACING_KEY_ID = "8b8b8b8b-0001-4001-8001-8b8b8b8b8b8b"
WORKSPACE_KEY_ID = "9b9b9b9b-0001-4001-8001-9b9b9b9b9b9b"
TRIAGE_CREDENTIAL_ID = "cc11cc11-0003-4003-8003-cc11cc11cc11"
PLAINTEXT_PROMPT_WEBHOOK_ID = "ae11ae11-0002-4002-8002-ae11ae11ae11"
TRACE_EXPORT_ID = "af11af11-0001-4001-8001-af11af11af11"

NOW = datetime.now(timezone.utc)


def _days_ago(days: int) -> str:
    return (NOW - timedelta(days=days)).isoformat()


def _key(key_id: str, *, created: int, used: int | None, expires: int | None = None):
    return {
        "id": key_id,
        "short_key": f"lsv2_sk_{key_id[:4]}",
        "created_at": _days_ago(created),
        "last_used_at": _days_ago(used) if used is not None else None,
        "expires_at": _days_ago(expires) if expires is not None else None,
        "revoked_at": None,
        "access_scope": "organization",
    }


def _org_info(**settings):
    return {("/api/v1/orgs/current/info", None): {**LANGSMITH_ORG_INFO, **settings}}


ONLY_THESE_SERVICE_KEYS = {
    ("/api/v1/orgs/current/members/personal-access-tokens", None): [],
    ("/api/v1/platform/orgs/current/scim/tokens", None): [],
    ("/api/v1/orgs/current/tracing-keys", None): [],
    ("/api/v1/api-key", WORKSPACE_PROD_ID): [],
    ("/api/v1/api-key", WORKSPACE_DEV_ID): [],
    ("/api/v1/orgs/current/service-keys", None): [
        _key("aaaa0001-0000-4000-8000-000000000000", created=400, used=1),
        _key("aaaa0002-0000-4000-8000-000000000000", created=400, used=200),
        _key("aaaa0003-0000-4000-8000-000000000000", created=60, used=None),
        _key("aaaa0004-0000-4000-8000-000000000000", created=1, used=None),
        # Expired: no longer usable, so no longer worth flagging as unused.
        _key("aaaa0005-0000-4000-8000-000000000000", created=400, used=200, expires=1),
    ],
}

DEPLOY_CAPABLE_DEFAULT_ROLE = {
    ("/api/v1/orgs/current/roles", None): [
        (
            {**role, "permissions": [*role["permissions"], "deployments:create"]}
            if role["id"] == CUSTOM_ROLE_ID
            else role
        )
        for role in SIMPSON_CORP_ROUTES[("/api/v1/orgs/current/roles", None)]
    ],
}

TRIAGE_WITH_AWS_KEYS = {
    ("/v2/deployments", WORKSPACE_DEV_ID): [
        {
            **SIMPSON_CORP_ROUTES[("/v2/deployments", WORKSPACE_DEV_ID)][0],
            "secrets": [
                {"name": "AWS_ACCESS_KEY_ID", "value": "unused"},
                {"name": "OPENAI_API_KEY", "value": "unused"},
            ],
        },
    ],
}

TRIAGE_WITH_GITHUB_APP_KEY = {
    ("/v2/deployments", WORKSPACE_DEV_ID): [
        {
            **SIMPSON_CORP_ROUTES[("/v2/deployments", WORKSPACE_DEV_ID)][0],
            "secrets": [{"name": "GITHUB_APP_PRIVATE_KEY", "value": "unused"}],
        },
    ],
}

TRACING_KEYS = ("/api/v1/orgs/current/tracing-keys", None)
EXPIRED_TRACING_KEYS = {
    TRACING_KEYS: [
        {**key, "expires_at": _days_ago(1)} for key in SIMPSON_CORP_ROUTES[TRACING_KEYS]
    ],
}

TRIAGE_CONNECTIONS = (
    f"/v2/auth/agents/{TRIAGE_AGENT_ID}/connections",
    WORKSPACE_DEV_ID,
)
INACTIVE_TRIAGE_CONNECTIONS = {
    TRIAGE_CONNECTIONS: {
        "data": [
            {**connection, "status": "inactive"}
            for connection in SIMPSON_CORP_ROUTES[TRIAGE_CONNECTIONS]["data"]
        ],
    },
}

EXPORT_WITH_ACCESS_KEYS = {
    ("/api/v1/bulk-exports/destinations", WORKSPACE_PROD_ID): [
        {
            **destination,
            "config": {**destination["config"], "aws_role_arn": None},
            "credentials_keys": ["access_key_id", "secret_access_key"],
        }
        for destination in SIMPSON_CORP_ROUTES[
            ("/api/v1/bulk-exports/destinations", WORKSPACE_PROD_ID)
        ]
    ],
}

CONFIDENTIAL_CLIENT_WITH_LOOPBACK_REDIRECT = {
    ("/api/v1/platform/oauth/clients", None): {
        "clients": [
            {
                **client,
                "redirect_uris": [
                    "https://tools.simpson.corp/callback",
                    "http://localhost:2024/callback",
                ],
            }
            for client in SIMPSON_CORP_ROUTES[("/api/v1/platform/oauth/clients", None)][
                "clients"
            ]
        ],
    },
}


TRIAGE_WITH_REFERENCED_GCP_KEY = {
    ("/v2/deployments", WORKSPACE_DEV_ID): [
        {
            **SIMPSON_CORP_ROUTES[("/v2/deployments", WORKSPACE_DEV_ID)][0],
            "secret_references": [
                {
                    "name": "SERVICE_ACCOUNT_PRIVATE_KEY",
                    "secret_name": "s",
                    "secret_key": "k",
                }
            ],
        },
    ],
}


def _public_client_redirecting_to(uri: str):
    return {
        ("/api/v1/platform/oauth/clients", None): {
            "clients": [
                {**client, "client_type": "public", "redirect_uris": [uri]}
                for client in SIMPSON_CORP_ROUTES[
                    ("/api/v1/platform/oauth/clients", None)
                ]["clients"]
            ],
        },
    }


def _sync(neo4j_session, client: FakeLangSmithClient) -> None:
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=123456789,
        langsmith_pat="lsv2_pt_fake",
    )
    with patch.object(
        cartography.intel.langsmith, "LangSmithClient", return_value=client
    ):
        cartography.intel.langsmith.start_langsmith_ingestion(neo4j_session, config)


@pytest.fixture(autouse=True)
def _empty_graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")


@pytest.mark.parametrize(
    "fact_id, overrides, expected, evaluated",
    [
        pytest.param(
            "langsmith_api_key_never_expires",
            {},
            {PAT_ID, TRACING_KEY_ID, WORKSPACE_KEY_ID},
            4,
            id="never-expires",
        ),
        pytest.param(
            "langsmith_api_key_unused",
            ONLY_THESE_SERVICE_KEYS,
            {
                "aaaa0002-0000-4000-8000-000000000000",
                "aaaa0003-0000-4000-8000-000000000000",
            },
            4,
            id="unused",
        ),
        pytest.param(
            "langsmith_key_lifetime_uncapped", {}, set(), 1, id="lifetime-capped"
        ),
        pytest.param(
            "langsmith_key_lifetime_uncapped",
            _org_info(max_service_key_expiry_days=None),
            {LANGSMITH_ORG_ID},
            1,
            id="lifetime-uncapped",
        ),
        pytest.param(
            "langsmith_key_lifetime_uncapped",
            _org_info(max_tracing_key_expiry_days=None),
            {LANGSMITH_ORG_ID},
            1,
            id="tracing-key-lifetime-uncapped",
        ),
        pytest.param("langsmith_sso_not_enforced", {}, set(), 1, id="sso-enforced"),
        pytest.param(
            "langsmith_sso_not_enforced",
            _org_info(sso_only=False),
            {LANGSMITH_ORG_ID},
            1,
            id="sso-optional",
        ),
        pytest.param(
            "langsmith_sso_default_role_can_deploy",
            {},
            set(),
            1,
            id="default-role-read-only",
        ),
        pytest.param(
            "langsmith_sso_default_role_can_deploy",
            DEPLOY_CAPABLE_DEFAULT_ROLE,
            {SSO_PROVIDER_ID},
            1,
            id="default-role-can-deploy",
        ),
        pytest.param(
            "langsmith_public_share",
            _org_info(public_sharing_disabled=True),
            {f"run|{PUBLIC_RUN_ID}", f"repo|{PUBLIC_REPO_ID}"},
            2,
            id="shared-before-sharing-was-disabled",
        ),
        pytest.param(
            "langsmith_shareable_deployment",
            {},
            {SUPPORT_DEPLOYMENT_ID},
            2,
            id="shareable-deployment",
        ),
        pytest.param(
            "langsmith_deployment_static_cloud_credentials",
            {},
            set(),
            2,
            id="llm-keys-only",
        ),
        pytest.param(
            "langsmith_deployment_static_cloud_credentials",
            TRIAGE_WITH_AWS_KEYS,
            {TRIAGE_DEPLOYMENT_ID},
            2,
            id="aws-access-key",
        ),
        pytest.param(
            "langsmith_deployment_static_cloud_credentials",
            TRIAGE_WITH_REFERENCED_GCP_KEY,
            {TRIAGE_DEPLOYMENT_ID},
            2,
            id="referenced-gcp-key",
        ),
        pytest.param(
            "langsmith_webhook_plaintext",
            {},
            {PLAINTEXT_PROMPT_WEBHOOK_ID},
            2,
            id="plaintext-webhook",
        ),
        pytest.param(
            "langsmith_oauth_client_insecure_redirect",
            {},
            set(),
            1,
            id="https-redirects",
        ),
        pytest.param(
            "langsmith_oauth_client_insecure_redirect",
            CONFIDENTIAL_CLIENT_WITH_LOOPBACK_REDIRECT,
            {"langsmith-mcp-client"},
            1,
            id="confidential-loopback-redirect",
        ),
        pytest.param(
            "langsmith_oauth_client_insecure_redirect",
            _public_client_redirecting_to("http://LOCALHOST:8080/callback"),
            set(),
            1,
            id="public-loopback-redirect",
        ),
        pytest.param(
            "langsmith_oauth_client_insecure_redirect",
            _public_client_redirecting_to("HTTP://localhost.attacker.example/cb"),
            {"langsmith-mcp-client"},
            1,
            id="public-redirect-to-a-loopback-lookalike",
        ),
        pytest.param(
            "langsmith_bulk_export_static_credentials",
            {},
            set(),
            1,
            id="export-assumes-role",
        ),
        pytest.param(
            "langsmith_bulk_export_static_credentials",
            EXPORT_WITH_ACCESS_KEYS,
            {TRACE_EXPORT_ID},
            1,
            id="export-access-keys",
        ),
        pytest.param(
            "langsmith_agent_credential_for_disabled_member",
            {},
            {TRIAGE_CREDENTIAL_ID},
            3,
            id="agent-credential",
        ),
        pytest.param(
            "langsmith_tracing_key_of_disabled_member",
            {},
            {TRACING_KEY_ID},
            2,
            id="tracing-key",
        ),
        pytest.param(
            "langsmith_sso_default_role_can_deploy",
            {**DEPLOY_CAPABLE_DEFAULT_ROLE, **_org_info(jit_provisioning_enabled=None)},
            {SSO_PROVIDER_ID},
            1,
            id="jit-on-by-default",
        ),
        pytest.param(
            "langsmith_deployment_static_cloud_credentials",
            TRIAGE_WITH_GITHUB_APP_KEY,
            set(),
            2,
            id="non-cloud-private-key",
        ),
        pytest.param(
            "langsmith_agent_credential_for_disabled_member",
            INACTIVE_TRIAGE_CONNECTIONS,
            set(),
            3,
            id="inactive-agent-credential",
        ),
        pytest.param(
            "langsmith_tracing_key_of_disabled_member",
            EXPIRED_TRACING_KEYS,
            set(),
            2,
            id="expired-tracing-key",
        ),
    ],
)
def test_fact_flags_exactly_the_risky_assets(
    neo4j_session, fact_id, overrides, expected, evaluated
):
    # Arrange
    _sync(
        neo4j_session, FakeLangSmithClient(routes={**SIMPSON_CORP_ROUTES, **overrides})
    )
    fact = FACTS[fact_id]

    # Act
    rows = neo4j_session.run(fact.cypher_query).data()
    visual = neo4j_session.run(fact.cypher_visual_query).graph()
    count = neo4j_session.run(fact.cypher_count_query).single()["count"]

    # Assert
    assert {row[fact.asset_id_field] for row in rows} == expected
    assert {
        node["id"] for node in visual.nodes if fact.asset_label in node.labels
    } == expected
    assert count == evaluated


@pytest.mark.parametrize(
    "fact_id",
    [
        "langsmith_agent_credential_for_disabled_member",
        "langsmith_tracing_key_of_disabled_member",
    ],
)
def test_a_member_deactivated_only_in_another_organization_is_not_flagged(
    neo4j_session, fact_id
):
    """LangSmithUser is shared across organizations; deactivation is per organization."""
    # Arrange
    members = ("/api/v1/orgs/current/members/active", None)
    all_active = [
        {**member, "is_disabled": False} for member in SIMPSON_CORP_ROUTES[members]
    ]
    _sync(
        neo4j_session,
        FakeLangSmithClient(routes={**SIMPSON_CORP_ROUTES, members: all_active}),
    )
    neo4j_session.run(
        """
        MERGE (other:LangSmithOrganization {id: 'another-org'})
        WITH other
        MATCH (u:LangSmithUser)
        MERGE (other)-[:RESOURCE]->(m:LangSmithOrgMembership {id: 'another-org|' + u.id})
        SET m.is_disabled = true
        MERGE (u)-[:HAS_MEMBERSHIP]->(m)
        """
    )
    fact = FACTS[fact_id]

    # Act
    rows = neo4j_session.run(fact.cypher_query).data()
    visual = neo4j_session.run(fact.cypher_visual_query).data()

    # Assert
    assert rows == []
    assert visual == []
