"""
Ways a workspace's data leaves LangSmith: public share links, public repos, webhooks that receive runs or prompt changes, and bulk exports to object storage.

Only metadata is kept. A share token is the credential for its public URL, a webhook URL
often embeds a secret (a Slack incoming-webhook URL is one), and webhook headers carry
auth, so none of them reach the graph: a share keeps the id of what it exposes, and a
webhook keeps only its URL's scheme and host.
"""

import logging
import re
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from cartography.intel.langsmith.util import host_of
from cartography.intel.langsmith.util import LangSmithClient
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.util import without_credentials
from cartography.util import timeit

logger = logging.getLogger(__name__)

# The repo listing returns only prompts unless it's asked for every type.
_REPO_TYPES = ["prompt", "file", "agent", "skill"]

# S3's own endpoints, such as s3.eu-west-1.amazonaws.com. Other AWS hosts, such as a load
# balancer in front of MinIO, can serve buckets that aren't Amazon's.
_AMAZON_S3_HOST = re.compile(
    r"(^|\.)s3([.-](dualstack|fips|accelerate|external-1|[a-z]{2}(-[a-z]+)+-\d+))*"
    r"\.amazonaws\.com(\.cn)?$"
)


@timeit
def get_public_shares(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """
    List the workspace's public share links and its public repos.

    Both are read even when the organization disables public sharing: LangSmith documents
    that setting as stopping new shares, not as withdrawing the ones that exist.
    """
    shared, shared_complete = _read(
        lambda: client.get_paginated_envelope(
            "/api/v1/workspaces/current/shared",
            key="entities",
            org_id=org_id,
            tenant_id=workspace_id,
        ),
        "public shares",
        workspace_id,
    )
    repos, repos_complete = _read(
        lambda: client.get_cursor_paginated(
            "/api/v1/repos",
            key="repos",
            params={
                "is_public": "true",
                # An archived repo stays public, but the listing hides it by default.
                "is_archived": "allow",
                "repo_types": _REPO_TYPES,
                "tenant_id": workspace_id,
            },
            org_id=org_id,
            tenant_id=workspace_id,
        ),
        "public repos",
        workspace_id,
    )
    shares = [transform_shared_entity(entity, workspace_id) for entity in shared]
    shares.extend(
        transform_public_repo(repo, workspace_id)
        for repo in repos
        # The listing covers every organization's public repos. tenant_id narrows it to
        # this workspace, and a server that ignores the filter must not widen it.
        if repo.get("tenant_id") == workspace_id and repo.get("is_public")
    )
    return shares, shared_complete and repos_complete


def transform_shared_entity(
    entity: dict[str, Any], workspace_id: str
) -> dict[str, Any]:
    share_type = entity["type"]
    entity_id = entity[f"{share_type}_id"]
    # Applications choose thread ids, so one is unique only within its project.
    scope = f"{entity['session_id']}|" if share_type == "thread" else ""
    return {
        "id": f"{share_type}|{scope}{entity_id}",
        "share_type": share_type,
        "entity_id": entity_id,
        # Threads have no name.
        "entity_name": entity.get(f"{share_type}_name"),
        "project_id": entity.get("session_id"),
        "project_name": entity.get("session_name"),
        "created_at": entity.get("created_at"),
        "workspace_id": workspace_id,
    }


def transform_public_repo(repo: dict[str, Any], workspace_id: str) -> dict[str, Any]:
    return {
        "id": f"repo|{repo['id']}",
        "share_type": "repo",
        "entity_id": repo["id"],
        "entity_name": repo.get("full_name") or repo.get("repo_handle"),
        "repo_type": repo.get("repo_type"),
        "created_at": repo.get("created_at"),
        "workspace_id": workspace_id,
    }


@timeit
def get_webhooks(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """List the webhooks automation rules send runs to, and the prompt webhooks."""
    rules, rules_complete = _read(
        lambda: client.get("/api/v1/runs/rules", org_id=org_id, tenant_id=workspace_id),
        "automation rules",
        workspace_id,
    )
    prompt_webhooks, prompt_webhooks_complete = _read(
        lambda: client.get(
            "/api/v1/prompt-webhooks", org_id=org_id, tenant_id=workspace_id
        ),
        "prompt webhooks",
        workspace_id,
    )
    webhooks = [
        {
            **_webhook_target(webhook["url"]),
            "id": f"{rule['id']}|{index}",
            "source": "run_rule",
            "rule_name": rule.get("display_name"),
            "project_name": rule.get("session_name"),
            "dataset_name": rule.get("dataset_name"),
            "enabled": rule.get("is_enabled"),
            "created_at": rule.get("created_at"),
            "workspace_id": workspace_id,
        }
        for rule in rules
        for index, webhook in enumerate(rule.get("webhooks") or [])
    ]
    webhooks.extend(
        {
            **_webhook_target(webhook["url"]),
            "id": webhook["id"],
            "source": "prompt",
            # A webhook with no triggers never fires.
            "enabled": webhook.get("triggers") != [],
            "created_at": webhook.get("created_at"),
            "workspace_id": workspace_id,
        }
        for webhook in prompt_webhooks
    )
    return webhooks, rules_complete and prompt_webhooks_complete


def _read(
    fetch: Callable[[], list[dict[str, Any]]], what: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """
    Read one of a workspace's listings on its own, so its failure keeps the others.

    A 404 means the feature is off for the workspace: an empty, complete answer.
    """
    try:
        return fetch(), True
    except LangSmithFetchError as err:
        if err.not_found:
            return [], True
        logger.warning(
            "Skipping LangSmith %s for workspace %s: %s", what, workspace_id, err
        )
        return [], False


def _webhook_target(url: str) -> dict[str, Any]:
    try:
        parts = urlsplit(url)
    except ValueError:
        # An operator's malformed URL must not fail the sync.
        return {"scheme": None, "host": None}
    return {"scheme": parts.scheme or None, "host": host_of(parts) or None}


@timeit
def get_bulk_export_destinations(
    client: LangSmithClient, org_id: str, workspace_id: str
) -> tuple[list[dict[str, Any]], bool]:
    destinations, complete = _read(
        lambda: client.get(
            "/api/v1/bulk-exports/destinations", org_id=org_id, tenant_id=workspace_id
        ),
        "bulk export destinations",
        workspace_id,
    )
    return [
        transform_bulk_export_destination(destination, workspace_id)
        for destination in destinations
    ], complete


def transform_bulk_export_destination(
    destination: dict[str, Any], workspace_id: str
) -> dict[str, Any]:
    config = destination.get("config") or {}
    endpoint_url = without_credentials(config.get("endpoint_url"))
    return {
        "id": destination["id"],
        "display_name": destination.get("display_name"),
        "destination_type": destination.get("destination_type"),
        "bucket_name": config.get("bucket_name"),
        # An S3-compatible endpoint elsewhere can reuse an Amazon bucket's name, so only a
        # destination on Amazon S3 links to the bucket of that name.
        "aws_bucket_name": (
            config.get("bucket_name")
            if not config.get("endpoint_url") or _is_amazon_endpoint(endpoint_url)
            else None
        ),
        "prefix": config.get("prefix"),
        "region": config.get("region"),
        "endpoint_url": endpoint_url,
        "aws_role_arn": config.get("aws_role_arn"),
        "gcp_workload_identity_provider": config.get("gcp_workload_identity_provider"),
        "gcp_service_account_email": config.get("gcp_service_account_email"),
        "credential_fields": sorted(destination.get("credentials_keys") or []),
        "created_at": destination.get("created_at"),
        "workspace_id": workspace_id,
    }


def _is_amazon_endpoint(endpoint_url: str | None) -> bool:
    host = urlsplit(endpoint_url or "").hostname or ""
    return bool(_AMAZON_S3_HOST.search(host))
