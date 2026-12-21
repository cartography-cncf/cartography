import logging
from typing import Any
from urllib.parse import urlparse

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.anthropic.util import is_continuation_page
from cartography.intel.anthropic.util import is_unavailable_to_organization
from cartography.intel.anthropic.util import org_scoped_user_id
from cartography.intel.anthropic.util import paginated_get
from cartography.intel.anthropic.util import TIMEOUT
from cartography.models.anthropic.workspace import AnthropicWorkspaceBaseProperties
from cartography.models.anthropic.workspace import AnthropicWorkspaceSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Workspaces return inference_data_privacy only when this beta is requested.
EFS_BETA = "efs-2026-10-01"


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: dict[str, Any],
) -> list[dict]:
    try:
        org_id, workspaces, beta_accepted = get(
            api_session,
            common_job_parameters["BASE_URL"],
        )
    except requests.HTTPError as e:
        if not is_unavailable_to_organization(e):
            raise
        logger.info(
            "Anthropic workspaces are not available to this organization; skipping.",
        )
        return []
    common_job_parameters["ORG_ID"] = org_id
    workspaces = transform(workspaces)
    for workspace in workspaces:
        workspace["users"] = []
        workspace["admins"] = []
        for user in get_workspace_users(
            api_session,
            common_job_parameters["BASE_URL"],
            workspace["id"],
        ):
            user_id = org_scoped_user_id(org_id, user["user_id"])
            workspace["users"].append(user_id)
            if user["workspace_role"] == "workspace_admin":
                workspace["admins"].append(user_id)
    load_workspaces(
        neo4j_session,
        workspaces,
        org_id,
        common_job_parameters["UPDATE_TAG"],
        beta_accepted=beta_accepted,
    )
    cleanup(neo4j_session, common_job_parameters)
    return workspaces


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> tuple[str, list[dict[str, Any]], bool]:
    url = f"{base_url}/organizations/workspaces"
    try:
        org_id, workspaces = paginated_get(
            api_session,
            url,
            timeout=TIMEOUT,
            headers={"anthropic-beta": EFS_BETA},
        )
        return org_id, workspaces, True
    except requests.HTTPError as e:
        if not _is_efs_beta_rejection(e.response, url):
            raise
        logger.info(
            "Anthropic rejected workspace beta %s; retrying without the beta header.",
            EFS_BETA,
        )
        org_id, workspaces = paginated_get(api_session, url, timeout=TIMEOUT)
        return org_id, workspaces, False


def _is_efs_beta_rejection(response: requests.Response | None, url: str) -> bool:
    if (
        response is None
        or response.status_code not in (400, 403)
        or urlparse(response.url).path != urlparse(url).path
        or is_continuation_page(response.url)
    ):
        return False
    try:
        payload = response.json()
    except requests.exceptions.JSONDecodeError:
        return False
    if not isinstance(payload, dict) or payload.get("type") != "error":
        return False
    error = payload.get("error")
    if not isinstance(error, dict) or error.get("type") not in (
        "invalid_request_error",
        "permission_error",
    ):
        return False
    message = error.get("message")
    if not isinstance(message, str):
        return False
    # Match on what the request sent rather than on the API's wording, which can
    # change without notice.
    message = message.lower()
    return "anthropic-beta" in message or EFS_BETA in message


def transform(workspaces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for workspace in workspaces:
        residency = workspace.get("data_residency") or {}
        allowed_geos = residency.get("allowed_inference_geos")
        privacy = workspace.get("inference_data_privacy") or {}
        safeguards = privacy.get("safeguards_storage") or {}
        transcripts = privacy.get("transcripts_storage") or {}
        result.append(
            {
                **workspace,
                "workspace_geo": residency.get("workspace_geo"),
                "default_inference_geo": residency.get("default_inference_geo"),
                "allowed_inference_geos": (
                    [allowed_geos] if isinstance(allowed_geos, str) else allowed_geos
                ),
                "external_key_id": workspace.get("external_key_id"),
                "user_profile_id": workspace.get("user_profile_id"),
                "human_review": (privacy.get("human_review") or {}).get("type"),
                "safeguards_storage": safeguards.get("type"),
                "safeguards_external_storage_id": safeguards.get("external_storage_id"),
                "transcripts_storage": transcripts.get("type"),
                "transcripts_external_storage_id": transcripts.get(
                    "external_storage_id"
                ),
            }
        )
    return result


@timeit
def get_workspace_users(
    api_session: requests.Session,
    base_url: str,
    workspace_id: str,
) -> list[dict[str, Any]]:
    _, result = paginated_get(
        api_session,
        f"{base_url}/organizations/workspaces/{workspace_id}/members",
        timeout=TIMEOUT,
    )
    return result


@timeit
def load_workspaces(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    ORG_ID: str,
    update_tag: int,
    *,
    beta_accepted: bool = True,
) -> None:
    schema = (
        AnthropicWorkspaceSchema()
        if beta_accepted
        else AnthropicWorkspaceSchema(properties=AnthropicWorkspaceBaseProperties())
    )
    load(
        neo4j_session,
        schema,
        data,
        lastupdated=update_tag,
        ORG_ID=ORG_ID,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(AnthropicWorkspaceSchema(), common_job_parameters).run(
        neo4j_session
    )
