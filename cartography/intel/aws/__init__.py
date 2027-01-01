import datetime
import logging
import os
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any
from typing import Dict
from typing import Iterable
from typing import List
from typing import Mapping

import boto3
import botocore.exceptions
import neo4j
from aiobotocore.session import AioSession

from cartography.analysis.aws.analysis import AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP
from cartography.analysis.aws.analysis import AWS_EC2_ASSET_EXPOSURE_INSTANCE
from cartography.analysis.aws.analysis import AWS_EC2_ASSET_EXPOSURE_JOBS
from cartography.analysis.aws.analysis import AWS_EC2_IAM_INSTANCE_PROFILE
from cartography.analysis.aws.analysis import AWS_EC2_KEYPAIR_ANALYSIS_JOBS
from cartography.analysis.aws.analysis import AWS_ECS_ASSET_EXPOSURE
from cartography.analysis.aws.analysis import AWS_ECS_NO_MODELED_INTERNET_PATH
from cartography.analysis.aws.analysis import AWS_EKS_ASSET_EXPOSURE
from cartography.analysis.aws.analysis import AWS_FOREIGN_ACCOUNTS
from cartography.analysis.aws.analysis import AWS_IAM_PRINCIPAL_PRIVILEGES
from cartography.analysis.aws.analysis import AWS_LAMBDA_ECR
from cartography.analysis.aws.analysis import AWS_LB_CONTAINER_EXPOSURE
from cartography.analysis.aws.analysis import AWS_LB_NACL_DIRECT
from cartography.analysis.aws.analysis import AWS_UNMODELED_INTERNET_PATHS
from cartography.config import Config
from cartography.intel.aws.label_migrations import migrate_legacy_aws_labels
from cartography.intel.aws.util.arns import get_account_partition
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.aws.util.common import parse_and_validate_aws_account_ids
from cartography.intel.aws.util.common import parse_and_validate_aws_regions
from cartography.intel.aws.util.common import parse_and_validate_aws_requested_syncs
from cartography.stats import get_stats_client
from cartography.util import merge_module_sync_metadata
from cartography.util import run_analysis_and_ensure_deps
from cartography.util import run_cleanup_job
from cartography.util import run_typed_analysis_and_ensure_deps
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

from . import ec2
from . import organizations
from . import resourcegroupstaggingapi
from . import ssm as ssm_intel
from .resources import AIOBOTOCORE_RESOURCE_FUNCTIONS
from .resources import RESOURCE_FUNCTIONS

stat_handler = get_stats_client(__name__)
logger = logging.getLogger(__name__)

# AWS can't restore the Middle East (Bahrain) region, and its endpoints refuse
# connections. Accounts that opted in still list it, so every sync of those
# accounts fails there, and the syncs that keep data through a regional failure
# would never run cleanup for them again.
UNAVAILABLE_AWS_REGIONS = frozenset({"me-south-1"})


@dataclass(frozen=True)
class AWSOrganizationDiscoveryCandidate:
    profile_name: str
    account_id: str
    organization_id: str | None = None
    management_account_id: str | None = None
    result: organizations.AWSOrganizationSyncResult | None = None


# DEPRECATED: this is for backward compatibility, will be removed in v1.0.0
def _normalize_requested_syncs(aws_requested_syncs: Iterable[str]) -> list[str]:
    """
    Auto-include dependent sync phases for backward compatibility.
    E.g., requesting 'ec2:load_balancer_v2' alone will auto-include 'ec2:load_balancer_v2:expose'.
    """
    # Preserve order + dedupe
    requested_syncs = list(dict.fromkeys(aws_requested_syncs))
    requested_syncs_set = set(requested_syncs)

    if (
        "ec2:load_balancer_v2" in requested_syncs_set
        and "ec2:load_balancer_v2:expose" not in requested_syncs_set
    ):
        requested_syncs.append("ec2:load_balancer_v2:expose")
        logger.info(
            "Auto-including 'ec2:load_balancer_v2:expose' because "
            "'ec2:load_balancer_v2' was requested.",
        )

    return requested_syncs


def _build_aws_sync_kwargs(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    sync_tag: int,
    common_job_parameters: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "neo4j_session": neo4j_session,
        "boto3_session": boto3_session,
        "regions": regions,
        "current_aws_account_id": current_aws_account_id,
        "update_tag": sync_tag,
        "common_job_parameters": common_job_parameters,
    }


def _sync_one_account(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.Session,
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict[str, Any],
    regions: list[str] | None = None,
    aws_requested_syncs: Iterable[str] = RESOURCE_FUNCTIONS.keys(),
    aiobotocore_session: AioSession | None = None,
    aiobotocore_session_factory: Callable[[], AioSession] | None = None,
) -> None:
    migrate_legacy_aws_labels(neo4j_session, current_aws_account_id)

    # Autodiscover the regions supported by the account unless the user has specified the regions to sync.
    if not regions:
        regions = _autodiscover_account_regions(boto3_session, current_aws_account_id)

    sync_args = _build_aws_sync_kwargs(
        neo4j_session,
        boto3_session,
        regions,
        current_aws_account_id,
        update_tag,
        common_job_parameters,
    )

    aws_requested_syncs = _normalize_requested_syncs(aws_requested_syncs)

    # Validate that all requested syncs exist
    requested_syncs_set = set(aws_requested_syncs)
    invalid_syncs = requested_syncs_set - set(RESOURCE_FUNCTIONS.keys())
    if invalid_syncs:
        raise ValueError(
            f"AWS sync function(s) {invalid_syncs} were specified but do not exist. Did you misspell them?",
        )

    # Warn if modules are requested without their dependencies
    # Dependencies: {module: [required_dependencies]}
    module_dependencies = {
        "ssm": ["ec2:instance"],
        "ec2:images": ["ec2:instance"],
        "ec2:autoscalinggroup": ["ec2:launch_templates", "ec2:instance", "ec2:subnet"],
        "ec2:load_balancer": ["ec2:subnet", "ec2:instance"],
        "ec2:load_balancer_v2": ["ec2:subnet", "ec2:instance"],
        "ec2:load_balancer_v2:expose": [
            "ec2:load_balancer_v2",
            "ec2:network_interface",
            "ec2:subnet",
        ],
        "ec2:route_table": ["ec2:vpc_endpoint"],
        # ECS matches existing roles, images, instances, ENIs, and target groups.
        "ecs": [
            "iam",
            "ecr",
            "ec2:instance",
            "ec2:network_interface",
            "ec2:load_balancer_v2",
        ],
        "dynamodb": ["kms"],
        # s3/rds/efs create canonical (:...)-[:ENCRYPTED_BY]->(:AWSKMSKey) edges by
        # matching existing AWSKMSKey nodes on their ARN, so kms must sync first.
        "s3": ["kms"],
        # rds also links to existing AWSSecretsManagerSecret nodes by ARN.
        "rds": ["kms", "secretsmanager"],
        "efs": ["kms"],
        # `route53` creates DNS_POINTS_TO edges by matching already-existing target nodes,
        # so selecting it without these produces zero such edges, and cleanup_route53 then
        # deletes the ones a previous run had created. AWSESDomain is deliberately absent:
        # `elasticsearch` runs after `route53`, so that edge is never created on a first run
        # no matter what the user selects, and a warning here would not help.
        "route53": [
            "ec2:load_balancer",
            "ec2:load_balancer_v2",
            "ec2:instance",
            "elastic_ip_addresses",
        ],
        # `wafv2` creates PROTECTS edges by matching already-loaded load balancers,
        # API Gateway stages, and CloudFront distributions.
        "wafv2": ["ec2:load_balancer_v2", "apigateway", "cloudfront"],
        # `backup` creates BACKS_UP edges by matching already-loaded resources on
        # their ARN, ENCRYPTED_BY edges to existing AWSKMSKey nodes, and
        # ASSOCIATED_WITH edges to existing AWSRole nodes.
        "backup": [
            "iam",
            "kms",
            "ec2:instance",
            "ec2:volumes",
            "rds",
            "dynamodb",
            "efs",
            "s3",
        ],
    }
    for module, dependencies in module_dependencies.items():
        if module in requested_syncs_set:
            missing_deps = [
                dep for dep in dependencies if dep not in requested_syncs_set
            ]
            if missing_deps:
                logger.warning(
                    f"Module '{module}' is requested without its dependencies {missing_deps}. "
                    f"Some relationships may not be created if the dependency data doesn't exist in Neo4j.",
                )

    _withdraw_unmodeled_internet_paths_check(
        neo4j_session,
        requested_syncs_set,
        common_job_parameters,
    )

    # Iterate over RESOURCE_FUNCTIONS to preserve defined sync order (dependencies)
    # Skip modules not in the user's requested list
    for func_name in RESOURCE_FUNCTIONS:
        if func_name not in requested_syncs_set:
            continue
        if func_name in AIOBOTOCORE_RESOURCE_FUNCTIONS and (
            aiobotocore_session_factory is not None or aiobotocore_session is None
        ):
            # Each of these syncs runs its own event loop, and a session's
            # refreshable credentials hold an asyncio.Lock that binds to the first
            # loop whose tasks contend for it. A session reused by a later sync
            # fails its next concurrent credential refresh with "bound to a
            # different event loop".
            aiobotocore_session_factory = aiobotocore_session_factory or AioSession
            aiobotocore_session = aiobotocore_session_factory()

        # Skip permission relationships and tags for now because they rely on data already being in the graph
        if func_name == "ecr:image_layers":
            RESOURCE_FUNCTIONS[func_name](
                neo4j_session,
                aiobotocore_session,
                regions,
                current_aws_account_id,
                update_tag,
                common_job_parameters,
                aiobotocore_session_factory=aiobotocore_session_factory,
            )
        elif func_name == "inspector":
            RESOURCE_FUNCTIONS[func_name](
                neo4j_session,
                aiobotocore_session,
                regions,
                current_aws_account_id,
                update_tag,
                common_job_parameters,
            )
        elif func_name in ["permission_relationships", "resourcegroupstaggingapi"]:
            continue
        else:
            RESOURCE_FUNCTIONS[func_name](**sync_args)

    # MAP IAM permissions
    if "permission_relationships" in aws_requested_syncs:
        RESOURCE_FUNCTIONS["permission_relationships"](**sync_args)

    # AWS Tags - Must always be last.
    if "resourcegroupstaggingapi" in aws_requested_syncs:
        RESOURCE_FUNCTIONS["resourcegroupstaggingapi"](**sync_args)

    run_typed_analysis_and_ensure_deps(
        AWS_EC2_IAM_INSTANCE_PROFILE,
        AWS_EC2_IAM_INSTANCE_PROFILE_DEPS,
        requested_syncs_set,
        common_job_parameters,
        neo4j_session,
    )

    run_typed_analysis_and_ensure_deps(
        AWS_LAMBDA_ECR,
        AWS_LAMBDA_ECR_DEPS,
        requested_syncs_set,
        common_job_parameters,
        neo4j_session,
    )

    run_typed_analysis_and_ensure_deps(
        AWS_IAM_PRINCIPAL_PRIVILEGES,
        AWS_IAM_PRINCIPAL_PRIVILEGES_DEPS,
        requested_syncs_set,
        common_job_parameters,
        neo4j_session,
    )

    if AWS_LB_NACL_DIRECT_DEPS.issubset(requested_syncs_set):
        run_typed_analysis_job(
            AWS_LB_NACL_DIRECT,
            neo4j_session,
            common_job_parameters,
        )

    _check_unmodeled_internet_paths(
        neo4j_session,
        requested_syncs_set,
        common_job_parameters,
    )

    merge_module_sync_metadata(
        neo4j_session,
        group_type="AWSAccount",
        group_id=current_aws_account_id,
        synced_type="AWSAccount",
        update_tag=update_tag,
        stat_handler=stat_handler,
    )


def _autodiscover_account_regions(
    boto3_session: boto3.Session,
    account_id: str,
) -> List[str]:
    regions: List[str] = []
    try:
        regions = ec2.get_ec2_regions(boto3_session)
    except botocore.exceptions.ClientError as e:
        logger.debug("Error occurred getting EC2 regions.", exc_info=True)
        logger.error(
            (
                "Failed to retrieve AWS region list, an error occurred: %s. Could not get regions for account %s."
            ),
            e,
            account_id,
        )
        raise
    unavailable_regions = sorted(UNAVAILABLE_AWS_REGIONS.intersection(regions))
    if unavailable_regions:
        logger.warning(
            "Skipping unavailable AWS regions %s for account %s. Cleanup removes the "
            "data that earlier syncs loaded from them. To sync them anyway, pass every "
            "region to sync, including them, in --aws-regions.",
            ", ".join(unavailable_regions),
            account_id,
        )
    return [region for region in regions if region not in UNAVAILABLE_AWS_REGIONS]


def _resolve_aws_ssm_public_parameter_prefix_allowlist(
    config_value: str | None,
    env_value: str | None,
) -> str:
    if config_value is not None:
        return config_value
    if env_value is not None:
        return env_value
    return ""


def _get_account_partition(
    boto3_session: boto3.Session,
    regions: list[str] | None,
) -> str:
    """
    Return the AWS partition of an account, for example "aws-us-gov" for GovCloud.

    It matches the partition that the account sync uses for synthesized ARNs: the partition of the
    regions to sync or, when the regions are discovered, of the session's configured region.
    Without a region, botocore resolves the account's endpoints in "aws".
    """
    return get_account_partition(regions or [], boto3_session.region_name)


def _get_boto3_session_for_profile(
    default_boto3_session: boto3.Session,
    profile_name: str | None,
) -> boto3.Session:
    if profile_name in {None, "default"}:
        return default_boto3_session
    return boto3.Session(profile_name=profile_name)


def _sync_shared_public_ssm_parameters(
    neo4j_session: neo4j.Session,
    default_boto3_session: boto3.Session,
    aws_accounts: Mapping[str, str],
    requested_syncs: List[str],
    common_job_parameters: Dict[str, Any],
    configured_regions: list[str] | None,
    aws_best_effort_mode: bool,
) -> None:
    if "ssm" not in requested_syncs:
        return

    if not ssm_intel.get_public_parameter_prefixes(common_job_parameters):
        ssm_intel.sync_public_parameters(
            neo4j_session,
            {},
            common_job_parameters["UPDATE_TAG"],
            common_job_parameters,
        )
        return

    region_session_candidates: dict[str, list[boto3.Session]] = {}
    all_profiles_prepared = True
    for profile_name, account_id in aws_accounts.items():
        try:
            boto3_session = _get_boto3_session_for_profile(
                default_boto3_session,
                profile_name,
            )
            profile_regions = configured_regions or _autodiscover_account_regions(
                boto3_session,
                account_id,
            )
        except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError):
            if not aws_best_effort_mode:
                raise
            logger.warning(
                "Unable to prepare an AWS profile for shared public SSM parameter sync; continuing because aws-best-effort-mode is on.",
                exc_info=True,
            )
            all_profiles_prepared = False
            continue

        for region in profile_regions:
            region_session_candidates.setdefault(region, []).append(boto3_session)

    ssm_intel.sync_public_parameters(
        neo4j_session,
        region_session_candidates,
        common_job_parameters["UPDATE_TAG"],
        common_job_parameters,
        cleanup_allowed=all_profiles_prepared,
    )


def _sync_aws_organization_for_account(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.Session,
    account_id: str,
    sync_tag: int,
    common_job_parameters: Dict,
) -> organizations.AWSOrganizationSyncResult:
    logger.info("Trying to sync AWS Organizations hierarchy.")
    try:
        client = create_boto3_client(boto3_session, "organizations")
        return organizations.sync_aws_organization(
            neo4j_session,
            client,
            account_id,
            sync_tag,
            common_job_parameters,
        )
    except botocore.exceptions.ClientError as e:
        error_code = e.response.get("Error", {}).get("Code")
        if error_code == "AWSOrganizationsNotInUseException":
            logger.info(
                "The current account (%s) is not a member of an AWS Organization.",
                account_id,
            )
            return organizations.AWSOrganizationSyncResult(
                account_id,
                organizations.AWSOrganizationSyncStatus.NOT_IN_ORG,
                error_code=error_code,
            )
        logger.warning(
            "The current account (%s) doesn't have enough permissions to sync AWS Organizations hierarchy. "
            "AWS Organizations error code: %s.",
            account_id,
            error_code,
            exc_info=True,
        )
        status = (
            organizations.AWSOrganizationSyncStatus.ACCESS_DENIED
            if error_code in {"AccessDenied", "AccessDeniedException"}
            else organizations.AWSOrganizationSyncStatus.INCOMPLETE
        )
        return organizations.AWSOrganizationSyncResult(
            account_id,
            status,
            error_code=error_code,
        )


def _discover_aws_organization_candidate(
    profile_name: str,
    account_id: str,
    use_explicit_profile: bool,
) -> AWSOrganizationDiscoveryCandidate:
    session_kwargs = {"profile_name": profile_name} if use_explicit_profile else {}
    boto3_session = boto3.Session(**session_kwargs)
    try:
        client = create_boto3_client(boto3_session, "organizations")
        response = client.describe_organization()
        organization = response["Organization"]
    except botocore.exceptions.ClientError as e:
        result = organizations.get_aws_organization_sync_result_from_client_error(
            account_id,
            e,
        )
        if result.status == organizations.AWSOrganizationSyncStatus.NOT_IN_ORG:
            logger.info(
                "The current account (%s) is not a member of an AWS Organization.",
                account_id,
            )
        elif result.status == organizations.AWSOrganizationSyncStatus.ACCESS_DENIED:
            logger.warning(
                "The current account (%s) doesn't have enough permissions to describe AWS Organizations. "
                "AWS Organizations error code: %s.",
                account_id,
                result.error_code,
                exc_info=True,
            )
        else:
            logger.warning(
                "Unable to describe AWS Organization for account %s. AWS Organizations error code: %s.",
                account_id,
                result.error_code,
                exc_info=True,
            )
        return AWSOrganizationDiscoveryCandidate(
            profile_name,
            account_id,
            result=result,
        )
    return AWSOrganizationDiscoveryCandidate(
        profile_name,
        account_id,
        organization_id=organization["Id"],
        management_account_id=organization.get("MasterAccountId"),
    )


def _discover_aws_organization_candidates(
    accounts: Dict[str, str],
    use_explicit_profile: bool,
) -> list[AWSOrganizationDiscoveryCandidate]:
    account_items = list(accounts.items())
    if not use_explicit_profile and len(account_items) > 1:
        logger.warning(
            "AWS Organizations discovery is using the default AWS session, so only the first configured AWS account "
            "(%s) will be probed. Use --aws-sync-all-profiles to probe multiple configured profiles.",
            account_items[0][1],
        )
    if not use_explicit_profile:
        account_items = account_items[:1]
    if not account_items:
        return []

    return [
        _discover_aws_organization_candidate(
            profile_name,
            account_id,
            use_explicit_profile,
        )
        for profile_name, account_id in account_items
    ]


def _group_aws_organization_candidates(
    candidates: Iterable[AWSOrganizationDiscoveryCandidate],
) -> tuple[
    list[organizations.AWSOrganizationSyncResult],
    dict[str, list[AWSOrganizationDiscoveryCandidate]],
]:
    results: list[organizations.AWSOrganizationSyncResult] = []
    candidates_by_organization: dict[str, list[AWSOrganizationDiscoveryCandidate]] = {}
    for candidate in candidates:
        if candidate.result is not None:
            results.append(candidate.result)
            continue
        if candidate.organization_id is None:
            continue
        candidates_by_organization.setdefault(candidate.organization_id, []).append(
            candidate,
        )
    return results, candidates_by_organization


def _sync_aws_organization_candidate_groups(
    neo4j_session: neo4j.Session,
    candidates_by_organization: dict[str, list[AWSOrganizationDiscoveryCandidate]],
    sync_tag: int,
    common_job_parameters: Dict[str, Any],
    use_explicit_profile: bool,
) -> list[organizations.AWSOrganizationSyncResult]:
    results: list[organizations.AWSOrganizationSyncResult] = []
    for organization_id, organization_candidates in candidates_by_organization.items():
        organization_candidates.sort(
            key=lambda candidate: (
                candidate.account_id != candidate.management_account_id,
            ),
        )
        for candidate in organization_candidates:
            session_kwargs = (
                {"profile_name": candidate.profile_name} if use_explicit_profile else {}
            )
            boto3_session = boto3.Session(**session_kwargs)
            result = _sync_aws_organization_for_account(
                neo4j_session,
                boto3_session,
                candidate.account_id,
                sync_tag,
                common_job_parameters,
            )
            results.append(result)
            if result.status in {
                organizations.AWSOrganizationSyncStatus.SYNCED,
                organizations.AWSOrganizationSyncStatus.ALREADY_SYNCED,
            }:
                break
        else:
            logger.warning(
                "Unable to find an account with access to enumerate AWS Organization %s.",
                organization_id,
            )
    return results


def _sync_explicit_aws_organization_accounts(
    neo4j_session: neo4j.Session,
    accounts: Dict[str, str],
    sync_tag: int,
    common_job_parameters: Dict[str, Any],
    organization_account_ids: Iterable[str],
    use_explicit_profile: bool = False,
) -> list[organizations.AWSOrganizationSyncResult]:
    account_ids = set(organization_account_ids)
    candidate_accounts = {
        profile_name: account_id
        for profile_name, account_id in accounts.items()
        if account_id in account_ids
    }
    candidates = _discover_aws_organization_candidates(
        candidate_accounts,
        use_explicit_profile,
    )
    results, candidates_by_organization = _group_aws_organization_candidates(
        candidates,
    )
    results.extend(
        _sync_aws_organization_candidate_groups(
            neo4j_session,
            candidates_by_organization,
            sync_tag,
            common_job_parameters,
            use_explicit_profile,
        )
    )

    missing_account_ids = account_ids - set(accounts.values())
    if missing_account_ids:
        logger.warning(
            "AWS Organizations sync candidate account IDs are not in the AWS sync account list: %s.",
            ", ".join(sorted(missing_account_ids)),
        )

    return results


def _sync_aws_organizations_for_accounts(
    neo4j_session: neo4j.Session,
    accounts: Dict[str, str],
    sync_tag: int,
    common_job_parameters: Dict[str, Any],
    organization_account_ids: Iterable[str] | None = None,
    use_explicit_profile: bool = False,
) -> list[organizations.AWSOrganizationSyncResult]:
    """
    Discover AWS Organizations before per-account resource sync.

    This keeps standard Cartography's sequential CLI/library flow compatible while
    giving external orchestrators a single phase they can call before parallel
    account fanout.
    """
    if organization_account_ids is not None:
        return _sync_explicit_aws_organization_accounts(
            neo4j_session,
            accounts,
            sync_tag,
            common_job_parameters,
            organization_account_ids,
            use_explicit_profile=use_explicit_profile,
        )

    results: list[organizations.AWSOrganizationSyncResult] = []
    candidates = _discover_aws_organization_candidates(accounts, use_explicit_profile)
    discovery_results, candidates_by_organization = _group_aws_organization_candidates(
        candidates,
    )
    results.extend(discovery_results)
    results.extend(
        _sync_aws_organization_candidate_groups(
            neo4j_session,
            candidates_by_organization,
            sync_tag,
            common_job_parameters,
            use_explicit_profile,
        )
    )

    return results


def _sync_multiple_accounts(
    neo4j_session: neo4j.Session,
    accounts: Dict[str, str],
    sync_tag: int,
    common_job_parameters: Dict[str, Any],
    aws_best_effort_mode: bool,
    aws_requested_syncs: List[str] = [],
    regions: list[str] | None = None,
    organization_account_ids: Iterable[str] | None = None,
    use_explicit_profile: bool = False,
) -> bool:
    logger.info("Syncing AWS accounts: %s", ", ".join(accounts.values()))
    # Each account's root principal ARN must use the partition of its credentials, for example
    # "aws-us-gov" for GovCloud.
    account_partitions = {
        account_id: _get_account_partition(
            boto3.Session(
                **({"profile_name": profile_name} if use_explicit_profile else {})
            ),
            regions,
        )
        for profile_name, account_id in accounts.items()
    }
    organizations.sync(
        neo4j_session,
        accounts,
        sync_tag,
        common_job_parameters,
        account_partitions,
    )
    _sync_aws_organizations_for_accounts(
        neo4j_session,
        accounts,
        sync_tag,
        common_job_parameters,
        organization_account_ids=organization_account_ids,
        use_explicit_profile=use_explicit_profile,
    )

    failed_account_ids = []
    exception_tracebacks = []

    for profile_name, account_id in accounts.items():
        logger.info(
            "Syncing AWS account with ID '%s' using configured profile '%s'.",
            account_id,
            profile_name,
        )
        common_job_parameters["AWS_ID"] = account_id
        # When use_explicit_profile is set, honor configured profiles (hub/spoke STS assume-role configs, #1142/#1185).
        # Otherwise fall back to the default session so env-var-only credentials keep working when ~/.aws/config is absent (#1042).
        session_kwargs = {"profile_name": profile_name} if use_explicit_profile else {}
        boto3_session = boto3.Session(**session_kwargs)

        try:
            _sync_one_account(
                neo4j_session,
                boto3_session,
                account_id,
                sync_tag,
                common_job_parameters,
                regions=regions,
                aws_requested_syncs=aws_requested_syncs,  # Could be replaced later with per-account requested syncs
                aiobotocore_session_factory=partial(
                    AioSession,
                    profile=profile_name if use_explicit_profile else None,
                ),
            )
        except Exception as e:
            if aws_best_effort_mode:
                timestamp = datetime.datetime.now()
                failed_account_ids.append(account_id)
                exception_traceback = traceback.TracebackException.from_exception(e)
                traceback_string = "".join(exception_traceback.format())
                exception_tracebacks.append(
                    f"{timestamp} - Exception for account ID: {account_id}\n{traceback_string}",
                )
                logger.warning(
                    f"Caught exception syncing account {account_id}. aws-best-effort-mode is on so we are continuing "
                    f"on to the next AWS account. All exceptions will be aggregated and re-logged at the end of the "
                    f"sync.",
                    exc_info=True,
                )
                continue
            else:
                raise

    if failed_account_ids:
        logger.error(f"AWS sync failed for accounts {failed_account_ids}")
        raise Exception("\n".join(exception_tracebacks))

    del common_job_parameters["AWS_ID"]

    # There may be orphan Principals which point outside of known AWS accounts. This job cleans
    # up those nodes after all AWS accounts have been synced.
    if not failed_account_ids:
        run_cleanup_job(
            "aws_post_ingestion_principals_cleanup.json",
            neo4j_session,
            common_job_parameters,
        )
        # AWSTag nodes are shared across accounts, so unlinked ones can only be removed once
        # every account has linked its tags. This is skipped when an account failed in
        # best-effort mode (the raise above), so tags that account would have linked survive
        # and any true orphans are removed on the next fully successful sync.
        if "resourcegroupstaggingapi" in aws_requested_syncs:
            resourcegroupstaggingapi.cleanup_orphan_tags(
                neo4j_session,
                common_job_parameters,
            )
        return True
    return False


# Per-account analysis jobs must only run when every producer was refreshed.
AWS_EC2_IAM_INSTANCE_PROFILE_DEPS = {
    "iam",
    "iaminstanceprofiles",
    "ec2:instance",
}
AWS_LAMBDA_ECR_DEPS = {"ecr", "lambda_function"}
AWS_IAM_PRINCIPAL_PRIVILEGES_DEPS = {"iam"}
AWS_LB_NACL_DIRECT_DEPS = {
    "ec2:network_acls",
    "ec2:load_balancer_v2",
    "ec2:subnet",
}
# The account's check of internet entry points that the graph cannot follow also
# vouches for the load balancers, IP targets and interfaces that the ECS check
# reads, so it runs only when all of these were synced. IP targets resolve through
# the VPC of the target's subnet, which only the subnet sync records.
# The check records when it ran, so consumers never mistake an unchecked account for
# a clear one.
AWS_UNMODELED_INTERNET_PATHS_DEPS = {
    "apigateway",
    "apigatewayv2",
    "cloudfront",
    "ec2:load_balancer_v2",
    "ec2:load_balancer_v2:expose",
    "ec2:network_interface",
    "ec2:subnet",
}

# Resource syncs that feed the `exposed_internet` flag: AWS_EC2_ASSET_EXPOSURE_JOBS (which sets it on
# load balancers, instances, etc.) only runs when all of these were requested this cycle.
AWS_EC2_ASSET_EXPOSURE_DEPS = {
    "ec2:instance",
    "ec2:security_group",
    "ec2:load_balancer",
    "ec2:load_balancer_v2",
}
# The instance job also follows ip-target exposure from an AWSEC2PrivateIp to the instance that owns
# its ENI, so it needs the ENI sync and the IP-target EXPOSE edges too. Without them, a partial sync
# would clear an instance's elbv2 flag and never restore it.
AWS_EC2_ASSET_EXPOSURE_INSTANCE_DEPS = AWS_EC2_ASSET_EXPOSURE_DEPS | {
    "ec2:load_balancer_v2:expose",
    "ec2:network_interface",
}
# The Auto Scaling group job copies the instance flags, so it needs everything the instance job does.
AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP_DEPS = (
    AWS_EC2_ASSET_EXPOSURE_INSTANCE_DEPS | {"ec2:autoscalinggroup"}
)
# Both the ECS internet-exposure property and the LB->container edge gate on lb.exposed_internet, so
# they must require the full producer dependency set above: otherwise a partial sync that skips the
# producer would leave a stale exposed_internet flag and let these consumers label/link containers
# from it. On top of that they read the ECS graph, the LB EXPOSE edges, and the ENI chain directly
# (the ECS "direct" statement also reads security-group inbound rules), so add those syncs too.
AWS_ECS_ASSET_EXPOSURE_DEPS = AWS_EC2_ASSET_EXPOSURE_DEPS | {
    "ecs",
    "ec2:load_balancer_v2:expose",
    "ec2:network_interface",
}
AWS_LB_CONTAINER_EXPOSURE_DEPS = AWS_EC2_ASSET_EXPOSURE_DEPS | {
    "ecs",
    "ec2:load_balancer_v2:expose",
    "ec2:network_interface",
}


def _withdraw_unmodeled_internet_paths_check(
    neo4j_session: neo4j.Session,
    requested_syncs: set[str],
    common_job_parameters: Dict[str, Any],
) -> None:
    # Runs before the account's syncs, so a run that syncs only some of the inputs,
    # or fails part-way after loading one, leaves the account unchecked: an older
    # check never vouches for data that changed since.
    if not AWS_UNMODELED_INTERNET_PATHS_DEPS & requested_syncs:
        return
    run_typed_analysis_job(
        AWS_UNMODELED_INTERNET_PATHS,
        neo4j_session,
        {**common_job_parameters, "CHECK_INPUTS_SYNCED": False},
    )


def _check_unmodeled_internet_paths(
    neo4j_session: neo4j.Session,
    requested_syncs: set[str],
    common_job_parameters: Dict[str, Any],
) -> None:
    if not AWS_UNMODELED_INTERNET_PATHS_DEPS.issubset(requested_syncs):
        return
    run_typed_analysis_job(
        AWS_UNMODELED_INTERNET_PATHS,
        neo4j_session,
        {**common_job_parameters, "CHECK_INPUTS_SYNCED": True},
    )


@timeit
def _perform_aws_analysis(
    requested_syncs: List[str],
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict[str, Any],
) -> None:
    """
    Performs AWS analysis jobs that span multiple accounts.
    """
    requested_syncs_as_set = set(requested_syncs)

    run_analysis_and_ensure_deps(
        "aws_ip_node_label_migration.json",
        {"ec2:security_group"},
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    # DEPRECATED: compatibility migration for the AWSNameServer.zoneid property. It
    # runs once per sync rather than once per account because it reads every name
    # server. Remove in v1.0.0.
    run_analysis_and_ensure_deps(
        "aws_route53_nameserver_zoneid_migration.json",
        {"route53"},
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    # DEPRECATED: cleanup for pre-data-model AWS nodes with no sub-resource edge,
    # which no module's cleanup reaches; remove in v1.0.0 with AWS_LABEL_MIGRATIONS.
    run_analysis_and_ensure_deps(
        "aws_legacy_node_cleanup.json",
        set(),
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    for job in AWS_EC2_ASSET_EXPOSURE_JOBS:
        dependencies = AWS_EC2_ASSET_EXPOSURE_DEPS
        if job is AWS_EC2_ASSET_EXPOSURE_INSTANCE:
            dependencies = AWS_EC2_ASSET_EXPOSURE_INSTANCE_DEPS
        elif job is AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP:
            dependencies = AWS_EC2_ASSET_EXPOSURE_AUTO_SCALING_GROUP_DEPS
        run_typed_analysis_and_ensure_deps(
            job,
            dependencies,
            requested_syncs_as_set,
            common_job_parameters,
            neo4j_session,
        )

    for job in AWS_EC2_KEYPAIR_ANALYSIS_JOBS:
        run_typed_analysis_and_ensure_deps(
            job,
            {"ec2:keypair"},
            requested_syncs_as_set,
            common_job_parameters,
            neo4j_session,
        )

    run_typed_analysis_and_ensure_deps(
        AWS_EKS_ASSET_EXPOSURE,
        {"eks"},
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    run_typed_analysis_and_ensure_deps(
        AWS_FOREIGN_ACCOUNTS,
        set(),  # This job has no requirements
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    # Both the ECS container internet-exposure property and the LB->container EXPOSE edge gate on
    # lb.exposed_internet, so they run here (after AWS_EC2_ASSET_EXPOSURE_JOBS) rather than in the
    # per-account phase. Their dependency sets (see above) require the exposed_internet producer's
    # syncs plus the ECS / ENI / SG data they read, so a partial sync skips them instead of labelling
    # containers from a stale exposed_internet flag, security group, or ENI.
    run_typed_analysis_and_ensure_deps(
        AWS_ECS_ASSET_EXPOSURE,
        AWS_ECS_ASSET_EXPOSURE_DEPS,
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    run_typed_analysis_and_ensure_deps(
        AWS_LB_CONTAINER_EXPOSURE,
        AWS_LB_CONTAINER_EXPOSURE_DEPS,
        requested_syncs_as_set,
        common_job_parameters,
        neo4j_session,
    )

    # Runs on every AWS run, after every account's own check and after
    # AWS_ECS_ASSET_EXPOSURE. It needs no sync dependencies, because it checks a task
    # only when its account was checked in the run that synced the task, and running
    # it every time retires the results that a partial run has made stale.
    run_typed_analysis_job(
        AWS_ECS_NO_MODELED_INTERNET_PATH,
        neo4j_session,
        common_job_parameters,
    )


@timeit
def start_aws_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    aws_ssm_public_parameter_prefix_allowlist = (
        _resolve_aws_ssm_public_parameter_prefix_allowlist(
            config.aws_ssm_public_parameter_prefix_allowlist,
            os.getenv("AWS_SSM_PUBLIC_PARAMETER_PREFIX_ALLOWLIST"),
        )
    )
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "permission_relationships_file": config.permission_relationships_file,
        "aws_guardduty_severity_threshold": config.aws_guardduty_severity_threshold,
        "aws_cloudtrail_management_events_lookback_hours": config.aws_cloudtrail_management_events_lookback_hours,
        "experimental_aws_inspector_batch": config.experimental_aws_inspector_batch,
        "aws_inspector_ecr_in_use_days": config.aws_inspector_ecr_in_use_days,
        "aws_tagging_api_cleanup_batch": config.aws_tagging_api_cleanup_batch,
        "aws_ssm_public_parameter_prefix_allowlist": aws_ssm_public_parameter_prefix_allowlist,
    }
    try:
        boto3_session = boto3.Session()
    except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError) as e:
        logger.debug("Error occurred calling boto3.Session().", exc_info=True)
        logger.error(
            (
                "Unable to initialize the default AWS session, an error occurred: %s. Make sure your AWS credentials "
                "are configured correctly, your AWS config file is valid, and your credentials have the SecurityAudit "
                "policy attached."
            ),
            e,
        )
        return

    if config.aws_sync_all_profiles:
        aws_accounts = organizations.get_aws_accounts_from_botocore_config(
            boto3_session,
        )
    else:
        aws_accounts = organizations.get_aws_account_default(boto3_session)

    if not aws_accounts:
        logger.warning(
            "No valid AWS credentials could be found. No AWS accounts can be synced. Exiting AWS sync stage.",
        )
        return
    if len(list(aws_accounts.values())) != len(set(aws_accounts.values())):
        logger.warning(
            (
                "There are duplicate AWS accounts in your AWS configuration. It is strongly recommended that you run "
                "cartography with an AWS configuration which has exactly one profile for each AWS account you want to "
                f"sync. Doing otherwise will result in undefined and untested behavior. Account list: {aws_accounts}"
            ),
        )

    requested_syncs: List[str] = list(RESOURCE_FUNCTIONS.keys())
    if config.aws_requested_syncs:
        requested_syncs = parse_and_validate_aws_requested_syncs(
            config.aws_requested_syncs,
        )
    requested_syncs = _normalize_requested_syncs(requested_syncs)

    if config.aws_regions:
        regions = parse_and_validate_aws_regions(config.aws_regions)
    else:
        regions = None
    if config.aws_organization_account_ids:
        organization_account_ids = parse_and_validate_aws_account_ids(
            config.aws_organization_account_ids,
        )
    else:
        organization_account_ids = None

    sync_successful = _sync_multiple_accounts(
        neo4j_session,
        aws_accounts,
        config.update_tag,
        common_job_parameters,
        config.aws_best_effort_mode,
        requested_syncs,
        regions=regions,
        organization_account_ids=organization_account_ids,
        # Today this flag mirrors aws_sync_all_profiles 1:1; it's named separately so _sync_multiple_accounts
        # stays decoupled from the CLI option should the two ever diverge.
        use_explicit_profile=config.aws_sync_all_profiles,
    )

    if sync_successful:
        _sync_shared_public_ssm_parameters(
            neo4j_session,
            boto3_session,
            aws_accounts,
            requested_syncs,
            common_job_parameters,
            regions,
            config.aws_best_effort_mode,
        )
        _perform_aws_analysis(requested_syncs, neo4j_session, common_job_parameters)
