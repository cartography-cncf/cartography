import json
import logging
from typing import Any

import boto3
import boto3.session
import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.models.aws.guardduty.detectors import GuardDutyDetectorSchema
from cartography.models.aws.guardduty.findings import GuardDutyFindingSchema
from cartography.stats import get_stats_client
from cartography.util import aws_handle_regions
from cartography.util import aws_paginate
from cartography.util import merge_module_sync_metadata
from cartography.util import timeit

logger = logging.getLogger(__name__)
stat_handler = get_stats_client(__name__)


def _get_severity_range_for_threshold(
    severity_threshold: str | None,
) -> list[str] | None:
    """
    Convert severity threshold string to GuardDuty numeric severity range.

    GuardDuty severity mappings:
    - LOW: 1.0-3.9
    - MEDIUM: 4.0-6.9
    - HIGH: 7.0-8.9
    - CRITICAL: 9.0-10.0

    :param severity_threshold: Severity threshold (LOW, MEDIUM, HIGH, CRITICAL)
    :return: List of numeric severity ranges to include, or None for no filtering
    """
    if not severity_threshold:
        return None

    threshold_upper = severity_threshold.upper().strip()

    # Map threshold to numeric ranges - include threshold level and above
    if threshold_upper == "LOW":
        return ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]  # All severities
    elif threshold_upper == "MEDIUM":
        return ["4", "5", "6", "7", "8", "9", "10"]  # MEDIUM and above
    elif threshold_upper == "HIGH":
        return ["7", "8", "9", "10"]  # HIGH and CRITICAL only
    elif threshold_upper == "CRITICAL":
        return ["9", "10"]  # CRITICAL only
    else:
        return None


def _severity_label(severity: Any) -> str | None:
    """
    Bucket GuardDuty's numeric severity into a normalized ontology severity label.

    GuardDuty severity is a float in the 1.0-10.0 range; the same Low/Medium/High/
    Critical bands used by `_get_severity_range_for_threshold` apply here. We store the
    lowercase label so the :SecurityIssue ontology (_ont_severity) can compare severity
    across providers whose native scales differ. The raw numeric value stays on the
    node's `severity` property.

    :param severity: The numeric GuardDuty severity value (or None).
    :return: One of "low", "medium", "high", "critical", or None if unparseable.
    """
    if severity is None:
        return None
    try:
        value = float(severity)
    except (TypeError, ValueError):
        return None
    if value >= 9.0:
        return "critical"
    if value >= 7.0:
        return "high"
    if value >= 4.0:
        return "medium"
    if value >= 1.0:
        return "low"
    return None


@aws_handle_regions
def get_detectors(
    boto3_session: boto3.session.Session,
    region: str,
) -> list[str]:
    """
    Get GuardDuty detector IDs for all detectors in a region.
    """
    client = create_boto3_client(boto3_session, "guardduty", region_name=region)

    # Get all detector IDs in this region
    detectors_response = client.list_detectors()
    detector_ids = detectors_response.get("DetectorIds", [])
    return detector_ids


@aws_handle_regions
def get_detector_details(
    boto3_session: boto3.session.Session,
    region: str,
    detector_ids: list[str],
) -> list[dict[str, Any]]:
    """
    Get metadata about GuardDuty detectors in a region.
    """
    if not detector_ids:
        return []

    client = create_boto3_client(boto3_session, "guardduty", region_name=region)
    detectors: list[dict[str, Any]] = []

    for detector_id in detector_ids:
        detector = client.get_detector(DetectorId=detector_id)

        detectors.append(
            {
                "id": detector_id,
                "findingpublishingfrequency": detector.get(
                    "FindingPublishingFrequency",
                ),
                "service_role": detector.get("ServiceRole"),
                "status": detector.get("Status"),
                "createdat": detector.get("CreatedAt"),
                "updatedat": detector.get("UpdatedAt"),
            },
        )

    return detectors


@aws_handle_regions
@timeit
def get_findings(
    boto3_session: boto3.session.Session,
    region: str,
    detector_id: str,
    severity_threshold: str | None = None,
) -> list[dict[str, Any]]:
    """
    Get GuardDuty findings for a specific detector.
    Only fetches unarchived findings to avoid including closed/resolved findings.
    Optionally filters by severity threshold.
    """
    client = create_boto3_client(boto3_session, "guardduty", region_name=region)

    # Build FindingCriteria - always exclude archived findings
    criteria = {"service.archived": {"Equals": ["false"]}}

    # Add severity filtering if threshold is provided
    severity_range = _get_severity_range_for_threshold(severity_threshold)
    if severity_range:
        min_severity = min(
            float(s) for s in severity_range
        )  # get min severity from range
        # I chose to ignore the type error here  because the AWS API has fields that require different types
        criteria["severity"] = {"GreaterThanOrEqual": int(min_severity)}  # type: ignore

    # Get all finding IDs for this detector with filtering
    finding_ids = list(
        aws_paginate(
            client,
            "list_findings",
            "FindingIds",
            DetectorId=detector_id,
            FindingCriteria={"Criterion": criteria},
        )
    )

    if not finding_ids:
        logger.info(f"No findings found for detector {detector_id} in region {region}")
        return []

    findings_data = []

    # Process findings in batches (GuardDuty API limit is 50)
    batch_size = 50
    for i in range(0, len(finding_ids), batch_size):
        batch_ids = finding_ids[i : i + batch_size]

        findings_response = client.get_findings(
            DetectorId=detector_id, FindingIds=batch_ids
        )

        findings_batch = findings_response.get("Findings", [])
        findings_data.extend(findings_batch)

    logger.info(
        f"Retrieved {len(findings_data)} findings for detector {detector_id} in region {region}"
    )
    return findings_data


def _extract_sample(service: dict[str, Any]) -> bool | None:
    # GuardDuty flags sample findings (CreateSampleFindings / the console
    # "Generate sample findings" button) with `"sample": true` *inside* the
    # JSON-encoded `service.additionalInfo.value` string, not as a top-level
    # field. boto3 returns that string verbatim, so parse it to recover the flag.
    additional_info = service.get("AdditionalInfo") or {}
    raw_value = additional_info.get("Value")
    if not raw_value:
        return None
    try:
        parsed = json.loads(raw_value)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    return parsed.get("sample")


def _principal_ids(
    user_type: str | None, principal_id: str | None
) -> tuple[str | None, str | None]:
    """Return (IAM user id, IAM role id) for a GuardDuty principal."""
    if not principal_id:
        return None, None
    if user_type == "IAMUser":
        return principal_id, None
    if user_type == "AssumedRole":
        # AssumedRole PrincipalId format: "AROAEXAMPLE:session-name".
        # Take the unique-id prefix to match AWSRole.roleid.
        return None, principal_id.split(":", 1)[0]
    return None, None


def _as_list(value: str | None) -> list[str]:
    return [value] if value else []


def _attack_sequence_fields(sequence: dict[str, Any]) -> dict[str, Any]:
    """
    Extract the affected resources and MITRE ATT&CK indicators of an Extended
    Threat Detection attack sequence (`Service.Detection.Sequence`).
    """
    fields: dict[str, Any] = {
        "_instance_ids": [],
        "_s3_bucket_names": [],
        "_eks_cluster_arns": [],
        "_access_key_ids": [],
        "_principal_user_ids": [],
        "_principal_role_ids": [],
        "sequence_tactics": None,
        "sequence_techniques": None,
    }
    for resource in sequence.get("Resources") or []:
        uid = resource.get("Uid")
        data = resource.get("Data") or {}
        resource_type = resource.get("ResourceType")
        if resource_type == "EC2_INSTANCE" and uid:
            fields["_instance_ids"].append(uid)
        elif resource_type == "S3_BUCKET":
            # Uid is the bucket ARN in any partition (arn:aws:, arn:aws-cn:,
            # arn:aws-us-gov:); AWSS3Bucket.id is the bucket name.
            name = (
                uid.split(":::", 1)[1]
                if uid and ":::" in uid
                else resource.get("Name") or uid
            )
            if name:
                fields["_s3_bucket_names"].append(name)
        elif resource_type == "EKS_CLUSTER":
            arn = (data.get("EksCluster") or {}).get("Arn")
            if arn:
                fields["_eks_cluster_arns"].append(arn)
        elif resource_type == "ACCESS_KEY":
            # The resource Uid is the key owner's principal id, not the key id.
            access_key = data.get("AccessKey") or {}
            user_id, role_id = _principal_ids(
                access_key.get("UserType"), access_key.get("PrincipalId")
            )
            if user_id:
                fields["_principal_user_ids"].append(user_id)
            if role_id:
                fields["_principal_role_ids"].append(role_id)

    for actor in sequence.get("Actors") or []:
        user = actor.get("User") or {}
        if user.get("CredentialUid"):
            fields["_access_key_ids"].append(user["CredentialUid"])
        user_id, role_id = _principal_ids(user.get("Type"), user.get("Uid"))
        if user_id:
            fields["_principal_user_ids"].append(user_id)
        if role_id:
            fields["_principal_role_ids"].append(role_id)

    for indicator in sequence.get("SequenceIndicators") or []:
        if indicator.get("Key") == "ATTACK_TACTIC":
            fields["sequence_tactics"] = indicator.get("Values")
        elif indicator.get("Key") == "ATTACK_TECHNIQUE":
            fields["sequence_techniques"] = indicator.get("Values")

    for key in (
        "_instance_ids",
        "_s3_bucket_names",
        "_eks_cluster_arns",
        "_access_key_ids",
        "_principal_user_ids",
        "_principal_role_ids",
    ):
        fields[key] = sorted(set(fields[key]))
    return fields


def transform_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Transform GuardDuty findings from API response to schema format."""
    transformed: list[dict[str, Any]] = []
    for f in findings:
        service = f.get("Service") or {}
        action = service.get("Action") or {}
        action_type = action.get("ActionType")

        # Extract AwsApiCallAction fields when applicable
        api_call: dict[str, Any] = {}
        if action_type == "AWS_API_CALL":
            api_call = action.get("AwsApiCallAction") or {}

        remote_ip_details = api_call.get("RemoteIpDetails") or {}
        remote_account_details = api_call.get("RemoteAccountDetails") or {}
        remote_country = remote_ip_details.get("Country") or {}
        remote_city = remote_ip_details.get("City") or {}
        remote_geo = remote_ip_details.get("GeoLocation") or {}
        remote_org = remote_ip_details.get("Organization") or {}

        item: dict[str, Any] = {
            "id": f["Id"],
            "arn": f.get("Arn"),
            "type": f.get("Type"),
            "severity": f.get("Severity"),
            "severity_label": _severity_label(f.get("Severity")),
            "title": f.get("Title"),
            "description": f.get("Description"),
            "confidence": f.get("Confidence"),
            "createdat": f.get("CreatedAt"),
            "updatedat": f.get("UpdatedAt"),
            "eventfirstseen": service.get(
                "EventFirstSeen",
                f.get("EventFirstSeen"),
            ),
            "eventlastseen": service.get(
                "EventLastSeen",
                f.get("EventLastSeen"),
            ),
            "accountid": f.get("AccountId"),
            "region": f.get("Region"),
            # GetFindings returns the detector id under `Service`.
            "detectorid": service.get("DetectorId", f.get("DetectorId")),
            # GuardDuty also sets this on the attack sequence itself, to its own ARN.
            "associated_attack_sequence_arn": (
                f.get("AssociatedAttackSequenceArn")
                if f.get("AssociatedAttackSequenceArn") != f.get("Arn")
                else None
            ),
            # `Archived` lives under the `Service` object per the AWS Finding
            # schema; fall back to a top-level `Archived` for safety.
            "archived": service.get("Archived", f.get("Archived")),
            "sample": _extract_sample(service),
            # Service-level fields
            "service_action_type": action_type,
            "service_count": service.get("Count"),
            "service_resource_role": service.get("ResourceRole"),
            # AwsApiCallAction fields
            "api_call_name": api_call.get("Api"),
            "api_call_service_name": api_call.get("ServiceName"),
            "api_call_caller_type": api_call.get("CallerType"),
            "api_call_error_code": api_call.get("ErrorCode"),
            "api_call_remote_ip": remote_ip_details.get(
                "IpAddressV4",
                remote_ip_details.get("IpAddressV6"),
            ),
            "api_call_remote_country": remote_country.get("CountryName"),
            "api_call_remote_city": remote_city.get("CityName"),
            "api_call_remote_org": remote_org.get("Org"),
            "api_call_remote_asn": remote_org.get("Asn"),
            "api_call_remote_asn_org": remote_org.get("AsnOrg"),
            "api_call_remote_isp": remote_org.get("Isp"),
            "api_call_remote_lat": remote_geo.get("Lat"),
            "api_call_remote_lon": remote_geo.get("Lon"),
            "api_call_remote_account_id": remote_account_details.get("AccountId"),
            "api_call_remote_account_affiliated": remote_account_details.get(
                "Affiliated",
            ),
        }

        # Handle nested resource information
        resource = f.get("Resource", {})
        item["resource_type"] = resource.get("ResourceType")
        item["resource_id"] = None
        item["eks_cluster_arn"] = None
        item["ecs_cluster_arn"] = None
        item["access_key_id"] = None
        item["principal_user_id"] = None
        item["principal_role_id"] = None

        # Extract resource ID based on resource type
        if item["resource_type"] == "Instance":
            details = resource.get("InstanceDetails", {})
            item["resource_id"] = details.get("InstanceId")
        elif item["resource_type"] == "S3Bucket":
            buckets = resource.get("S3BucketDetails") or []
            if buckets:
                item["resource_id"] = buckets[0].get("Name")
        elif item["resource_type"] == "EKSCluster":
            # EKS/Kubernetes findings target a cluster. AWSEKSCluster.id is the
            # cluster ARN, so match on the Arn from EksClusterDetails.
            details = resource.get("EksClusterDetails", {})
            item["eks_cluster_arn"] = details.get("Arn")
        elif item["resource_type"] == "ECSCluster":
            # Runtime Monitoring findings on ECS target a cluster. AWSECSCluster.id
            # is the cluster ARN.
            details = resource.get("EcsClusterDetails", {})
            item["ecs_cluster_arn"] = details.get("Arn")
        elif item["resource_type"] == "AccessKey":
            details = resource.get("AccessKeyDetails", {})
            item["access_key_id"] = details.get("AccessKeyId")
            item["principal_user_id"], item["principal_role_id"] = _principal_ids(
                details.get("UserType"), details.get("PrincipalId")
            )

        sequence = (service.get("Detection") or {}).get("Sequence")
        if sequence:
            item.update(_attack_sequence_fields(sequence))
        else:
            item["sequence_tactics"] = None
            item["sequence_techniques"] = None
            item["_instance_ids"] = (
                [item["resource_id"]]
                if item["resource_type"] == "Instance" and item["resource_id"]
                else []
            )
            item["_s3_bucket_names"] = (
                [item["resource_id"]]
                if item["resource_type"] == "S3Bucket" and item["resource_id"]
                else []
            )
            item["_eks_cluster_arns"] = _as_list(item["eks_cluster_arn"])
            item["_access_key_ids"] = _as_list(item["access_key_id"])
            item["_principal_user_ids"] = _as_list(item["principal_user_id"])
            item["_principal_role_ids"] = _as_list(item["principal_role_id"])

        transformed.append(item)

    return transformed


def transform_detectors(
    detectors: list[dict[str, Any]],
    aws_account_id: str,
) -> list[dict[str, Any]]:
    """Transform GuardDuty detector metadata into schema format."""
    transformed: list[dict[str, Any]] = []
    for detector in detectors:
        transformed.append(
            {
                "id": detector["id"],
                "status": detector.get("status"),
                "findingpublishingfrequency": detector.get(
                    "findingpublishingfrequency",
                ),
                "service_role": detector.get("service_role"),
                "createdat": detector.get("createdat"),
                "updatedat": detector.get("updatedat"),
                "accountid": aws_account_id,
            },
        )

    return transformed


@timeit
def load_guardduty_findings(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    """
    Load GuardDuty findings information into the graph.
    """
    logger.info(
        f"Loading {len(data)} GuardDuty findings for region {region} into graph."
    )

    load(
        neo4j_session,
        GuardDutyFindingSchema(),
        data,
        lastupdated=update_tag,
        Region=region,
        AWS_ID=aws_account_id,
    )


@timeit
def load_guardduty_detectors(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    """Load GuardDuty detector information into the graph."""
    logger.info(
        f"Loading {len(data)} GuardDuty detectors for region {region} into graph.",
    )

    load(
        neo4j_session,
        GuardDutyDetectorSchema(),
        data,
        lastupdated=update_tag,
        Region=region,
        AWS_ID=aws_account_id,
    )


@timeit
def sync_detectors(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> list[str]:
    """
    Sync GuardDuty detectors for a specific region.

    :param neo4j_session: Neo4j session
    :param boto3_session: Boto3 session
    :param region: AWS region
    :param aws_account_id: AWS account ID
    :param update_tag: Update tag for tracking sync time
    :return: List of detector IDs found in the region
    """
    logger.info(f"Syncing GuardDuty detectors for {region} in account {aws_account_id}")

    # Get all detectors in the region
    detector_ids = get_detectors(boto3_session, region)

    if not detector_ids:
        logger.info(f"No GuardDuty detectors found in region {region}")
        return []

    # Get detector details and load into graph
    detectors = get_detector_details(boto3_session, region, detector_ids)
    transformed_detectors = transform_detectors(detectors, aws_account_id)

    load_guardduty_detectors(
        neo4j_session,
        transformed_detectors,
        region,
        aws_account_id,
        update_tag,
    )

    return detector_ids


@timeit
def sync_findings(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    region: str,
    detector_ids: list[str],
    aws_account_id: str,
    update_tag: int,
    severity_threshold: str | None = None,
) -> None:
    """
    Sync GuardDuty findings for a list of detectors in a specific region.

    :param neo4j_session: Neo4j session
    :param boto3_session: Boto3 session
    :param region: AWS region
    :param detector_ids: List of detector IDs to fetch findings from
    :param aws_account_id: AWS account ID
    :param update_tag: Update tag for tracking sync time
    :param severity_threshold: Optional severity threshold filter (LOW, MEDIUM, HIGH, CRITICAL)
    """
    logger.info(
        f"Syncing GuardDuty findings for {len(detector_ids)} detector(s) in {region}"
    )

    # Get findings for all detectors in this region
    all_findings = []
    for detector_id in detector_ids:
        findings = get_findings(boto3_session, region, detector_id, severity_threshold)
        all_findings.extend(findings)

    # Transform and load findings into graph
    transformed_findings = transform_findings(all_findings)

    load_guardduty_findings(
        neo4j_session,
        transformed_findings,
        region,
        aws_account_id,
        update_tag,
    )


@timeit
def cleanup_guardduty(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    """
    Run GuardDuty cleanup job.
    """
    logger.debug("Running GuardDuty cleanup job.")
    cleanup_jobs = [
        GraphJob.from_node_schema(GuardDutyDetectorSchema(), common_job_parameters),
        GraphJob.from_node_schema(GuardDutyFindingSchema(), common_job_parameters),
    ]
    for cleanup_job in cleanup_jobs:
        cleanup_job.run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    """
    Sync GuardDuty detectors and findings for all regions.
    Severity threshold filter is obtained from common_job_parameters.
    """
    # Get severity threshold from common job parameters
    severity_threshold = common_job_parameters.get("aws_guardduty_severity_threshold")

    for region in regions:
        logger.info(
            f"Syncing GuardDuty for {region} in account {current_aws_account_id}"
        )

        # Sync detectors for this region
        detector_ids = sync_detectors(
            neo4j_session,
            boto3_session,
            region,
            current_aws_account_id,
            update_tag,
        )

        if not detector_ids:
            logger.info(f"No GuardDuty detectors found in region {region}, skipping.")
            continue

        # Sync findings for all detectors in this region
        sync_findings(
            neo4j_session,
            boto3_session,
            region,
            detector_ids,
            current_aws_account_id,
            update_tag,
            severity_threshold,
        )

    # Cleanup and metadata update (outside region loop)
    cleanup_guardduty(neo4j_session, common_job_parameters)

    merge_module_sync_metadata(
        neo4j_session,
        group_type="AWSAccount",
        group_id=current_aws_account_id,
        synced_type="AWSGuardDutyDetector",
        update_tag=update_tag,
        stat_handler=stat_handler,
    )
    merge_module_sync_metadata(
        neo4j_session,
        group_type="AWSAccount",
        group_id=current_aws_account_id,
        synced_type="AWSGuardDutyFinding",
        update_tag=update_tag,
        stat_handler=stat_handler,
    )
