import logging
from typing import Any

import boto3
import botocore.exceptions
import neo4j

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


def _backup_client(boto3_session: boto3.session.Session, region: str) -> Any:
    return create_boto3_client(
        boto3_session,
        "backup",
        region_name=region,
        config=get_botocore_config(),
    )


@timeit
@aws_handle_regions
def get_backup_vaults(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]]:
    client = _backup_client(boto3_session, region)
    vaults: list[dict[str, Any]] = []
    for page in client.get_paginator("list_backup_vaults").paginate():
        vaults.extend(page.get("BackupVaultList", []))
    return vaults


@timeit
@aws_handle_regions
def get_backup_plans(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]]:
    client = _backup_client(boto3_session, region)
    plans: list[dict[str, Any]] = []
    for page in client.get_paginator("list_backup_plans").paginate():
        plans.extend(page.get("BackupPlansList", []))
    return plans


@timeit
def get_backup_plan_details(
    boto3_session: boto3.session.Session,
    region: str,
    plan_ids: list[str],
) -> dict[str, dict[str, Any]]:
    """Return `GetBackupPlan` output, keyed by plan ID, for the plans listed in the region."""
    client = _backup_client(boto3_session, region)
    details: dict[str, dict[str, Any]] = {}
    for plan_id in plan_ids:
        try:
            details[plan_id] = client.get_backup_plan(BackupPlanId=plan_id)
        except client.exceptions.ResourceNotFoundException:
            logger.info(
                "Backup plan %s in region %s was deleted during sync; skipping it.",
                plan_id,
                region,
            )
        except botocore.exceptions.ClientError as e:
            if not is_aws_region_skippable_client_error(e):
                raise
            logger.warning(
                "Could not get backup plan %s in region %s (%s); skipping it.",
                plan_id,
                region,
                e.response.get("Error", {}).get("Code"),
            )
    return details


@timeit
def get_backup_selections(
    boto3_session: boto3.session.Session,
    region: str,
    plan_ids: list[str],
) -> dict[str, list[dict[str, Any]]]:
    """Return `ListBackupSelections` output, keyed by plan ID."""
    client = _backup_client(boto3_session, region)
    paginator = client.get_paginator("list_backup_selections")
    selections: dict[str, list[dict[str, Any]]] = {}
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
        except botocore.exceptions.ClientError as e:
            if not is_aws_region_skippable_client_error(e):
                raise
            logger.warning(
                "Could not list selections of backup plan %s in region %s (%s); skipping them.",
                plan_id,
                region,
                e.response.get("Error", {}).get("Code"),
            )
            continue
        selections[plan_id] = plan_selections
    return selections


@timeit
@aws_handle_regions
def get_protected_resources(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[dict[str, Any]]:
    client = _backup_client(boto3_session, region)
    resources: list[dict[str, Any]] = []
    for page in client.get_paginator("list_protected_resources").paginate():
        resources.extend(page.get("Results", []))
    return resources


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
) -> None:
    logger.debug("Running AWS Backup cleanup job.")
    for schema in (
        AWSBackupProtectedResourceSchema(),
        AWSBackupSelectionSchema(),
        AWSBackupPlanSchema(),
        AWSBackupVaultSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    for region in regions:
        logger.info(
            "Syncing AWS Backup for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        vaults = get_backup_vaults(boto3_session, region)
        plans = get_backup_plans(boto3_session, region)
        plan_ids = [plan["BackupPlanId"] for plan in plans]
        plan_details = get_backup_plan_details(boto3_session, region, plan_ids)
        selections_by_plan = get_backup_selections(boto3_session, region, plan_ids)
        protected_resources = get_protected_resources(boto3_session, region)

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

    cleanup(neo4j_session, common_job_parameters)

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
