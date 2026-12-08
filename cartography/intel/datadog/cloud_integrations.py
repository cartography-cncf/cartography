import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import get_object
from cartography.intel.datadog.util import scoped_id
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.datadog.cloud_integration import DatadogAWSIntegrationSchema
from cartography.models.datadog.cloud_integration import DatadogAzureIntegrationSchema
from cartography.models.datadog.cloud_integration import DatadogGCPIntegrationSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get_aws(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_object(api_session, base_url, "/api/v2/integration/aws/accounts")["data"]


@timeit
def get_gcp(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_object(api_session, base_url, "/api/v2/integration/gcp/accounts")["data"]


@timeit
def get_azure(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    """List Azure integrations. The v1 endpoint returns a bare JSON array."""
    body = get_object(api_session, base_url, "/api/v1/integration/azure")
    if not isinstance(body, list):
        raise ValueError("Datadog returned an unexpected Azure integration listing.")
    return body


def transform_aws(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep account and authentication identifiers, never the role's external ID."""
    integrations = []
    for account in raw_accounts:
        attributes = account.get("attributes") or {}
        auth_config = attributes.get("auth_config") or {}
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
            },
        )
    return integrations


def transform_gcp(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    integrations = []
    for account in raw_accounts:
        attributes = account.get("attributes") or {}
        integrations.append(
            {
                "id": account["id"],
                "client_email": attributes.get("client_email"),
                "is_cspm_enabled": attributes.get("is_cspm_enabled"),
            },
        )
    return integrations


def transform_azure(raw_accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the tenant and client IDs, never the client secret."""
    integrations = []
    for account in raw_accounts:
        tenant_id = account.get("tenant_name")
        client_id = account.get("client_id")
        integrations.append(
            {
                "id": f"{tenant_id}/{client_id}",
                "tenant_id": tenant_id,
                "client_id": client_id,
                "secretless_auth_enabled": account.get("secretless_auth_enabled"),
                "cspm_enabled": account.get("cspm_enabled"),
            },
        )
    return integrations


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
    _load(neo4j_session, DatadogAzureIntegrationSchema(), data, org_id, update_tag)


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
