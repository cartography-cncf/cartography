import copy
from typing import Any

import requests

from cartography.intel.langsmith.util import LangSmithFetchError
from tests.data.langsmith import agent_auth
from tests.data.langsmith import apikeys
from tests.data.langsmith import deployments
from tests.data.langsmith import organizations
from tests.data.langsmith import roles
from tests.data.langsmith import user_groups
from tests.data.langsmith import users
from tests.data.langsmith import workspace_resources
from tests.data.langsmith.workspaces import LANGSMITH_WORKSPACES
from tests.data.langsmith.workspaces import WORKSPACE_DEV_ID
from tests.data.langsmith.workspaces import WORKSPACE_PROD_ID

Route = tuple[str, str | None]

WORKSPACE_IDS = (WORKSPACE_PROD_ID, WORKSPACE_DEV_ID)


def _per_workspace(path: str, payloads: dict[str, Any]) -> dict[Route, Any]:
    return {
        (path, workspace_id): payloads[workspace_id] for workspace_id in WORKSPACE_IDS
    }


def _same_in_every_workspace(path: str, payload: Any) -> dict[Route, Any]:
    return {(path, workspace_id): payload for workspace_id in WORKSPACE_IDS}


def _user_group_routes() -> dict[Route, Any]:
    prefix = "/api/v1/platform/orgs/current/user-groups"
    routes: dict[Route, Any] = {(prefix, None): user_groups.LANGSMITH_USER_GROUPS}
    for listing, payloads in (
        ("members", user_groups.LANGSMITH_USER_GROUP_MEMBERS),
        ("workspaces", user_groups.LANGSMITH_USER_GROUP_GRANTS),
        ("access-policies", user_groups.LANGSMITH_USER_GROUP_POLICIES),
    ):
        for group_id, payload in payloads.items():
            routes[(f"{prefix}/{group_id}/{listing}", None)] = payload
    return routes


# LangSmith rejects listing a workspace-scoped user group's workspace grants.
USER_GROUP_FAILURES: dict[Route, int | None] = {
    (
        f"/api/v1/platform/orgs/current/user-groups/{user_groups.SUPPORT_PROD_GROUP_ID}"
        "/workspaces",
        None,
    ): 400,
}


TAG_KEY_ID = workspace_resources.LANGSMITH_TAG_KEYS[WORKSPACE_PROD_ID][0]["id"]

# What the LangSmith API answers for the Simpson Corp organization, keyed by
# (path, X-Tenant-Id). Paginated listings are stored already unwrapped, the way the real
# client returns them.
SIMPSON_CORP_ROUTES: dict[Route, Any] = {
    ("/api/v1/workspaces", None): LANGSMITH_WORKSPACES,
    ("/api/v1/orgs/current/info", None): organizations.LANGSMITH_ORG_INFO,
    ("/api/v1/orgs/current/roles", None): roles.LANGSMITH_ROLES,
    ("/api/v1/orgs/current/members/active", None): users.LANGSMITH_ACTIVE_ORG_MEMBERS,
    ("/api/v1/orgs/current/members/pending", None): users.LANGSMITH_PENDING_ORG_MEMBERS,
    **_per_workspace(
        "/api/v1/workspaces/current/members", users.LANGSMITH_WORKSPACE_MEMBERS
    ),
    ("/api/v1/service-accounts", None): apikeys.LANGSMITH_SERVICE_ACCOUNTS,
    ("/api/v1/orgs/current/service-keys", None): apikeys.LANGSMITH_SERVICE_KEYS,
    (
        "/api/v1/orgs/current/members/personal-access-tokens",
        None,
    ): apikeys.LANGSMITH_PATS,
    ("/api/v1/platform/orgs/current/scim/tokens", None): apikeys.LANGSMITH_SCIM_TOKENS,
    ("/api/v1/orgs/current/tracing-keys", None): apikeys.LANGSMITH_TRACING_KEYS,
    **_per_workspace("/api/v1/api-key", apikeys.LANGSMITH_WORKSPACE_KEYS),
    (
        "/api/v1/orgs/current/sso-settings",
        None,
    ): workspace_resources.LANGSMITH_SSO_SETTINGS,
    (
        "/api/v1/platform/orgs/current/access-policies",
        None,
    ): workspace_resources.LANGSMITH_ACCESS_POLICIES,
    ("/orgs/current/data-planes", None): workspace_resources.LANGSMITH_DATA_PLANES,
    **_user_group_routes(),
    **_per_workspace("/v2/deployments", deployments.LANGSMITH_DEPLOYMENTS),
    **_per_workspace("/api/v1/agents", deployments.LANGSMITH_AGENT_LISTINGS),
    **_same_in_every_workspace(
        "/v2/auth/providers", agent_auth.LANGSMITH_OAUTH_PROVIDERS
    ),
    **_same_in_every_workspace("/v2/auth/platform-providers", []),
    (
        f"/v2/auth/agents/{deployments.SUPPORT_AGENT_ID}/connections",
        WORKSPACE_PROD_ID,
    ): agent_auth.LANGSMITH_AGENT_CONNECTIONS[deployments.SUPPORT_AGENT_ID],
    (
        f"/v2/auth/agents/{deployments.TRIAGE_AGENT_ID}/connections",
        WORKSPACE_DEV_ID,
    ): agent_auth.LANGSMITH_AGENT_CONNECTIONS[deployments.TRIAGE_AGENT_ID],
    **_per_workspace(
        "/api/v1/workspaces/current/secrets", workspace_resources.LANGSMITH_SECRETS
    ),
    **_per_workspace(
        "/api/v1/workspaces/current/tag-keys", workspace_resources.LANGSMITH_TAG_KEYS
    ),
    (
        f"/api/v1/workspaces/current/tag-keys/{TAG_KEY_ID}/tag-values",
        WORKSPACE_PROD_ID,
    ): workspace_resources.LANGSMITH_TAG_VALUES[TAG_KEY_ID],
    **_per_workspace("/api/v1/sessions", workspace_resources.LANGSMITH_PROJECTS),
    **_per_workspace(
        "/api/v1/workspaces/current/taggings", workspace_resources.LANGSMITH_TAGGINGS
    ),
    (
        "/api/v1/platform/oauth/clients",
        None,
    ): workspace_resources.LANGSMITH_OAUTH_CLIENTS,
    **_per_workspace(
        "/api/v1/platform/mcp-vendors", workspace_resources.LANGSMITH_MCP_VENDORS
    ),
    **_per_workspace(
        "/api/v1/workspaces/current/shared", workspace_resources.LANGSMITH_SHARED
    ),
    **_per_workspace("/api/v1/repos", workspace_resources.LANGSMITH_PUBLIC_REPOS),
    **_per_workspace("/api/v1/runs/rules", workspace_resources.LANGSMITH_RUN_RULES),
    **_per_workspace(
        "/api/v1/prompt-webhooks", workspace_resources.LANGSMITH_PROMPT_WEBHOOKS
    ),
    **_per_workspace(
        "/api/v1/bulk-exports/destinations",
        workspace_resources.LANGSMITH_BULK_EXPORT_DESTINATIONS,
    ),
    (
        "/api/v1/platform/mcp-vendors/arcade/mcp-servers",
        WORKSPACE_PROD_ID,
    ): workspace_resources.LANGSMITH_MCP_SERVERS["arcade"],
}


def _http_error(status: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(f"{status} Client Error", response=response)


class FakeLangSmithClient:
    """
    Stands in for LangSmithClient at the HTTP boundary.

    Unknown routes answer 404, as the real API does. Routes in ``failures`` fail with the
    given status, or with a timeout when the status is None, the way the real client
    reports them. A ``view`` query parameter is part of the route:
    ``("/orgs/current/data-planes?view=SUMMARY", None)`` answers the summary view only.
    """

    def __init__(
        self,
        routes: dict[Route, Any] | None = None,
        failures: dict[Route, int | None] | None = None,
    ) -> None:
        self.routes = SIMPSON_CORP_ROUTES if routes is None else routes
        self.failures = {**USER_GROUP_FAILURES, **(failures or {})}

    def get(
        self,
        path: str,
        *,
        tenant_id: str | None = None,
        params: dict[str, Any] | None = None,
        **_: Any,
    ) -> Any:
        view = (params or {}).get("view")
        route = (f"{path}?view={view}" if view else path, tenant_id)
        if route in self.failures:
            status = self.failures[route]
            if status == 400:
                # The real client raises other client errors as they are.
                raise _http_error(status)
            raise LangSmithFetchError(path, status, f"HTTP {status or 'timeout'}")
        if route not in self.routes:
            raise LangSmithFetchError(path, 404, "HTTP 404")
        # Callers annotate the rows they receive, so hand out copies.
        return copy.deepcopy(self.routes[route])

    get_paginated = get
    get_paginated_envelope = get
    get_cursor_paginated = get
