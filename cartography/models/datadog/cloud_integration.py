from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class DatadogIntegrationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogOrganization)-[:RESOURCE]->(:DatadogAWSIntegration|DatadogGCPIntegration|DatadogAzureIntegration)
class DatadogIntegrationToOrganizationRel(CartographyRelSchema):
    """The organization contains the cloud integration."""

    target_node_label: str = "DatadogOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
class DatadogAWSIntegrationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped AWS integration ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="AWS integration ID returned by Datadog.",
    )
    aws_account_id: PropertyRef = PropertyRef(
        "aws_account_id",
        extra_index=True,
        description="ID of the AWS account that Datadog reads.",
    )
    aws_partition: PropertyRef = PropertyRef(
        "aws_partition",
        description="AWS partition of the account, for example `aws` or `aws-us-gov`.",
    )
    auth_type: PropertyRef = PropertyRef(
        "auth_type",
        description=(
            "How Datadog authenticates: `role` for IAM role delegation or "
            "`access_key` for a long-lived IAM access key."
        ),
    )
    role_name: PropertyRef = PropertyRef(
        "role_name",
        description="Name of the IAM role that Datadog assumes, for role delegation.",
    )
    role_arn: PropertyRef = PropertyRef(
        "role_arn",
        extra_index=True,
        description="ARN of the IAM role that Datadog assumes, built from the partition, account, and role name.",
    )
    access_key_id: PropertyRef = PropertyRef(
        "access_key_id",
        extra_index=True,
        description="ID of the IAM access key that Datadog uses, for access key authentication.",
    )
    extended_resource_collection_enabled: PropertyRef = PropertyRef(
        "extended_resource_collection_enabled",
        description="Configured AWS extended resource collection.",
    )
    cspm_enabled: PropertyRef = PropertyRef(
        "cspm_enabled",
        description="Configured AWS Cloud Security Posture Management collection.",
    )
    regions_include_all: PropertyRef = PropertyRef(
        "regions_include_all",
        description="Whether the AWS integration is configured to include all regions.",
    )
    regions_include_only: PropertyRef = PropertyRef(
        "regions_include_only",
        description="Explicit allowlist of AWS regions in the integration configuration.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogAWSIntegration)-[:ASSUMES_ROLE]->(:AWSPrincipal)
class DatadogAWSIntegrationToAWSPrincipalRel(CartographyRelSchema):
    """Datadog assumes the IAM role to read the AWS account."""

    target_node_label: str = "AWSPrincipal"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("role_arn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ASSUMES_ROLE"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
# (:DatadogAWSIntegration)-[:USES_ACCESS_KEY]->(:AWSAccountAccessKey)
class DatadogAWSIntegrationToAccessKeyRel(CartographyRelSchema):
    """Datadog authenticates to the AWS account with the IAM access key."""

    target_node_label: str = "AWSAccountAccessKey"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"accesskeyid": PropertyRef("access_key_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "USES_ACCESS_KEY"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
# (:DatadogAWSIntegration)-[:IN_ACCOUNT]->(:AWSAccount)
class DatadogAWSIntegrationToAWSAccountRel(CartographyRelSchema):
    """The integration reads the AWS account."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("aws_account_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IN_ACCOUNT"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
class DatadogAWSIntegrationSchema(CartographyNodeSchema):
    """A Datadog AWS integration, read from `GET /api/v2/integration/aws/accounts`.

    Cartography links the integration to the IAM role that Datadog assumes,
    or to the access key it uses, when the AWS module has synced them. It
    never stores the role's external ID or any secret.
    """

    label: str = "DatadogAWSIntegration"
    properties: DatadogAWSIntegrationNodeProperties = (
        DatadogAWSIntegrationNodeProperties()
    )
    sub_resource_relationship: DatadogIntegrationToOrganizationRel = (
        DatadogIntegrationToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DatadogAWSIntegrationToAWSPrincipalRel(),
            DatadogAWSIntegrationToAccessKeyRel(),
            DatadogAWSIntegrationToAWSAccountRel(),
        ],
    )


@dataclass(frozen=True)
class DatadogGCPIntegrationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped Google Cloud integration ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="Google Cloud integration ID returned by Datadog.",
    )
    client_email: PropertyRef = PropertyRef(
        "client_email",
        extra_index=True,
        description="Email of the Google Cloud service account that Datadog impersonates.",
    )
    is_cspm_enabled: PropertyRef = PropertyRef(
        "is_cspm_enabled",
        description="Whether Cloud Security collection is configured for the integration.",
    )
    resource_collection_enabled: PropertyRef = PropertyRef(
        "resource_collection_enabled",
        description="Configured project-level Google Cloud resource collection.",
    )
    is_org_folder_resource_collection_enabled: PropertyRef = PropertyRef(
        "is_org_folder_resource_collection_enabled",
        description="Configured Google Cloud organization- and folder-level resource collection.",
    )
    is_security_command_center_enabled: PropertyRef = PropertyRef(
        "is_security_command_center_enabled",
        description="Configured attempt to collect Security Command Center findings.",
    )
    accessible_project_ids: PropertyRef = PropertyRef(
        "accessible_project_ids",
        description="Project IDs reported as accessible to the service account; not proof of collection.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogGCPIntegration)-[:IMPERSONATES]->(:GCPServiceAccount)
class DatadogGCPIntegrationToServiceAccountRel(CartographyRelSchema):
    """Datadog impersonates the Google Cloud service account."""

    target_node_label: str = "GCPServiceAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"email": PropertyRef("client_email")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IMPERSONATES"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
class DatadogGCPIntegrationSchema(CartographyNodeSchema):
    """A Datadog Google Cloud integration, read from `GET /api/v2/integration/gcp/accounts`.

    Datadog impersonates the integration's service account through Google
    Cloud STS. Cartography links the integration to that service account when
    the GCP module has synced it.
    """

    label: str = "DatadogGCPIntegration"
    properties: DatadogGCPIntegrationNodeProperties = (
        DatadogGCPIntegrationNodeProperties()
    )
    sub_resource_relationship: DatadogIntegrationToOrganizationRel = (
        DatadogIntegrationToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [DatadogGCPIntegrationToServiceAccountRel()],
    )


@dataclass(frozen=True)
class DatadogAzureIntegrationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped Azure integration ID, built from the tenant and client IDs.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description=(
            "Azure integration identifier of the form `<tenant_id>/<client_id>`. "
            "Datadog doesn't assign Azure integrations an ID."
        ),
    )
    tenant_id: PropertyRef = PropertyRef(
        "tenant_id",
        extra_index=True,
        description="Microsoft Entra tenant ID of the app registration.",
    )
    client_id: PropertyRef = PropertyRef(
        "client_id",
        extra_index=True,
        description="Application (client) ID of the app registration that Datadog uses.",
    )
    secretless_auth_enabled: PropertyRef = PropertyRef(
        "secretless_auth_enabled",
        description=(
            "Whether Datadog authenticates with workload identity federation "
            "instead of a client secret."
        ),
    )
    cspm_enabled: PropertyRef = PropertyRef(
        "cspm_enabled",
        description="Whether Cloud Security collection is configured for the integration.",
    )
    resource_collection_enabled: PropertyRef = PropertyRef(
        "resource_collection_enabled",
        description="Configured Azure resource collection.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogAzureIntegrationToServicePrincipalRel(CartographyRelSchema):
    """Datadog authenticates as the service principal in the configured tenant."""

    target_node_label: str = "EntraServicePrincipal"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("principal_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "AUTHENTICATES_AS"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
# (:DatadogAzureIntegration)-[:IN_TENANT]->(:AzureTenant)
class DatadogAzureIntegrationToTenantRel(CartographyRelSchema):
    """The integration reads the Azure tenant."""

    target_node_label: str = "AzureTenant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("tenant_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "IN_TENANT"
    properties: DatadogIntegrationRelProperties = DatadogIntegrationRelProperties()


@dataclass(frozen=True)
class DatadogAzureIntegrationSchema(CartographyNodeSchema):
    """A Datadog Azure integration, read from `GET /api/v1/integration/azure`.

    Cartography links the integration to its tenant and a uniquely matching
    Entra service principal in that tenant when the Microsoft modules have
    synced them. Cartography never stores the client secret.
    """

    label: str = "DatadogAzureIntegration"
    properties: DatadogAzureIntegrationNodeProperties = (
        DatadogAzureIntegrationNodeProperties()
    )
    sub_resource_relationship: DatadogIntegrationToOrganizationRel = (
        DatadogIntegrationToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DatadogAzureIntegrationToServicePrincipalRel(),
            DatadogAzureIntegrationToTenantRel(),
        ],
    )
