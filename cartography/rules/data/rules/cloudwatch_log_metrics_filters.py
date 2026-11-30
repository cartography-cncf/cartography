"""CloudWatch metric filter coverage on CloudTrail destination log groups."""

from cartography.models.aws.cloudwatch.filter_coverage import AUDIT_EVENTS
from cartography.models.aws.cloudwatch.filter_coverage import event_key
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule


def _coverage_gap(family: str) -> str:
    required = [event_key(family, event) for event in AUDIT_EVENTS[family]]
    return f"""
    MATCH (a:AWSAccount {{inscope:true}})
    WHERE NOT EXISTS {{
        MATCH (a)-[:RESOURCE]->(trail:AWSCloudTrailTrail)
        MATCH (group:AWSCloudWatchLogGroup)
        WHERE ((trail)-[:SENDS_LOGS_TO_CLOUDWATCH]->(group)
           OR trail.cloudwatch_logs_log_group_arn = group.arn)
          AND (group.audit_event_matches IS NULL OR all(event IN {required!r} WHERE event IN group.audit_event_matches))
        RETURN group
    }}
    """


class AwsCloudwatchMetricFilterAuthenticationFailuresOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_authentication_failures_fact = Fact(
    id="aws_cloudwatch_metric_filter_authentication_failures_fact",
    name="Missing metric filter for Console Authentication Failures",
    description="Accounts with no CloudWatch Logs metric filter covering ConsoleLogin events with errorMessage 'Failed authentication'.",
    cypher_query=_coverage_gap("authentication_failures")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("authentication_failures") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_authentication_failures = Rule(
    id="aws_cloudwatch_metric_filter_authentication_failures",
    name="CloudWatch Metric Filter for Console Authentication Failures",
    description="No CloudWatch Logs metric filter matching ConsoleLogin events with errorMessage 'Failed authentication' exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterAuthenticationFailuresOutput,
    facts=(_aws_cloudwatch_metric_filter_authentication_failures_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterCloudtrailChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_cloudtrail_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_cloudtrail_changes_fact",
    name="Missing metric filter for CloudTrail Configuration Changes",
    description="Accounts with no CloudWatch Logs metric filter covering CloudTrail configuration change events (CreateTrail, UpdateTrail, DeleteTrail, StartLogging, StopLogging).",
    cypher_query=_coverage_gap("cloudtrail_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("cloudtrail_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_cloudtrail_changes = Rule(
    id="aws_cloudwatch_metric_filter_cloudtrail_changes",
    name="CloudWatch Metric Filter for CloudTrail Configuration Changes",
    description="No CloudWatch Logs metric filter matching CloudTrail configuration change events (CreateTrail, UpdateTrail, DeleteTrail, StartLogging, StopLogging) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterCloudtrailChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_cloudtrail_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterConfigChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_config_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_config_changes_fact",
    name="Missing metric filter for AWS Config Configuration Changes",
    description="Accounts with no CloudWatch Logs metric filter covering AWS Config configuration change events (StopConfigurationRecorder, DeleteDeliveryChannel, PutDeliveryChannel, PutConfigurationRecorder).",
    cypher_query=_coverage_gap("config_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("config_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_config_changes = Rule(
    id="aws_cloudwatch_metric_filter_config_changes",
    name="CloudWatch Metric Filter for AWS Config Configuration Changes",
    description="No CloudWatch Logs metric filter matching AWS Config configuration change events (StopConfigurationRecorder, DeleteDeliveryChannel, PutDeliveryChannel, PutConfigurationRecorder) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterConfigChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_config_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterIamPolicyChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_iam_policy_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_iam_policy_changes_fact",
    name="Missing metric filter for IAM Policy Changes",
    description="Accounts with no CloudWatch Logs metric filter covering IAM policy change events (CreatePolicy, DeletePolicy, policy version changes, inline policy edits, policy attach/detach).",
    cypher_query=_coverage_gap("iam_policy_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("iam_policy_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_iam_policy_changes = Rule(
    id="aws_cloudwatch_metric_filter_iam_policy_changes",
    name="CloudWatch Metric Filter for IAM Policy Changes",
    description="No CloudWatch Logs metric filter matching IAM policy change events (CreatePolicy, DeletePolicy, policy version changes, inline policy edits, policy attach/detach) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterIamPolicyChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_iam_policy_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterKmsCmkDeletionOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_kms_cmk_deletion_fact = Fact(
    id="aws_cloudwatch_metric_filter_kms_cmk_deletion_fact",
    name="Missing metric filter for KMS CMK Disable or Scheduled Deletion",
    description="Accounts with no CloudWatch Logs metric filter covering DisableKey and ScheduleKeyDeletion events from kms.amazonaws.com.",
    cypher_query=_coverage_gap("kms_cmk_deletion")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("kms_cmk_deletion") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_kms_cmk_deletion = Rule(
    id="aws_cloudwatch_metric_filter_kms_cmk_deletion",
    name="CloudWatch Metric Filter for KMS CMK Disable or Scheduled Deletion",
    description="No CloudWatch Logs metric filter matching DisableKey and ScheduleKeyDeletion events from kms.amazonaws.com exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterKmsCmkDeletionOutput,
    facts=(_aws_cloudwatch_metric_filter_kms_cmk_deletion_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterNetworkAclChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_network_acl_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_network_acl_changes_fact",
    name="Missing metric filter for Network ACL Changes",
    description="Accounts with no CloudWatch Logs metric filter covering Network ACL (NACL) change events (CreateNetworkAcl, CreateNetworkAclEntry, DeleteNetworkAcl, DeleteNetworkAclEntry, ReplaceNetworkAclEntry, ReplaceNetworkAclAssociation).",
    cypher_query=_coverage_gap("network_acl_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("network_acl_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_network_acl_changes = Rule(
    id="aws_cloudwatch_metric_filter_network_acl_changes",
    name="CloudWatch Metric Filter for Network ACL Changes",
    description="No CloudWatch Logs metric filter matching Network ACL (NACL) change events (CreateNetworkAcl, CreateNetworkAclEntry, DeleteNetworkAcl, DeleteNetworkAclEntry, ReplaceNetworkAclEntry, ReplaceNetworkAclAssociation) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterNetworkAclChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_network_acl_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterNetworkGatewayChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_network_gateway_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_network_gateway_changes_fact",
    name="Missing metric filter for Network Gateway Changes",
    description="Accounts with no CloudWatch Logs metric filter covering network gateway change events (CreateCustomerGateway, DeleteCustomerGateway, AttachInternetGateway, CreateInternetGateway, DeleteInternetGateway, DetachInternetGateway).",
    cypher_query=_coverage_gap("network_gateway_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("network_gateway_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_network_gateway_changes = Rule(
    id="aws_cloudwatch_metric_filter_network_gateway_changes",
    name="CloudWatch Metric Filter for Network Gateway Changes",
    description="No CloudWatch Logs metric filter matching network gateway change events (CreateCustomerGateway, DeleteCustomerGateway, AttachInternetGateway, CreateInternetGateway, DeleteInternetGateway, DetachInternetGateway) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterNetworkGatewayChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_network_gateway_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterOrganizationsChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_organizations_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_organizations_changes_fact",
    name="Missing metric filter for AWS Organizations Changes",
    description="Accounts with no CloudWatch Logs metric filter covering AWS Organizations change events (eventSource organizations.amazonaws.com; CreateAccount, MoveAccount, UpdateOrganizationalUnit and similar).",
    cypher_query=_coverage_gap("organizations_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("organizations_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_organizations_changes = Rule(
    id="aws_cloudwatch_metric_filter_organizations_changes",
    name="CloudWatch Metric Filter for AWS Organizations Changes",
    description="No CloudWatch Logs metric filter matching AWS Organizations change events (eventSource organizations.amazonaws.com; CreateAccount, MoveAccount, UpdateOrganizationalUnit and similar) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterOrganizationsChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_organizations_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterRootUsageOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_root_usage_fact = Fact(
    id="aws_cloudwatch_metric_filter_root_usage_fact",
    name="Missing metric filter for Root Account Usage",
    description="Accounts with no CloudWatch Logs metric filter covering root account activity (userIdentity.type = 'Root', invokedBy NOT EXISTS, eventType != 'AwsServiceEvent').",
    cypher_query=_coverage_gap("root_usage")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("root_usage") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_root_usage = Rule(
    id="aws_cloudwatch_metric_filter_root_usage",
    name="CloudWatch Metric Filter for Root Account Usage",
    description="No CloudWatch Logs metric filter matching root account activity (userIdentity.type = 'Root', invokedBy NOT EXISTS, eventType != 'AwsServiceEvent') exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterRootUsageOutput,
    facts=(_aws_cloudwatch_metric_filter_root_usage_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterRouteTableChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_route_table_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_route_table_changes_fact",
    name="Missing metric filter for Route Table Changes",
    description="Accounts with no CloudWatch Logs metric filter covering route table change events (CreateRoute, CreateRouteTable, ReplaceRoute, ReplaceRouteTableAssociation, DeleteRoute, DeleteRouteTable).",
    cypher_query=_coverage_gap("route_table_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("route_table_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_route_table_changes = Rule(
    id="aws_cloudwatch_metric_filter_route_table_changes",
    name="CloudWatch Metric Filter for Route Table Changes",
    description="No CloudWatch Logs metric filter matching route table change events (CreateRoute, CreateRouteTable, ReplaceRoute, ReplaceRouteTableAssociation, DeleteRoute, DeleteRouteTable) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterRouteTableChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_route_table_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterS3BucketPolicyChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_s3_bucket_policy_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_s3_bucket_policy_changes_fact",
    name="Missing metric filter for S3 Bucket Policy Changes",
    description="Accounts with no CloudWatch Logs metric filter covering S3 bucket policy/configuration change events (PutBucketPolicy, DeleteBucketPolicy, PutBucketAcl, PutBucketCors, PutBucketLifecycle, PutBucketReplication and similar Put/Delete bucket-configuration operations).",
    cypher_query=_coverage_gap("s3_bucket_policy_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("s3_bucket_policy_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_s3_bucket_policy_changes = Rule(
    id="aws_cloudwatch_metric_filter_s3_bucket_policy_changes",
    name="CloudWatch Metric Filter for S3 Bucket Policy Changes",
    description="No CloudWatch Logs metric filter matching S3 bucket policy/configuration change events (PutBucketPolicy, DeleteBucketPolicy, PutBucketAcl, PutBucketCors, PutBucketLifecycle, PutBucketReplication and similar Put/Delete bucket-configuration operations) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterS3BucketPolicyChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_s3_bucket_policy_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterSecurityGroupChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_security_group_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_security_group_changes_fact",
    name="Missing metric filter for Security Group Changes",
    description="Accounts with no CloudWatch Logs metric filter covering security group change events (AuthorizeSecurityGroupIngress/Egress, RevokeSecurityGroupIngress/Egress, CreateSecurityGroup, DeleteSecurityGroup).",
    cypher_query=_coverage_gap("security_group_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("security_group_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_security_group_changes = Rule(
    id="aws_cloudwatch_metric_filter_security_group_changes",
    name="CloudWatch Metric Filter for Security Group Changes",
    description="No CloudWatch Logs metric filter matching security group change events (AuthorizeSecurityGroupIngress/Egress, RevokeSecurityGroupIngress/Egress, CreateSecurityGroup, DeleteSecurityGroup) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterSecurityGroupChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_security_group_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterSignInWithoutMfaOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_sign_in_without_mfa_fact = Fact(
    id="aws_cloudwatch_metric_filter_sign_in_without_mfa_fact",
    name="Missing metric filter for Console Sign-in Without MFA",
    description="Accounts with no CloudWatch Logs metric filter covering ConsoleLogin events where additionalEventData.MFAUsed != 'Yes'.",
    cypher_query=_coverage_gap("sign_in_without_mfa")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("sign_in_without_mfa") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_sign_in_without_mfa = Rule(
    id="aws_cloudwatch_metric_filter_sign_in_without_mfa",
    name="CloudWatch Metric Filter for Console Sign-in Without MFA",
    description="No CloudWatch Logs metric filter matching ConsoleLogin events where additionalEventData.MFAUsed != 'Yes' exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterSignInWithoutMfaOutput,
    facts=(_aws_cloudwatch_metric_filter_sign_in_without_mfa_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterUnauthorizedApiCallsOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_unauthorized_api_calls_fact = Fact(
    id="aws_cloudwatch_metric_filter_unauthorized_api_calls_fact",
    name="Missing metric filter for Unauthorized API Calls",
    description="Accounts with no CloudWatch Logs metric filter covering unauthorized API errors (errorCode '*UnauthorizedOperation' or 'AccessDenied*').",
    cypher_query=_coverage_gap("unauthorized_api_calls")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("unauthorized_api_calls") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_unauthorized_api_calls = Rule(
    id="aws_cloudwatch_metric_filter_unauthorized_api_calls",
    name="CloudWatch Metric Filter for Unauthorized API Calls",
    description="No CloudWatch Logs metric filter matching unauthorized API errors (errorCode '*UnauthorizedOperation' or 'AccessDenied*') exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterUnauthorizedApiCallsOutput,
    facts=(_aws_cloudwatch_metric_filter_unauthorized_api_calls_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)


class AwsCloudwatchMetricFilterVpcChangesOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_cloudwatch_metric_filter_vpc_changes_fact = Fact(
    id="aws_cloudwatch_metric_filter_vpc_changes_fact",
    name="Missing metric filter for VPC Changes",
    description="Accounts with no CloudWatch Logs metric filter covering VPC change events (CreateVpc, DeleteVpc, ModifyVpcAttribute and VPC peering create/accept/reject/delete operations).",
    cypher_query=_coverage_gap("vpc_changes")
    + "RETURN a.id AS account_id, a.name AS account",
    cypher_visual_query=_coverage_gap("vpc_changes") + "RETURN a",
    cypher_count_query="""
    MATCH (a:AWSAccount {inscope:true}) RETURN COUNT(a) AS count
    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_cloudwatch_metric_filter_vpc_changes = Rule(
    id="aws_cloudwatch_metric_filter_vpc_changes",
    name="CloudWatch Metric Filter for VPC Changes",
    description="No CloudWatch Logs metric filter matching VPC change events (CreateVpc, DeleteVpc, ModifyVpcAttribute and VPC peering create/accept/reject/delete operations) exists in the account. Coverage requires the representative audit events on one CloudTrail destination log group. Supports JSON string comparisons and Boolean combinations. Unsupported filter syntax and alarm wiring require separate verification.",
    output_model=AwsCloudwatchMetricFilterVpcChangesOutput,
    facts=(_aws_cloudwatch_metric_filter_vpc_changes_fact,),
    tags=("monitoring", "cloudwatch", "cis", "cspm", "best-effort"),
    version="0.1.0",
)
