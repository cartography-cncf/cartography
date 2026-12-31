"""
Workspace resources: secrets, resource tags, tracing projects and MCP gateways, the
resource tags applied to projects and deployments, the ways data leaves a workspace (see
the exposure module), plus OAuth clients.

Workspace resources need an ``X-Tenant-Id`` header and are fetched per
workspace, and each workspace is their sub-resource. A credential commonly holds
``workspaces:read`` in only some workspaces, so a failed fetch degrades to a warning and
skips cleanup in that workspace alone. OAuth clients are registered against the
organization, so they are read once per organization.
"""

import logging
from collections import Counter
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.langsmith import exposure
from cartography.intel.langsmith.util import cleanup_if_complete
from cartography.intel.langsmith.util import LangSmithClient
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.util import load_by_workspace
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.langsmith.bulkexportdestination import (
    LangSmithBulkExportDestinationSchema,
)
from cartography.models.langsmith.deployment import LangSmithDeploymentToResourceTagRel
from cartography.models.langsmith.mcpserver import LangSmithMcpServerSchema
from cartography.models.langsmith.oauthclient import LangSmithOAuthClientSchema
from cartography.models.langsmith.project import LangSmithProjectSchema
from cartography.models.langsmith.project import LangSmithProjectToResourceTagRel
from cartography.models.langsmith.publicshare import LangSmithPublicShareSchema
from cartography.models.langsmith.resourcetag import LangSmithResourceTagSchema
from cartography.models.langsmith.secret import LangSmithSecretSchema
from cartography.models.langsmith.webhook import LangSmithWebhookSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# The tracing project listing caps `limit` at 100.
_PROJECT_PAGE_SIZE = 100

# Tag value IDs applied to each resource, keyed by the taggings listing's resource type
# (for example "projects") and then by resource ID.
Taggings = dict[str, dict[str, list[str]]]


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: LangSmithClient,
    org_id: str,
    workspaces: list[dict[str, Any]],
    common_job_parameters: dict[str, Any],
) -> None:
    secrets: dict[str, list[dict[str, Any]]] = {}
    tags: dict[str, list[dict[str, Any]]] = {}
    mcp_servers: dict[str, list[dict[str, Any]]] = {}
    shares: dict[str, list[dict[str, Any]]] = {}
    webhooks: dict[str, list[dict[str, Any]]] = {}
    exports: dict[str, list[dict[str, Any]]] = {}
    tagged: dict[str, list[tuple[CartographyRelSchema, list[dict[str, Any]]]]] = {}
    complete: dict[str, set[str]] = {
        "secrets": set(),
        "tags": set(),
        "mcp": set(),
        "taggings": set(),
        "shares": set(),
        "webhooks": set(),
        "exports": set(),
    }
    unconnected_vendors: Counter[str] = Counter()

    for workspace in workspaces:
        workspace_id = workspace["id"]

        raw_secrets, ok = get_secrets(client, org_id, workspace_id)
        secrets[workspace_id] = transform_secrets(workspace_id, raw_secrets)
        if ok:
            complete["secrets"].add(workspace_id)

        tags[workspace_id], ok = get_tags(client, org_id, workspace_id)
        if ok:
            complete["tags"].add(workspace_id)

        # A resource whose taggings couldn't be read must not lose its TAGGED edges in
        # cleanup: a dropped tag could hide a deny policy.
        taggings, taggings_ok = get_taggings(client, org_id, workspace_id)
        tagged[workspace_id] = [
            (
                LangSmithProjectToResourceTagRel(),
                transform_project_tags(taggings.get("projects", {})),
            ),
            (
                LangSmithDeploymentToResourceTagRel(),
                transform_deployment_tags(taggings.get("deployments", {})),
            ),
        ]
        if taggings_ok:
            complete["taggings"].add(workspace_id)

        rows, ok = get_projects(client, org_id, workspace_id)
        load(
            neo4j_session,
            LangSmithProjectSchema(),
            rows,
            ORG_ID=org_id,
            WORKSPACE_ID=workspace_id,
            lastupdated=common_job_parameters["UPDATE_TAG"],
        )
        if ok:
            GraphJob.from_node_schema(
                LangSmithProjectSchema(),
                {**common_job_parameters, "WORKSPACE_ID": workspace_id},
            ).run(neo4j_session)

        mcp_servers[workspace_id], ok = get_mcp_servers(
            client, org_id, workspace_id, unconnected_vendors=unconnected_vendors
        )
        if ok:
            complete["mcp"].add(workspace_id)

        shares[workspace_id], ok = exposure.get_public_shares(
            client, org_id, workspace_id
        )
        if ok:
            complete["shares"].add(workspace_id)

        webhooks[workspace_id], ok = exposure.get_webhooks(client, org_id, workspace_id)
        if ok:
            complete["webhooks"].add(workspace_id)

        exports[workspace_id], ok = exposure.get_bulk_export_destinations(
            client, org_id, workspace_id
        )
        if ok:
            complete["exports"].add(workspace_id)

    if unconnected_vendors:
        logger.info(
            "LangSmith MCP gateways could not be listed in organization %s, so their "
            "cleanup is skipped: %s. The vendor answered 400, which it does when the "
            "syncing user has no connection to it, the workspace has no vendor "
            "configuration, or the caller has no user identity.",
            org_id,
            ", ".join(
                f"{vendor} in {count} workspace(s)"
                for vendor, count in sorted(unconnected_vendors.items())
            ),
        )

    for schema, rows_by_workspace, complete_ids in (
        (LangSmithSecretSchema(), secrets, complete["secrets"]),
        (LangSmithResourceTagSchema(), tags, complete["tags"]),
        (LangSmithMcpServerSchema(), mcp_servers, complete["mcp"]),
        (LangSmithPublicShareSchema(), shares, complete["shares"]),
        (LangSmithWebhookSchema(), webhooks, complete["webhooks"]),
        (LangSmithBulkExportDestinationSchema(), exports, complete["exports"]),
    ):
        load_by_workspace(
            neo4j_session,
            schema,
            rows_by_workspace,
            complete_ids,
            common_job_parameters,
        )
    # Projects load inside the loop and tags just above, so both ends of each edge exist.
    load_tagged(
        neo4j_session,
        tagged,
        complete["taggings"],
        common_job_parameters["UPDATE_TAG"],
    )

    # OAuth clients belong to the organization, not to a workspace.
    oauth_clients, oauth_clients_complete = get_oauth_clients(client, org_id)
    load(
        neo4j_session,
        LangSmithOAuthClientSchema(),
        oauth_clients,
        lastupdated=common_job_parameters["UPDATE_TAG"],
        ORG_ID=org_id,
    )
    cleanup_if_complete(
        neo4j_session,
        LangSmithOAuthClientSchema(),
        oauth_clients_complete,
        common_job_parameters,
    )


@timeit
def get_secrets(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """
    List a workspace's secret key names.

    This deliberately uses /workspaces/current/secrets, which returns key names only. The
    sibling /secrets/encrypted route returns secret material and is never called.
    """
    try:
        return (
            client.get(
                "/api/v1/workspaces/current/secrets",
                org_id=org_id,
                tenant_id=workspace_id,
            ),
            True,
        )
    except LangSmithFetchError as err:
        logger.warning(
            "Skipping LangSmith secrets for workspace %s: %s", workspace_id, err
        )
        return [], err.not_found


def transform_secrets(
    workspace_id: str, secrets: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    return [
        {
            "id": f"{workspace_id}|{secret['key']}",
            "key": secret["key"],
            "workspace_id": workspace_id,
        }
        for secret in secrets
    ]


@timeit
def get_tags(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """Fetch the workspace's attribute-based access control tag vocabulary."""
    try:
        tag_keys = client.get(
            "/api/v1/workspaces/current/tag-keys",
            org_id=org_id,
            tenant_id=workspace_id,
        )
    except LangSmithFetchError as err:
        logger.warning(
            "Skipping LangSmith resource tags for workspace %s: %s", workspace_id, err
        )
        return [], err.not_found

    tags = []
    complete = True
    for tag_key in tag_keys:
        try:
            tag_values = client.get(
                f"/api/v1/workspaces/current/tag-keys/{tag_key['id']}/tag-values",
                org_id=org_id,
                tenant_id=workspace_id,
            )
        except LangSmithFetchError as err:
            logger.warning(
                "Skipping LangSmith tag values for tag key %s: %s", tag_key["id"], err
            )
            complete = complete and err.not_found
            continue
        for tag_value in tag_values:
            tags.append(
                {
                    "id": tag_value["id"],
                    "key": tag_key.get("key") or tag_key.get("name"),
                    "value": tag_value.get("value") or tag_value.get("name"),
                    "key_id": tag_key["id"],
                    "workspace_id": workspace_id,
                }
            )
    return tags, complete


@timeit
def get_taggings(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[Taggings, bool]:
    """
    Fetch the workspace's taggings: which tag values are applied to which resources.

    The listing groups each tag value's resources by type, such as projects and deployments. It's inverted here so each resource can look up its tag values.
    """
    try:
        payload = client.get(
            "/api/v1/workspaces/current/taggings",
            org_id=org_id,
            tenant_id=workspace_id,
        )
    except LangSmithFetchError as err:
        logger.warning(
            "Skipping LangSmith resource taggings for workspace %s: %s",
            workspace_id,
            err,
        )
        return {}, err.not_found

    taggings: Taggings = {}
    for tagging in payload:
        for resource_type, resources in (tagging.get("resources") or {}).items():
            by_resource = taggings.setdefault(resource_type, {})
            for resource in resources or []:
                by_resource.setdefault(resource["resource_id"], []).append(
                    tagging["tag_value_id"]
                )
    return taggings, True


@timeit
def get_projects(
    client: LangSmithClient,
    org_id: str,
    workspace_id: str,
) -> tuple[list[dict[str, Any]], bool]:
    """Fetch the workspace's tracing projects."""
    try:
        projects = client.get_paginated(
            "/api/v1/sessions",
            params={"reference_free": "true", "skip_enrichment": "true"},
            org_id=org_id,
            tenant_id=workspace_id,
            page_size=_PROJECT_PAGE_SIZE,
        )
    except LangSmithFetchError as err:
        logger.warning(
            "Skipping LangSmith projects for workspace %s: %s", workspace_id, err
        )
        return [], err.not_found

    return [
        {
            "id": project["id"],
            "name": project.get("name"),
            "description": project.get("description"),
            "start_time": project.get("start_time"),
            "trace_tier": project.get("trace_tier"),
            "workspace_id": workspace_id,
        }
        for project in projects
    ], True


def transform_project_tags(
    tag_value_ids: dict[str, list[str]],
) -> list[dict[str, Any]]:
    """Flatten the tag values applied to each project into one record per edge."""
    return [
        {"project_id": project_id, "tag_value_id": tag_value_id}
        for project_id, values in tag_value_ids.items()
        for tag_value_id in values
    ]


def transform_deployment_tags(
    tag_value_ids: dict[str, list[str]],
) -> list[dict[str, Any]]:
    """Flatten the tag values applied to each deployment into one record per edge."""
    return [
        {"deployment_id": deployment_id, "tag_value_id": tag_value_id}
        for deployment_id, values in tag_value_ids.items()
        for tag_value_id in values
    ]


@timeit
def get_oauth_clients(
    client: LangSmithClient, org_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """
    Fetch third-party apps registered to call the LangSmith API through OAuth.

    Clients are registered against the organization and the listing needs
    organization:read, so it is read once per organization. LangSmith answers 404 when
    the organization has not enabled the feature, which is an empty answer.
    """
    try:
        payload = client.get("/api/v1/platform/oauth/clients", org_id=org_id)
    except LangSmithFetchError as err:
        logger.warning("Skipping LangSmith OAuth clients: %s", err)
        return [], err.not_found
    return payload.get("clients") or [], True


@timeit
def get_mcp_servers(
    client: LangSmithClient,
    org_id: str,
    workspace_id: str,
    unconnected_vendors: Counter[str] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """
    Fetch the vendor-managed MCP gateways a workspace exposes.

    Each MCP vendor is listed first, then its gateways, because the gateway route is
    keyed by vendor slug. The vendor listing is a static catalog, and the gateway route
    proxies to the vendor using the calling user's own connection to it. A credential
    without one (any service key, or a user who never connected the vendor) gets a 400,
    which says nothing about whether gateways exist, so the listing is incomplete. That
    is the common case, so each one is tallied in ``unconnected_vendors`` for a single
    summary line rather than logged per workspace.
    """
    try:
        vendor_payload = client.get(
            "/api/v1/platform/mcp-vendors", org_id=org_id, tenant_id=workspace_id
        )
    except LangSmithFetchError as err:
        logger.warning(
            "Skipping LangSmith MCP vendors for workspace %s: %s", workspace_id, err
        )
        return [], err.not_found

    servers: list[dict[str, Any]] = []
    complete = True
    for vendor in vendor_payload.get("mcp_vendors") or []:
        vendor_slug = vendor.get("vendor_id") or vendor.get("name")
        if not vendor_slug:
            continue
        try:
            gateways = client.get_paginated_envelope(
                f"/api/v1/platform/mcp-vendors/{vendor_slug}/mcp-servers",
                key="items",
                org_id=org_id,
                tenant_id=workspace_id,
            )
        except LangSmithFetchError as err:
            logger.warning(
                "Skipping LangSmith MCP gateways for vendor %s in workspace %s: %s",
                vendor_slug,
                workspace_id,
                err,
            )
            complete = complete and err.not_found
            continue
        except requests.HTTPError as err:
            status = err.response.status_code if err.response is not None else None
            if status == 501:
                # LangSmith lists this vendor in its catalog but cannot list gateways
                # for it, so there is nothing it could return.
                continue
            # The vendor answers 400 when the calling user has no connection to it
            # ("Please connect your Arcade account first"), when the workspace has no
            # vendor configuration, or when the caller has no user identity. Gateways
            # may still exist, so they must not be cleaned up.
            if status == 400:
                logger.debug(
                    "LangSmith MCP vendor %s could not list gateways in workspace %s: %s",
                    vendor_slug,
                    workspace_id,
                    err,
                )
                complete = False
                if unconnected_vendors is not None:
                    unconnected_vendors[vendor_slug] += 1
                continue
            raise
        for gateway in gateways:
            servers.append(_transform_mcp_server(gateway, workspace_id, vendor_slug))
    return servers, complete


def _transform_mcp_server(
    server: dict[str, Any],
    workspace_id: str,
    vendor: str | None,
) -> dict[str, Any]:
    tool_filter = server.get("tool_filter") or {}
    return {
        "id": server["id"],
        "name": server.get("name"),
        "slug": server.get("slug"),
        "description": server.get("description"),
        "url": server.get("url"),
        "vendor": vendor,
        "auth_type": server.get("auth_type"),
        "status": server.get("status"),
        "tool_names": tool_filter.get("allowed") or tool_filter.get("tools") or [],
        "created_at": server.get("created_at"),
        "updated_at": server.get("updated_at"),
        "workspace_id": workspace_id,
    }


@timeit
def load_tagged(
    neo4j_session: neo4j.Session,
    tagged: dict[str, list[tuple[CartographyRelSchema, list[dict[str, Any]]]]],
    complete_workspace_ids: set[str],
    update_tag: int,
) -> None:
    """
    Load the TAGGED edges from projects and deployments, then clean them up in each
    workspace whose taggings were read in full.

    The edges are scoped to the workspace the taggings were read in, like the nodes at
    both ends, so a workspace whose taggings can't be read keeps its edges without
    blocking cleanup in the others.
    """
    for workspace_id, rels in tagged.items():
        for rel, records in rels:
            load_matchlinks(
                neo4j_session,
                rel,
                records,
                lastupdated=update_tag,
                _sub_resource_label="LangSmithWorkspace",
                _sub_resource_id=workspace_id,
            )
    for workspace_id in sorted(complete_workspace_ids):
        for rel, _ in tagged[workspace_id]:
            GraphJob.from_matchlink(
                rel, "LangSmithWorkspace", workspace_id, update_tag
            ).run(neo4j_session)
    skipped = set(tagged) - complete_workspace_ids
    if skipped:
        logger.warning(
            "Skipping LangSmith project and deployment tag cleanup in %d workspace(s) "
            "whose taggings could not be read (%s); their existing edges are kept.",
            len(skipped),
            ", ".join(sorted(skipped)),
        )
