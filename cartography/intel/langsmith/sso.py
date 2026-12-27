import logging
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.intel.langsmith.util import cleanup_if_complete
from cartography.intel.langsmith.util import LangSmithClient
from cartography.intel.langsmith.util import LangSmithFetchError
from cartography.intel.langsmith.util import org_scoped_id
from cartography.models.langsmith.accesspolicy import LangSmithAccessPolicySchema
from cartography.models.langsmith.dataplane import LangSmithDataPlaneSchema
from cartography.models.langsmith.ssoprovider import LangSmithSSOProviderSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: LangSmithClient,
    org_id: str,
    common_job_parameters: dict[str, Any],
) -> None:
    raw_providers, providers_complete = get_sso_settings(client, org_id)
    raw_policies, policies_complete = get_access_policies(client, org_id)
    data_planes, data_planes_complete = get_data_planes(client, org_id)
    load_sso(
        neo4j_session,
        transform_providers(raw_providers, org_id),
        transform_policies(raw_policies, org_id),
        data_planes,
        org_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup_if_complete(
        neo4j_session,
        LangSmithSSOProviderSchema(),
        providers_complete,
        common_job_parameters,
    )
    cleanup_if_complete(
        neo4j_session,
        LangSmithAccessPolicySchema(),
        policies_complete,
        common_job_parameters,
    )
    cleanup_if_complete(
        neo4j_session,
        LangSmithDataPlaneSchema(),
        data_planes_complete,
        common_job_parameters,
    )


def _get_optional(
    client: LangSmithClient,
    org_id: str,
    path: str,
    params: dict[str, Any] | None = None,
) -> tuple[Any, bool]:
    """
    Fetch an organization-level listing that a credential or plan may not expose.

    A 404 means the route is not served for this organization (no SSO configured, no
    hybrid data plane, or a plan without access policies), which is a complete empty
    answer. A 401/403 means the listing exists but is hidden, so it is reported incomplete.
    """
    try:
        return client.get(path, params=params, org_id=org_id), True
    except LangSmithFetchError as err:
        logger.warning("Skipping LangSmith %s: %s", path, err)
        return None, err.not_found


@timeit
def get_sso_settings(
    client: LangSmithClient, org_id: str
) -> tuple[list[dict[str, Any]], bool]:
    payload, complete = _get_optional(
        client, org_id, "/api/v1/orgs/current/sso-settings"
    )
    return payload or [], complete


@timeit
def get_access_policies(
    client: LangSmithClient, org_id: str
) -> tuple[list[dict[str, Any]], bool]:
    payload, complete = _get_optional(
        client, org_id, "/api/v1/platform/orgs/current/access-policies"
    )
    return (payload or {}).get("access_policies") or [], complete


@timeit
def get_data_planes(
    client: LangSmithClient, org_id: str
) -> tuple[list[dict[str, Any]], bool]:
    """
    Fetch the organization's registered data planes.

    Data planes only exist for hybrid and self-hosted deployments, and the route is not
    served for organizations without one.

    The full view needs organization:infrastructure:read, which only Organization Admin
    and Operator hold. When it is denied, the summary view is requested instead: it
    needs only organization:read and still carries id, name and status, but not
    created_at.
    """
    path = "/orgs/current/data-planes"
    try:
        payload = client.get(path, org_id=org_id)
    except LangSmithFetchError as err:
        if err.not_found or err.status_code not in (401, 403):
            logger.warning("Skipping LangSmith %s: %s", path, err)
            return [], err.not_found
        logger.warning(
            "LangSmith %s full view was denied (%s); using the summary view, which "
            "omits created_at.",
            path,
            err,
        )
        payload, complete = _get_optional(
            client, org_id, path, params={"view": "SUMMARY"}
        )
        if not complete:
            return [], False
    if isinstance(payload, dict):
        return payload.get("data_planes") or [], True
    return payload or [], True


def transform_providers(
    providers: list[dict[str, Any]], org_id: str
) -> list[dict[str, Any]]:
    """
    Shape SSO providers for ingest.

    The provider's SAML metadata XML is reduced to a boolean: it is configuration detail that
    would bloat the graph, and its presence is the only part worth querying.
    """
    transformed = []
    for provider in providers:
        transformed.append(
            {
                "id": provider["id"],
                "provider_id": provider["provider_id"],
                "metadata_url": provider.get("metadata_url"),
                "has_metadata_xml": bool(provider.get("metadata_xml")),
                "attribute_mapping_load_error": provider.get(
                    "attribute_mapping_load_error"
                ),
                "sso_groups_enabled": provider.get("sso_groups_enabled"),
                "sso_groups_claim_field": provider.get("sso_groups_claim_field"),
                "sso_groups_required": provider.get("sso_groups_required"),
                "sso_groups_role_sync_enabled": provider.get(
                    "sso_groups_role_sync_enabled"
                ),
                "default_workspace_role_id": org_scoped_id(
                    org_id, provider.get("default_workspace_role_id")
                ),
                "default_workspace_ids": provider.get("default_workspace_ids") or [],
            }
        )
    return transformed


def _summarize_conditions(condition_groups: list[dict[str, Any]] | None) -> str | None:
    """
    Render a policy's condition groups as one readable line.

    Groups are ORed and the conditions within a group are ANDed, so the summary reads, for
    example, ``(runs:read on project: resource_tag_key:env equals prod) OR (...)``. The raw
    structure is nested JSON, which Neo4j cannot store as a property.
    """
    groups: list[str] = []
    for group in condition_groups or []:
        conditions = " AND ".join(
            f"{condition.get('attribute_name')}:{condition.get('attribute_key')} "
            f"{condition.get('operator')} {condition.get('attribute_value')}"
            for condition in group.get("conditions") or []
        )
        groups.append(
            f"({group.get('permission')} on {group.get('resource_type')}: {conditions})"
        )
    return " OR ".join(groups) or None


def _condition_tag_keys(condition_groups: list[dict[str, Any]] | None) -> list[str]:
    """List the resource tag keys a policy's conditions match on."""
    return sorted(
        {
            condition["attribute_key"]
            for group in condition_groups or []
            for condition in group.get("conditions") or []
            if condition.get("attribute_name") == "resource_tag_key"
            and condition.get("attribute_key")
        }
    )


def _group_values(policy: dict[str, Any], field: str) -> list[str]:
    """List the distinct values a policy's condition groups hold for one field."""
    return sorted(
        {
            group[field]
            for group in policy.get("condition_groups") or []
            if group.get(field)
        }
    )


def transform_policies(
    policies: list[dict[str, Any]], org_id: str
) -> list[dict[str, Any]]:
    transformed = []
    for policy in policies:
        transformed.append(
            {
                "id": policy["id"],
                "name": policy.get("name"),
                "description": policy.get("description"),
                "effect": policy.get("effect"),
                "condition_summary": _summarize_conditions(
                    policy.get("condition_groups")
                ),
                "condition_tag_keys": _condition_tag_keys(
                    policy.get("condition_groups")
                ),
                "permissions": _group_values(policy, "permission"),
                "resource_types": _group_values(policy, "resource_type"),
                "expires_at": policy.get("expires_at"),
                "role_ids": [
                    org_scoped_id(org_id, role_id)
                    for role_id in policy.get("role_ids") or []
                ],
            }
        )
    return transformed


@timeit
def load_sso(
    neo4j_session: neo4j.Session,
    providers: list[dict[str, Any]],
    policies: list[dict[str, Any]],
    data_planes: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        LangSmithSSOProviderSchema(),
        providers,
        lastupdated=update_tag,
        ORG_ID=org_id,
    )
    load(
        neo4j_session,
        LangSmithAccessPolicySchema(),
        policies,
        lastupdated=update_tag,
        ORG_ID=org_id,
    )
    load(
        neo4j_session,
        LangSmithDataPlaneSchema(),
        data_planes,
        lastupdated=update_tag,
        ORG_ID=org_id,
    )
