import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import DatadogIncompleteListError
from cartography.intel.datadog.util import get_object
from cartography.intel.datadog.util import scoped_id
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.datadog.cloud_integration import DatadogAWSIntegrationSchema
from cartography.models.datadog.cloud_integration import DatadogAzureIntegrationSchema
from cartography.models.datadog.cloud_integration import DatadogGCPIntegrationSchema
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)


def _get_accounts(
    api_session: requests.Session, base_url: str, path: str
) -> list[dict[str, Any]]:
    body = get_object(api_session, base_url, path)
    if (
        not isinstance(body, dict)
        or body.keys() != {"data"}
        or not isinstance(body["data"], list)
    ):
        raise DatadogIncompleteListError(
            f"Unexpected Datadog integration list envelope for {path}."
        )
    return body["data"]


def _string_list(value: Any) -> list[str] | None:
    return (
        sorted(set(value))
        if isinstance(value, list) and all(isinstance(item, str) for item in value)
        else None
    )


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


@timeit
def get_aws(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return _get_accounts(api_session, base_url, "/api/v2/integration/aws/accounts")


@timeit
def get_gcp(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return _get_accounts(api_session, base_url, "/api/v2/integration/gcp/accounts")


@timeit
def get_azure(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    """List Azure integrations. The v1 endpoint returns a bare JSON array."""
    body = get_object(api_session, base_url, "/api/v1/integration/azure")
    if not isinstance(body, list):
        raise DatadogIncompleteListError(
            "Datadog returned an unexpected Azure integration listing."
        )
    return body


def _validate_ids(integrations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ids = {item["id"] for item in integrations}
    if len(ids) != len(integrations) or not all(
        isinstance(item, str) and item for item in ids
    ):
        raise DatadogIncompleteListError(
            "Invalid or duplicate Datadog integration IDs."
        )
    return integrations


def transform_aws(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep account and authentication identifiers, never the role's external ID."""
    integrations = []
    for account in raw_accounts:
        attributes = account.get("attributes") or {}
        auth_config = attributes.get("auth_config") or {}
        resources = attributes.get("resources_config") or {}
        regions = attributes.get("aws_regions") or {}
        account_id = attributes.get("aws_account_id")
        partition = attributes.get("aws_partition") or "aws"
        role_name = auth_config.get("role_name")
        access_key_id = auth_config.get("access_key_id")
        if role_name:
            auth_type = "role"
        elif access_key_id:
            auth_type = "access_key"
        else:
            auth_type = None
        integrations.append(
            {
                "id": account["id"],
                "aws_account_id": account_id,
                "aws_partition": partition,
                "auth_type": auth_type,
                "role_name": role_name,
                "role_arn": (
                    f"arn:{partition}:iam::{account_id}:role/{role_name}"
                    if role_name and account_id
                    else None
                ),
                "access_key_id": access_key_id,
                "extended_resource_collection_enabled": _flag(
                    resources.get("extended_collection")
                ),
                "cspm_enabled": _flag(
                    resources.get("cloud_security_posture_management_collection")
                ),
                "regions_include_all": _flag(regions.get("include_all")),
                "regions_include_only": _string_list(regions.get("include_only")),
            },
        )
    return _validate_ids(integrations)


def transform_gcp(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    integrations = []
    for account in raw_accounts:
        attributes = account.get("attributes") or {}
        integrations.append(
            {
                "id": account["id"],
                "client_email": attributes.get("client_email"),
                "is_cspm_enabled": _flag(attributes.get("is_cspm_enabled")),
                "resource_collection_enabled": _flag(
                    attributes.get("resource_collection_enabled")
                ),
                "is_org_folder_resource_collection_enabled": _flag(
                    attributes.get("is_org_folder_resource_collection_enabled")
                ),
                "is_security_command_center_enabled": _flag(
                    attributes.get("is_security_command_center_enabled")
                ),
                "accessible_project_ids": _string_list(
                    (account.get("meta") or {}).get("accessible_projects")
                ),
            },
        )
    return _validate_ids(integrations)


def transform_azure(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the tenant and client IDs, never the client secret."""
    integrations = []
    for account in raw_accounts:
        tenant_id = account.get("tenant_name")
        client_id = account.get("client_id")
        if (
            not isinstance(tenant_id, str)
            or not tenant_id
            or not isinstance(client_id, str)
            or not client_id
        ):
            raise DatadogIncompleteListError(
                "Datadog Azure integration is missing a tenant or client ID."
            )
        integrations.append(
            {
                "id": f"{tenant_id}/{client_id}",
                "tenant_id": tenant_id,
                "client_id": client_id,
                "secretless_auth_enabled": _flag(
                    account.get("secretless_auth_enabled")
                ),
                "cspm_enabled": _flag(account.get("cspm_enabled")),
                "resource_collection_enabled": _flag(
                    account.get("resource_collection_enabled")
                ),
            },
        )
    return _validate_ids(integrations)


def _load(
    neo4j_session: neo4j.Session,
    schema: CartographyNodeSchema,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d %s nodes for Datadog organization %s",
        len(data),
        schema.label,
        org_id,
    )
    load(
        neo4j_session,
        schema,
        (
            dict(item, id=scoped_id(org_id, item["id"]), provider_id=item["id"])
            for item in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def load_aws(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    _load(neo4j_session, DatadogAWSIntegrationSchema(), data, org_id, update_tag)


@timeit
def load_gcp(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    _load(neo4j_session, DatadogGCPIntegrationSchema(), data, org_id, update_tag)


@timeit
def load_azure(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    principals = neo4j_session.run(
        """
        UNWIND $accounts AS account
        MATCH (:AzureTenant {id: account.tenant_id})-[:RESOURCE]->(principal:EntraServicePrincipal {app_id: account.client_id})
        WITH account.id AS id, collect(DISTINCT principal.id) AS matches
        WHERE size(matches) = 1
        RETURN id, matches[0] AS principal_id
        """,
        accounts=[
            {key: item[key] for key in ("id", "tenant_id", "client_id")}
            for item in data
        ],
    )
    principal_ids = {record["id"]: record["principal_id"] for record in principals}
    _load(
        neo4j_session,
        DatadogAzureIntegrationSchema(),
        [dict(item, principal_id=principal_ids.get(item["id"])) for item in data],
        org_id,
        update_tag,
    )
    run_analysis_job(
        "datadog_azure_authentication_edge_migration.json",
        neo4j_session,
        {"ORG_ID": org_id},
    )


@timeit
def cleanup_aws(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        DatadogAWSIntegrationSchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def cleanup_gcp(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        DatadogGCPIntegrationSchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def cleanup_azure(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        DatadogAzureIntegrationSchema(),
        common_job_parameters,
    ).run(neo4j_session)
