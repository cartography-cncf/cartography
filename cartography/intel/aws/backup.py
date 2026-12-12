import logging
from typing import Any

import boto3
import botocore.exceptions
import neo4j
from botocore.parsers import ResponseParserError

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.aws.util.botocore_config import get_botocore_config
from cartography.models.aws.backup.plan import AWSBackupPlanSchema
from cartography.models.aws.backup.protected_resource import (
    AWSBackupProtectedResourceSchema,
)
from cartography.models.aws.backup.selection import AWSBackupSelectionSchema
from cartography.models.aws.backup.vault import AWSBackupVaultSchema
from cartography.stats import get_stats_client
from cartography.util import aws_handle_regions
from cartography.util import is_aws_region_skippable_client_error
from cartography.util import merge_module_sync_metadata
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)


_RETRYABLE_HTTP_STATUS_CODES = {429, 500, 502, 503, 504}

# Failures that mean the regional endpoint couldn't answer. Like a throttling or
# server error that outlasts botocore's retries, they say nothing about whether a
# resource exists.
_TRANSIENT_ENDPOINT_ERRORS = (
    botocore.exceptions.ConnectionClosedError,
    botocore.exceptions.ConnectTimeoutError,
    botocore.exceptions.EndpointConnectionError,
    botocore.exceptions.ReadTimeoutError,
    botocore.exceptions.SSLError,
    ResponseParserError,
)


def _backup_client(boto3_session: boto3.session.Session, region: str) -> Any:
    return create_boto3_client(
        boto3_session,
        "backup",
        region_name=region,
        config=get_botocore_config(),
    )


def _is_retryable_backup_error(error: botocore.exceptions.ClientError) -> bool:
    error_code = error.response.get("Error", {}).get("Code", "")
    status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return (
        error_code
        in {
            "InternalFailure",
            "InternalServerException",
            "RequestLimitExceeded",
            "RequestThrottled",
            "RequestTimeout",
            "RequestTimeoutException",
            "ServiceUnavailable",
            "ServiceUnavailableException",
            "Throttling",
            "ThrottlingException",
            "TooManyRequestsException",
        }
        or status_code in _RETRYABLE_HTTP_STATUS_CODES
    )


def _is_transient_failure(error: Exception) -> bool:
    if isinstance(error, botocore.exceptions.ClientError):
        return _is_retryable_backup_error(error)
    return isinstance(error, _TRANSIENT_ENDPOINT_ERRORS)


def _is_skippable_failure(error: Exception) -> bool:
    return isinstance(
        error,
        botocore.exceptions.ClientError,
    ) and is_aws_region_skippable_client_error(error)


@aws_handle_regions
def _list_backup_resources(
    boto3_session: boto3.session.Session,
    region: str,
    operation: str,
    result_key: str,
) -> list[list[dict[str, Any]]]:
    """
    Page through a regional Backup listing.

    `aws_handle_regions` reports a skipped region as an empty list, which an empty
    listing would also return, so the items are wrapped to keep the two apart.
    A transient failure also skips the region, so that it isn't read as empty.
    """
    client = _backup_client(boto3_session, region)
    items: list[dict[str, Any]] = []
    try:
        for page in client.get_paginator(operation).paginate():
            items.extend(page.get(result_key, []))
    except (botocore.exceptions.ClientError, *_TRANSIENT_ENDPOINT_ERRORS) as e:
        if not _is_transient_failure(e):
            raise
        logger.warning(
            "Transient failure calling %s in region %s (%s); skipping the region.",
            operation,
            region,
            e,
        )
        return []
    return [items]


def _unwrap_listing(
    pages: list[list[dict[str, Any]]],
) -> list[dict[str, Any]] | None:
    return pages[0] if pages else None


@timeit
def get_backup_vaults(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]] | None:
    """
    Return the region's backup vaults, or `None` when the region couldn't be read.
    """
    return _unwrap_listing(
        _list_backup_resources(
            boto3_session,
            region,
            "list_backup_vaults",
            "BackupVaultList",
        ),
    )


@timeit
def get_backup_plans(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]] | None:
    """
    Return the region's backup plans, or `None` when the region couldn't be read.
    """
    return _unwrap_listing(
        _list_backup_resources(
            boto3_session,
            region,
            "list_backup_plans",
            "BackupPlansList",
        ),
    )


@timeit
def get_backup_plan_details(
    boto3_session: boto3.session.Session,
    region: str,
    plan_ids: list[str],
) -> tuple[dict[str, dict[str, Any]], bool]:
    """
    Return `GetBackupPlan` output, keyed by plan ID, for the plans listed in the region.

    The second value is `False` when Cartography couldn't read one or more plans,
    for example because access was denied, the endpoint timed out, or AWS kept
    throttling or failing after botocore's retries. A transient failure stops the
    region's remaining reads, because they would hit the same endpoint. A plan
    that AWS reports as not found counts as read, because it no longer exists.
    """
    client = _backup_client(boto3_session, region)
    details: dict[str, dict[str, Any]] = {}
    complete = True
    for plan_id in plan_ids:
        try:
            details[plan_id] = client.get_backup_plan(BackupPlanId=plan_id)
        except client.exceptions.ResourceNotFoundException:
            logger.info(
                "Backup plan %s in region %s was deleted during sync; skipping it.",
                plan_id,
                region,
            )
        except (botocore.exceptions.ClientError, *_TRANSIENT_ENDPOINT_ERRORS) as e:
            if _is_transient_failure(e):
                logger.warning(
                    "Transient failure getting backup plan %s in region %s (%s); "
                    "skipping the region's remaining plans.",
                    plan_id,
                    region,
                    e,
                )
                return details, False
            if not _is_skippable_failure(e):
                raise
            complete = False
            logger.warning(
                "Could not get backup plan %s in region %s (%s); skipping it.",
                plan_id,
                region,
                e,
            )
    return details, complete


@timeit
def get_backup_selections(
    boto3_session: boto3.session.Session,
    region: str,
    plan_ids: list[str],
) -> tuple[dict[str, list[dict[str, Any]]], bool]:
    """
    Return `ListBackupSelections` output, keyed by plan ID.

    The second value is `False` when Cartography couldn't list the selections of
    one or more plans, for example because access was denied, the endpoint timed
    out, or AWS kept throttling or failing after botocore's retries. A transient
    failure stops the region's remaining reads. An empty list for a plan is a
    successful read.
    """
    client = _backup_client(boto3_session, region)
    paginator = client.get_paginator("list_backup_selections")
    selections: dict[str, list[dict[str, Any]]] = {}
    complete = True
    for plan_id in plan_ids:
        plan_selections: list[dict[str, Any]] = []
        try:
            for page in paginator.paginate(BackupPlanId=plan_id):
                plan_selections.extend(page.get("BackupSelectionsList", []))
        except client.exceptions.ResourceNotFoundException:
            logger.info(
                "Backup plan %s in region %s was deleted during sync; skipping its selections.",
                plan_id,
                region,
            )
            continue
        except (botocore.exceptions.ClientError, *_TRANSIENT_ENDPOINT_ERRORS) as e:
            if _is_transient_failure(e):
                logger.warning(
                    "Transient failure listing selections of backup plan %s in "
                    "region %s (%s); skipping the region's remaining plans.",
                    plan_id,
                    region,
                    e,
                )
                return selections, False
            if not _is_skippable_failure(e):
                raise
            complete = False
            logger.warning(
                "Could not list selections of backup plan %s in region %s (%s); skipping them.",
                plan_id,
                region,
                e,
            )
            continue
        selections[plan_id] = plan_selections
    return selections, complete


@timeit
def get_protected_resources(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]] | None:
    """
    Return the region's protected resources, or `None` when the region couldn't be read.
    """
    return _unwrap_listing(
        _list_backup_resources(
            boto3_session,
            region,
            "list_protected_resources",
            "Results",
        ),
    )


def transform_backup_vaults(vaults: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "BackupVaultArn": vault["BackupVaultArn"],
            "BackupVaultName": vault["BackupVaultName"],
            "VaultType": vault.get("VaultType"),
            "VaultState": vault.get("VaultState"),
            "CreationDate": vault.get("CreationDate"),
            "EncryptionKeyArn": vault.get("EncryptionKeyArn"),
            "NumberOfRecoveryPoints": vault.get("NumberOfRecoveryPoints"),
            "Locked": vault.get("Locked"),
            "MinRetentionDays": vault.get("MinRetentionDays"),
            "MaxRetentionDays": vault.get("MaxRetentionDays"),
            "LockDate": vault.get("LockDate"),
        }
        for vault in vaults
    ]


def transform_backup_plans(
    plans: list[dict[str, Any]],
    plan_details: dict[str, dict[str, Any]],
    vault_arns_by_name: dict[str, str],
) -> list[dict[str, Any]]:
    """
    Shape plans for ingestion and resolve each rule's target vault name to a vault ARN.

    A rule names its vault, not its ARN. Vault names are unique per account and
    region, so the names resolve against the vaults listed in the same region.
    A plan with no `GetBackupPlan` output (deleted during the sync, or skipped) is
    dropped, and so is a plan that `GetBackupPlan` returns with a `DeletionDate`.
    """
    transformed: list[dict[str, Any]] = []
    for plan in plans:
        plan_id = plan["BackupPlanId"]
        detail = plan_details.get(plan_id)
        if detail is None or detail.get("DeletionDate"):
            continue
        rules = (detail.get("BackupPlan") or {}).get("Rules") or []
        target_vault_names = sorted(
            {
                rule["TargetBackupVaultName"]
                for rule in rules
                if rule.get("TargetBackupVaultName")
            }
        )
        transformed.append(
            {
                "BackupPlanArn": plan["BackupPlanArn"],
                "BackupPlanId": plan_id,
                "BackupPlanName": plan.get("BackupPlanName"),
                "VersionId": plan.get("VersionId"),
                "CreationDate": plan.get("CreationDate"),
                "LastExecutionDate": plan.get("LastExecutionDate"),
                "rule_count": len(rules),
                "target_vault_names": target_vault_names,
                "target_vault_arns": [
                    vault_arns_by_name[name]
                    for name in target_vault_names
                    if name in vault_arns_by_name
                ],
            }
        )
    return transformed


def transform_backup_selections(
    plans: list[dict[str, Any]],
    selections_by_plan: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    transformed: list[dict[str, Any]] = []
    for plan in plans:
        plan_arn = plan["BackupPlanArn"]
        for selection in selections_by_plan.get(plan["BackupPlanId"], []):
            transformed.append(
                {
                    "id": f"{plan_arn}/selection/{selection['SelectionId']}",
                    "SelectionId": selection["SelectionId"],
                    "SelectionName": selection.get("SelectionName"),
                    "BackupPlanId": plan["BackupPlanId"],
                    "BackupPlanArn": plan_arn,
                    "CreationDate": selection.get("CreationDate"),
                    "IamRoleArn": selection.get("IamRoleArn"),
                }
            )
    return transformed


def transform_protected_resources(
    resources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "ResourceArn": resource["ResourceArn"],
            "ResourceType": resource.get("ResourceType"),
            "ResourceName": resource.get("ResourceName"),
            "LastBackupTime": resource.get("LastBackupTime"),
            "LastBackupVaultArn": resource.get("LastBackupVaultArn"),
            "LastRecoveryPointArn": resource.get("LastRecoveryPointArn"),
        }
        for resource in resources
    ]


@timeit
def load_backup_data(
    neo4j_session: neo4j.Session,
    vaults: list[dict[str, Any]],
    plans: list[dict[str, Any]],
    selections: list[dict[str, Any]],
    protected_resources: list[dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d backup vaults, %d backup plans, %d backup selections and "
        "%d protected resources for region '%s' into graph.",
        len(vaults),
        len(plans),
        len(selections),
        len(protected_resources),
        region,
    )
    # Vaults load first so plans and protected resources can match them.
    for schema, data in (
        (AWSBackupVaultSchema(), vaults),
        (AWSBackupPlanSchema(), plans),
        (AWSBackupSelectionSchema(), selections),
        (AWSBackupProtectedResourceSchema(), protected_resources),
    ):
        load(
            neo4j_session,
            schema,
            data,
            lastupdated=update_tag,
            Region=region,
            AWS_ID=current_aws_account_id,
        )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
    *,
    vaults_cleanup_safe: bool = True,
    plans_cleanup_safe: bool = True,
    selections_cleanup_safe: bool = True,
    protected_resources_cleanup_safe: bool = True,
) -> None:
    """
    Delete AWS Backup nodes and relationships that the current sync didn't touch.

    When a region's listing, a plan, or a plan's selections couldn't be read, the
    matching cleanup is skipped so that the last-known-good state of those nodes
    stays in the graph.
    """
    logger.debug("Running AWS Backup cleanup job.")
    for safe, schema in (
        (protected_resources_cleanup_safe, AWSBackupProtectedResourceSchema()),
        (selections_cleanup_safe, AWSBackupSelectionSchema()),
        (plans_cleanup_safe, AWSBackupPlanSchema()),
        (vaults_cleanup_safe, AWSBackupVaultSchema()),
    ):
        if safe:
            GraphJob.from_node_schema(schema, common_job_parameters).run(
                neo4j_session,
            )
        else:
            logger.warning(
                "Skipping %s cleanup because some AWS Backup data could not be "
                "read. Preserving last-known-good state.",
                schema.label,
            )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    vaults_cleanup_safe = True
    plans_cleanup_safe = True
    selections_cleanup_safe = True
    protected_resources_cleanup_safe = True
    for region in regions:
        logger.info(
            "Syncing AWS Backup for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        vaults = get_backup_vaults(boto3_session, region)
        if vaults is None:
            # Plans resolve their target vaults against this listing, so their
            # BACKS_UP_TO edges can't be refreshed either.
            vaults_cleanup_safe = False
            plans_cleanup_safe = False
            vaults = []
        plans = get_backup_plans(boto3_session, region)
        if plans is None:
            plans_cleanup_safe = False
            selections_cleanup_safe = False
            plans = []
        plan_ids = [plan["BackupPlanId"] for plan in plans]
        plan_details, plans_complete = get_backup_plan_details(
            boto3_session,
            region,
            plan_ids,
        )
        selections_by_plan, selections_complete = get_backup_selections(
            boto3_session,
            region,
            plan_ids,
        )
        # An unreadable plan isn't loaded, so its selections aren't loaded either.
        # Skip both cleanups to keep the nodes from the last successful read.
        if not plans_complete:
            plans_cleanup_safe = False
            selections_cleanup_safe = False
        if not selections_complete:
            selections_cleanup_safe = False
        protected_resources = get_protected_resources(boto3_session, region)
        if protected_resources is None:
            protected_resources_cleanup_safe = False
            protected_resources = []

        transformed_plans = transform_backup_plans(
            plans,
            plan_details,
            {vault["BackupVaultName"]: vault["BackupVaultArn"] for vault in vaults},
        )
        load_backup_data(
            neo4j_session,
            transform_backup_vaults(vaults),
            transformed_plans,
            transform_backup_selections(transformed_plans, selections_by_plan),
            transform_protected_resources(protected_resources),
            region,
            current_aws_account_id,
            update_tag,
        )

    cleanup(
        neo4j_session,
        common_job_parameters,
        vaults_cleanup_safe=vaults_cleanup_safe,
        plans_cleanup_safe=plans_cleanup_safe,
        selections_cleanup_safe=selections_cleanup_safe,
        protected_resources_cleanup_safe=protected_resources_cleanup_safe,
    )

    for synced_type in (
        "AWSBackupVault",
        "AWSBackupPlan",
        "AWSBackupSelection",
        "AWSBackupProtectedResource",
    ):
        merge_module_sync_metadata(
            neo4j_session,
            group_type="AWSAccount",
            group_id=current_aws_account_id,
            synced_type=synced_type,
            update_tag=update_tag,
            stat_handler=stat_handler,
        )
