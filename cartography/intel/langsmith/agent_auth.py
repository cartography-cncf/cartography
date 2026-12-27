"""
Ingest the OAuth credentials that let LangSmith agents act on a human's behalf.

An agent obtains a token from a configured third-party OAuth provider, scoped to the human
who authorized it, and can then call that provider's API as them. This module inventories
those grants: which agent, on behalf of which user, against which provider, with what
scopes and expiry.

Only metadata is collected. No access token, refresh token or client secret is requested,
and none is returned by the endpoints used here.
"""

import logging
import re
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.langsmith.util import agent_node_id
from cartography.intel.langsmith.util import cleanup_if_complete
from cartography.intel.langsmith.util import group_by_workspace
from cartography.intel.langsmith.util import LangSmithClient
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.util import load_by_workspace
from cartography.intel.langsmith.util import resolve_ls_user_id
from cartography.models.langsmith.agent import LangSmithAgentSchema
from cartography.models.langsmith.agentcredential import LangSmithAgentCredentialSchema
from cartography.models.langsmith.oauthprovider import LangSmithOAuthProviderSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Agent auth keys connections on assistant ids, which LangGraph issues as UUIDs. Agent
# registry ids are user-chosen slugs the route can't resolve: it answers 400 or 500.
_ASSISTANT_ID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: LangSmithClient,
    org_id: str,
    workspaces: list[dict[str, Any]],
    agents: list[dict[str, Any]],
    user_lookup: dict[str, str],
    agent_workspace_ids: set[str],
    common_job_parameters: dict[str, Any],
) -> None:
    providers, providers_complete = get_providers(client, org_id, workspaces)
    connections, unread_workspace_ids = get_connections(client, org_id, agents)
    # Resolve each credential's provider slug to that provider's UUID within this
    # organization. Slugs are operator-chosen, so matching on one would happily link a
    # credential to another organization's identically named provider.
    provider_uuid_by_slug = {
        provider["provider_id"]: provider["id"] for provider in providers
    }
    credentials = transform_credentials(
        connections, user_lookup, provider_uuid_by_slug, org_id
    )
    # A credential can name an agent that no deployment reported, so top up the inventory.
    extra_agents = transform_missing_agents(credentials, agents)

    load_providers(
        neo4j_session, providers, org_id, common_job_parameters["UPDATE_TAG"]
    )
    cleanup_if_complete(
        neo4j_session,
        LangSmithOAuthProviderSchema(),
        providers_complete,
        common_job_parameters,
    )
    # Connections are only fetched for agents we know about, and an agent can be known
    # only through its connections, so both need the workspace's agents and connections
    # read in full. A cold deployment must not be mistaken for "these no longer exist".
    complete_workspace_ids = agent_workspace_ids - unread_workspace_ids
    # Agents must land before credentials so the HAS_CREDENTIAL edges match.
    load_by_workspace(
        neo4j_session,
        LangSmithAgentSchema(),
        group_by_workspace(agents + extra_agents, workspaces),
        complete_workspace_ids,
        common_job_parameters,
    )
    # A credential's FOR_PROVIDER edge is resolved through the provider listing, so
    # cleaning credentials after a failed provider fetch would prune those edges.
    load_by_workspace(
        neo4j_session,
        LangSmithAgentCredentialSchema(),
        group_by_workspace(credentials, workspaces),
        complete_workspace_ids if providers_complete else set(),
        common_job_parameters,
    )


@timeit
def get_providers(
    client: LangSmithClient,
    org_id: str,
    workspaces: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], bool]:
    """
    Fetch the OAuth providers agents can obtain tokens from.

    Neither route depends on the workspace: /v2/auth/providers lists the organization's
    providers, and /v2/auth/platform-providers lists a global, platform-owned set. Both
    are gated on the workspace-scoped deployments:read permission, though, so each is
    tried workspace by workspace until one answers. The listing is complete once both
    have answered.
    """
    providers: dict[str, dict[str, Any]] = {}
    complete = True
    for path, is_platform in (
        ("/v2/auth/providers", False),
        ("/v2/auth/platform-providers", True),
    ):
        rows, ok = _first_readable(client, org_id, workspaces, path)
        complete = complete and ok
        for row in rows:
            providers[row["id"]] = transform_provider(row, is_platform=is_platform)
    return list(providers.values()), complete


def _first_readable(
    client: LangSmithClient,
    org_id: str,
    workspaces: list[dict[str, Any]],
    path: str,
) -> tuple[list[dict[str, Any]], bool]:
    """Read a workspace-independent listing through the first workspace that allows it."""
    failed: list[str] = []
    last_error: LangSmithFetchError | None = None
    for workspace in workspaces:
        try:
            rows = client.get(path, org_id=org_id, tenant_id=workspace["id"], host=True)
        except LangSmithFetchError as err:
            if err.not_found:
                # The route is not served for this organization: nothing to list.
                return [], True
            failed.append(workspace["id"])
            last_error = err
            continue
        if failed:
            logger.debug(
                "LangSmith %s failed in %d workspace(s) before one answered",
                path,
                len(failed),
            )
        return rows, True
    if not workspaces:
        # Nothing was read, so this is not a complete, empty answer: report it
        # incomplete so provider cleanup keeps what an earlier sync found.
        return [], False
    logger.warning(
        "Skipping LangSmith %s: it failed in all %d workspace(s); last error: %s",
        path,
        len(failed),
        last_error,
    )
    return [], False


@timeit
def get_connections(
    client: LangSmithClient,
    org_id: str,
    agents: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], set[str]]:
    """
    Fetch each agent's OAuth connections in the workspace the agent belongs to, and
    return the workspaces where an agent's connections could not be read.

    This route takes the agent from the path rather than from the caller's identity, so it
    gives the organization-wide view of which agent holds which user's token.
    """
    connections: dict[str, dict[str, Any]] = {}
    unread_workspace_ids: set[str] = set()
    for agent_id, workspace_id in sorted(
        {
            (agent["agent_id"], agent["workspace_id"])
            for agent in agents
            if _ASSISTANT_ID.match(agent["agent_id"] or "")
        }
    ):
        try:
            payload = client.get(
                f"/v2/auth/agents/{agent_id}/connections",
                org_id=org_id,
                tenant_id=workspace_id,
                host=True,
            )
        except LangSmithFetchError as err:
            # 404 means agent auth has never seen this agent: it holds no
            # connections. Anything else hides connections that may exist.
            if not err.not_found:
                logger.warning(
                    "Skipping LangSmith connections for agent %s in workspace %s: %s",
                    agent_id,
                    workspace_id,
                    err,
                )
                unread_workspace_ids.add(workspace_id)
            continue
        except requests.HTTPError as err:
            # LangSmith answers 400 for some agents. One agent must not fail the sync,
            # but its connections may still exist, so they must not be cleaned up.
            if err.response is None or err.response.status_code != 400:
                raise
            logger.warning(
                "Skipping LangSmith connections for agent %s in workspace %s: %s",
                agent_id,
                workspace_id,
                err,
            )
            unread_workspace_ids.add(workspace_id)
            continue
        for row in payload.get("data") or []:
            connections.setdefault(row["id"], {**row, "workspace_id": workspace_id})
    return list(connections.values()), unread_workspace_ids


def transform_provider(
    provider: dict[str, Any],
    is_platform: bool,
) -> dict[str, Any]:
    """Shape an OAuth provider for ingest. Client secrets are not returned by the API."""
    return {
        "id": provider["id"],
        "provider_id": provider["provider_id"],
        "name": provider.get("name"),
        "provider_type": provider.get("provider_type"),
        "client_id": provider.get("client_id"),
        "auth_url": provider.get("auth_url"),
        "token_url": provider.get("token_url"),
        "mcp_server_url": provider.get("mcp_server_url"),
        "uses_pkce": provider.get("uses_pkce"),
        "token_endpoint_auth_method": provider.get("token_endpoint_auth_method"),
        "is_dynamic_client": provider.get("is_dynamic_client"),
        "allowed_redirect_uris": provider.get("allowed_redirect_uris") or [],
        "is_platform_provider": is_platform,
        "created_at": provider.get("created_at"),
        "updated_at": provider.get("updated_at"),
    }


def transform_credentials(
    connections: list[dict[str, Any]],
    user_lookup: dict[str, str],
    provider_uuid_by_slug: dict[str, str],
    org_id: str,
) -> list[dict[str, Any]]:
    """
    Shape agent connections for ingest.

    created_by names the human who authorized the connection. It is not documented which
    identifier it carries, and it has been observed as a user id, an email address and a
    bare username, so it is resolved through a lookup covering all of those.

    oauth_token_id is an opaque reference to the stored token; no token material is present
    in this payload and none is requested.
    """
    transformed = []
    for connection in connections:
        transformed.append(
            {
                "id": connection["id"],
                "agent_id": (
                    agent_node_id(
                        org_id, connection["workspace_id"], connection["agent_id"]
                    )
                    if connection.get("agent_id")
                    else None
                ),
                "raw_agent_id": connection.get("agent_id"),
                "workspace_id": connection["workspace_id"],
                "provider_id": connection.get("provider_id"),
                "provider_uuid": (
                    provider_uuid_by_slug.get(connection["provider_id"])
                    if connection.get("provider_id")
                    else None
                ),
                "provider_account_label": connection.get("provider_account_label"),
                "scopes": connection.get("scopes") or [],
                "expires_at": connection.get("expires_at"),
                "status": connection.get("status"),
                "oauth_token_id": connection.get("oauth_token_id"),
                "created_at": connection.get("created_at"),
                "owner_ls_user_id": resolve_ls_user_id(
                    connection.get("created_by"), user_lookup
                ),
            }
        )
    return transformed


def transform_missing_agents(
    credentials: list[dict[str, Any]],
    known_agents: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Create agent records for agents named by a credential but not seen on a deployment."""
    known = {agent["id"] for agent in known_agents}
    extra: dict[str, dict[str, Any]] = {}
    for credential in credentials:
        agent_id = credential.get("agent_id")
        if not agent_id or agent_id in known or agent_id in extra:
            continue
        extra[agent_id] = {
            "id": agent_id,
            "agent_id": credential.get("raw_agent_id"),
            "workspace_id": credential.get("workspace_id"),
            "environments": [],
            "deployment_ids": [],
        }
    return list(extra.values())


@timeit
def load_providers(
    neo4j_session: neo4j.Session,
    providers: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        LangSmithOAuthProviderSchema(),
        providers,
        lastupdated=update_tag,
        ORG_ID=org_id,
    )
