import logging
from typing import Any
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from google.auth.credentials import Credentials as GoogleCredentials

logger = logging.getLogger(__name__)


def _resolve_microsoft_credentials_config(
    *,
    microsoft_tenant_id: str | None,
    microsoft_client_id: str | None,
    microsoft_client_secret: str | None,
    entra_tenant_id: str | None,
    entra_client_id: str | None,
    entra_client_secret: str | None,
) -> tuple[str | None, str | None, str | None]:
    microsoft_values = (
        microsoft_tenant_id,
        microsoft_client_id,
        microsoft_client_secret,
    )
    entra_values = (entra_tenant_id, entra_client_id, entra_client_secret)

    has_microsoft_values = any(value is not None for value in microsoft_values)
    has_entra_values = any(value is not None for value in entra_values)
    if has_microsoft_values and has_entra_values:
        raise ValueError(
            "Cannot mix Microsoft credential config fields "
            "(`microsoft_tenant_id`, `microsoft_client_id`, "
            "`microsoft_client_secret`) with deprecated Entra credential "
            "config fields (`entra_tenant_id`, `entra_client_id`, "
            "`entra_client_secret`). Use the Microsoft fields instead.",
        )

    if has_entra_values:
        logger.warning(
            "DEPRECATED: `entra_tenant_id`/`entra_client_id`/"
            "`entra_client_secret` will be removed in Cartography v1.0.0; "
            "use `microsoft_tenant_id`/`microsoft_client_id`/"
            "`microsoft_client_secret` instead.",
        )
        return entra_values

    return microsoft_values


def _resolve_report_source_config(
    *,
    module: str,
    source: str | None,
    local_path: str | None,
    s3_bucket: str | None,
    s3_prefix: str | None,
    warn_on_legacy: bool = True,
) -> str | None:
    from cartography.intel.common.report_source import LegacyReportSourceNames
    from cartography.intel.common.report_source import (
        resolve_report_source_with_legacy_fields,
    )

    return resolve_report_source_with_legacy_fields(
        source=source,
        local_path=local_path,
        s3_bucket=s3_bucket,
        s3_prefix=s3_prefix,
        names=LegacyReportSourceNames.for_config(module),
        warn_on_legacy=warn_on_legacy,
    )


class Config:
    """
    A common interface for cartography configuration.

    All fields defined on this class must be present on a configuration object. Fields documented as required must
    contain valid values. Fields documented as optional may contain None, in which case cartography will choose a
    sensible default value for that piece of configuration.

    :type neo4j_uri: string
    :param neo4j_uri: URI for a Neo4j graph database service. Required.
    :type neo4j_user: string
    :param neo4j_user: User name for a Neo4j graph database service. Optional.
    :type neo4j_password: string
    :param neo4j_password: Password for a Neo4j graph database service. Optional.
    :type neo4j_max_connection_lifetime: int
    :param neo4j_max_connection_lifetime: Time in seconds for Neo4j driver to consider a TCP connection alive.
        See https://neo4j.com/docs/driver-manual/1.7/client-applications/. Optional.
    :type neo4j_liveness_check_timeout: int
    :param neo4j_liveness_check_timeout: Time in seconds that a connection can be idle before the driver performs a
        liveness check (RESET ping) before reusing it. Helps prevent SessionExpired or ConnectionResetError on
        Aura/clustered Neo4j instances that close idle connections server-side. Maps to the neo4j driver's
        ``liveness_check_timeout`` parameter. Optional.
    :type neo4j_connection_timeout: int
    :param neo4j_connection_timeout: Time in seconds for Neo4j driver connection establishment attempts. Optional.
    :type neo4j_keep_alive: bool
    :param neo4j_keep_alive: Whether to enable TCP keepalive on Neo4j driver sockets. Optional.
    :type neo4j_max_transaction_retry_time: int
    :param neo4j_max_transaction_retry_time: Maximum time in seconds the Neo4j driver may spend retrying
        managed transactions. Optional.
    :type neo4j_max_connection_pool_size: int
    :param neo4j_max_connection_pool_size: Maximum number of connections in the Neo4j driver's connection pool.
        Optional.
    :type neo4j_connection_acquisition_timeout: int
    :param neo4j_connection_acquisition_timeout: Maximum time in seconds to wait for a Neo4j pooled connection.
        Optional.
    :type neo4j_database: string
    :param neo4j_database: The name of the database in Neo4j to connect to. If not specified, uses your Neo4j database
    settings to infer which database is set to default.
    See https://neo4j.com/docs/api/python-driver/5.26/api.html#database. Optional.
    :type selected_modules: str
    :param selected_modules: Comma-separated list of cartography top-level modules to sync. Optional.
    :type update_tag: int
    :param update_tag: Update tag for a cartography sync run. Optional.
    :type aws_sync_all_profiles: bool
    :param aws_sync_all_profiles: If True, AWS sync will run for all non-default profiles in the AWS_CONFIG_FILE. If
        False (default), AWS sync will run using the default credentials only. Optional.
    :type aws_regions: str
    :param aws_regions: Comma-separated list of AWS regions to sync. Optional.
    :type aws_organization_account_ids: str
    :param aws_organization_account_ids: Comma-separated list of AWS account IDs to use for AWS Organizations
        hierarchy sync. Optional.
    :type aws_best_effort_mode: bool
    :param aws_best_effort_mode: If True, AWS sync will not raise any exceptions, just log. If False (default),
        exceptions will be raised.
    :type aws_cloudtrail_management_events_lookback_hours: int
    :param aws_cloudtrail_management_events_lookback_hours: Number of hours back to retrieve CloudTrail management events from. Optional.
    :type azure_sync_all_subscriptions: bool
    :param azure_sync_all_subscriptions: If True, Azure sync will run for all profiles in azureProfile.json. If
        False (default), Azure sync will run using current user session via CLI credentials. Optional.
    :type azure_sp_auth: bool
    :param azure_sp_auth: If True, Azure sync will run using Service Principal Authentication. If
        False (default), Azure sync will run using current user session via CLI credentials. Optional.
    :type azure_tenant_id: str
    :param azure_tenant_id: Tenant Id for connecting in a Service Principal Authentication approach. Optional.
    :type azure_client_id: str
    :param azure_client_id: Client Id for connecting in a Service Principal Authentication approach. Optional.
    :type azure_client_secret: str
    :param azure_client_secret: Client Secret for connecting in a Service Principal Authentication approach. Optional.
    :type azure_subscription_id: str | None
    :param azure_subscription_id: The Azure Subscription ID to sync.
    :type azure_access_token: str | None
    :param azure_access_token: A pre-issued Azure Resource Manager access token, such as a signed-in
        user's delegated token. When set, Azure sync uses it instead of CLI or Service Principal
        authentication. Optional.
    :type microsoft_tenant_id: str
    :param microsoft_tenant_id: Tenant Id for connecting to Microsoft Graph via Service Principal Authentication. Optional.
    :type microsoft_client_id: str
    :param microsoft_client_id: Client Id for connecting to Microsoft Graph via Service Principal Authentication. Optional.
    :type microsoft_client_secret: str
    :param microsoft_client_secret: Client Secret for connecting to Microsoft Graph via Service Principal Authentication. Optional.
    :type microsoft_delegated_auth: bool
    :param microsoft_delegated_auth: If True, use the current Azure CLI user for a best-effort Entra-only sync. Optional.
    :type microsoft_access_token: str | None
    :param microsoft_access_token: A pre-issued Microsoft Graph access token, such as a signed-in
        user's delegated token. Implies microsoft_delegated_auth. Optional.
    :type microsoft_requested_syncs: str
    :param microsoft_requested_syncs: Comma-separated list of Microsoft resources to sync. Optional.
    :type entra_tenant_id: str
    :param entra_tenant_id: DEPRECATED compatibility alias for microsoft_tenant_id. Optional.
    :type entra_client_id: str
    :param entra_client_id: DEPRECATED compatibility alias for microsoft_client_id. Optional.
    :type entra_client_secret: str
    :param entra_client_secret: DEPRECATED compatibility alias for microsoft_client_secret. Optional.
        Entra compatibility fields are resolved only when ``Config`` is constructed;
        assigning to an ``entra_*`` attribute later does not update the canonical
        ``microsoft_*`` attribute used by ingestion.
    :type aws_requested_syncs: str
    :param aws_requested_syncs: Comma-separated list of AWS resources to sync. Optional.
    :type aws_guardduty_severity_threshold: str
    :param aws_guardduty_severity_threshold: GuardDuty severity threshold filter. Only findings at or above this
        severity level will be synced. Valid values: LOW, MEDIUM, HIGH, CRITICAL. Optional.
    :type experimental_aws_inspector_batch: int
    :param experimental_aws_inspector_batch: EXPERIMENTAL: Batch size for AWS Inspector findings sync. Controls how
        many findings are fetched, processed and cleaned up at a time. Default is 1000. Optional.
    :type aws_inspector_ecr_in_use_days: int
    :param aws_inspector_ecr_in_use_days: Sync AWS Inspector findings on an ECR image only when an Amazon ECS
        task or Amazon EKS pod used the image within this many days, at least 2. Findings on other resources are unaffected.
        Default is None, which syncs findings on every image that Inspector reports. Optional.
    :type aws_tagging_api_cleanup_batch: int
    :param aws_tagging_api_cleanup_batch: Batch size for Resource Groups Tagging API cleanup. Controls how many
        AWSTag nodes and TAGGED relationships are deleted per batch. Default is 1000. Optional.
    :type aws_ssm_public_parameter_prefix_allowlist: str
    :param aws_ssm_public_parameter_prefix_allowlist: Comma-separated list of allowlisted public SSM parameter
        prefixes to ingest (for example /aws/service/bottlerocket/). Public SSM parameter ingestion is disabled when
        unset. Optional.
    :type analysis_job_directory: str
    :param analysis_job_directory: Path to a directory tree containing analysis jobs to run. Optional.
    :type oci_sync_all_profiles: bool
    :param oci_sync_all_profiles: whether OCI will sync non-default profiles in OCI_CONFIG_FILE. Optional.
    :type oci_sdk_config: dict[str, Any] | None
    :param oci_sdk_config: An OCI SDK config dict (``tenancy``, ``user``, ``fingerprint``, ``region``,
        ``key_content``, and an optional ``pass_phrase``) to sync instead of reading ``~/.oci/config``.
        Cannot be combined with ``oci_sync_all_profiles``. Optional.
    :type okta_org_id: str
    :param okta_org_id: Okta organization id. Optional.
    :type okta_api_key: str
    :param okta_api_key: Okta API key. Optional.
    :type okta_client_id: str
    :param okta_client_id: Client ID of an Okta OAuth service app. When set with
        ``okta_private_key``, used instead of ``okta_api_key``. Optional.
    :type okta_private_key: str
    :param okta_private_key: Private key of the Okta OAuth service app, as a PEM
        string or a JWK. Optional.
    :type okta_private_key_id: str
    :param okta_private_key_id: Key ID (``kid``) of the service app's public key.
        Not needed when ``okta_private_key`` is a JWK that carries its ``kid``.
        Optional.
    :type okta_scopes: str
    :param okta_scopes: Comma-separated OAuth scopes to request.
        Defaults to every read scope the Okta sync uses. Optional.
    :type okta_dpop_enabled: bool
    :param okta_dpop_enabled: Whether to bind OAuth access tokens with DPoP.
        Defaults to True. Optional.
    :type okta_saml_role_regex: str
    :param okta_saml_role_regex: The regex used to map okta groups to AWS roles. Optional.
    :type github_config: str
    :param github_config: Base64 encoded config object for GitHub ingestion. Optional.
    :type notion_config: str
    :param notion_config: Base64 encoded config object for Notion ingestion. Optional.
    :type github_commit_lookback_days: int
    :param github_commit_lookback_days: Number of days to look back for GitHub commit tracking. Optional.
    :type github_enterprise_server_token_source: str
    :param github_enterprise_server_token_source: Report source locator for GitHub Enterprise Server collector token snapshots. Optional.
    :type digitalocean_token: str
    :param digitalocean_token: DigitalOcean access token. Optional.
    :type permission_relationships_file: str
    :param permission_relationships_file: File path for the resource permission relationships file. Optional.
    :type azure_requested_syncs: str
    :param azure_requested_syncs: Comma-separated list of Azure resources to sync. Optional.
    :type azure_permission_relationships_file: str
    :param azure_permission_relationships_file: File path for the Azure permission relationships file. Optional.
    :type gcp_requested_syncs: str
    :param gcp_requested_syncs: Comma-separated list of GCP resources to sync. Optional.
    :type gcp_permission_relationships_file: str
    :param gcp_permission_relationships_file: File path for the GCP resource permission relationships file. Optional.
    :type gcp_excluded_org_ids: list[str]
    :param gcp_excluded_org_ids: List of GCP organization IDs to exclude from ingestion. Optional.
    :type gcp_excluded_folder_ids: list[str]
    :param gcp_excluded_folder_ids: List of GCP folder IDs to exclude from ingestion (entire subtree is skipped). Optional.
    :type gcp_exclude_org_root_projects: bool
    :param gcp_exclude_org_root_projects: If True, projects attached directly to the organization root are excluded. Defaults to False. Optional.
    :type jamf_base_uri: string
    :param jamf_base_uri: Jamf data provider base URI, e.g. https://example.jamfcloud.com. Optional.
    :type jamf_user: string
    :param jamf_user: User name used to authenticate to the Jamf data provider. Optional.
    :type jamf_password: string
    :param jamf_password: Password used to authenticate to the Jamf data provider. Optional.
    :type harbor_url: string
    :param harbor_url: Base URL of a Harbor instance, e.g. https://harbor.example.com. Optional.
    :type harbor_username: string
    :param harbor_username: Username or robot account name used to authenticate to Harbor. Optional.
    :type harbor_password: string
    :param harbor_password: Password or robot account secret used to authenticate to Harbor. Optional.
    :type harbor_sync_sboms: bool
    :param harbor_sync_sboms: Sync the SBOMs that Harbor generated. Defaults to False. Optional.
    :type oci_registry_url: string
    :param oci_registry_url: Base URL of an OCI Distribution registry, e.g. https://registry.example.com. Optional.
    :type oci_registry_username: string
    :param oci_registry_username: Username used to authenticate to the OCI registry. Optional.
    :type oci_registry_password: string
    :param oci_registry_password: Password or access token used to authenticate to the OCI registry. Optional.
    :type oci_registry_repositories: list[str]
    :param oci_registry_repositories: Repository names to sync instead of listing the registry catalog. Optional.
    :type kandji_base_uri: string
    :param kandji_base_uri: Kandji data provider base URI, e.g. https://company.api.kandji.io. Optional.
    :type kandji_tenant_id: string
    :param kandji_tenant_id: Kandji tenant id. e.g. company Optional.
    :type kandji_token: string
    :param kandji_token: Token used to authenticate to the Kandji data provider. Optional.
    :type miradore_base_uri: string
    :param miradore_base_uri: Miradore base URI, e.g. https://online.miradore.com. Optional.
    :type miradore_site_name: string
    :param miradore_site_name: Miradore site name, which identifies the tenant. Optional.
    :type miradore_api_key: string
    :param miradore_api_key: Authentication key used to authenticate to the Miradore API. Optional.
    :type huntress_base_uri: string
    :param huntress_base_uri: Huntress API base URI, e.g. https://api.huntress.io. Optional.
    :type huntress_api_key: string
    :param huntress_api_key: Huntress account API key, used as the basic auth user. Optional.
    :type huntress_api_secret: string
    :param huntress_api_secret: Huntress API secret key, used as the basic auth password. Optional.
    :type statsd_enabled: bool
    :param statsd_enabled: Whether to collect statsd metrics such as sync execution times. Optional.
    :type statsd_host: str
    :param statsd_host: If statsd_enabled is True, send metrics to this host. Optional.
    :type: statsd_port: int
    :param statsd_port: If statsd_enabled is True, send metrics to this port on statsd_host. Optional.
    :type: k8s_kubeconfig: str
    :param k8s_kubeconfig: Path to kubeconfig file for kubernetes cluster(s). Optional
    :type: managed_kubernetes: str
    :param managed_kubernetes: Type of managed Kubernetes service ("eks" or "gke"). Optional.
    :type gke_clusters: list[str]
    :param gke_clusters: GKE cluster resource names to ingest with Google ADC instead of a kubeconfig. Optional.
    :type gke_endpoint: str
    :param gke_endpoint: GKE control plane endpoint for `gke_clusters`: "dns", "private", or "public". Optional.
    :type gke_impersonate_service_account: str
    :param gke_impersonate_service_account: Google service account to impersonate for GKE API and Kubernetes reads. Optional.
    :type gke_credentials: google.auth.credentials.Credentials
    :param gke_credentials: Google credentials for GKE API and Kubernetes reads, used instead of Application Default Credentials. Programmatic use only (no CLI flag); combined with `gke_impersonate_service_account` when both are set. Optional.
    :type: pagerduty_api_key: str
    :param pagerduty_api_key: API authentication key for pagerduty. Optional.
    :type: pagerduty_request_timeout: int
    :param pagerduty_request_timeout: Seconds to timeout for pagerduty session requests. Optional
    :type opsgenie_api_key: str
    :param opsgenie_api_key: API authentication key for Opsgenie. Optional.
    :type opsgenie_api_url: str
    :param opsgenie_api_url: Opsgenie API base URL. Optional.
    :type opsgenie_request_timeout: int
    :param opsgenie_request_timeout: Seconds to timeout for Opsgenie API requests. Optional.
    :type: nist_cve_url: str
    :param nist_cve_url: NIST CVE data provider base URI, e.g. https://nvd.nist.gov/feeds/json/cve/1.1. Optional.
    :type: gsuite_auth_method: str
    :param gsuite_auth_method: Auth method (delegated, oauth) used for Google Workspace. Optional.
    :type gsuite_config: str
    :param gsuite_config: Base64 encoded config object or config file path for Google Workspace. Optional.
    :type googleworkspace_auth_method: str
    :param googleworkspace_auth_method: Auth method (delegated, oauth, default) used for Google Workspace. Optional.
    :type googleworkspace_config: str
    :param googleworkspace_config: Base64 encoded config object or config file path for Google Workspace. Optional.
    :type jira_cloud_id: str
    :param jira_cloud_id: Jira Cloud ID, used to scope all resource IDs. Optional.
    :type jira_email: str
    :param jira_email: Email address of the Jira API-token owner. Optional.
    :type jira_api_token: str
    :param jira_api_token: Jira API token. Optional.
    :type jira_site_url: str
    :param jira_site_url: HTTPS site origin for unscoped API tokens. Optional.
    :type lastpass_cid: str
    :param lastpass_cid: Lastpass account ID. Optional.
    :type lastpass_provhash: str
    :param lastpass_provhash: Lastpass API KEY. Optional.
    :type bigfix_username: str
    :param bigfix_username: The username to authenticate to BigFix. Optional.
    :type bigfix_password: str
    :param bigfix_password: The password to authenticate to BigFix. Optional.
    :type bigfix_root_url: str
    :param bigfix_root_url: The API URL to use for BigFix, e.g. "https://example.com:52311". Optional.
    :type bigfix_ca_bundle: str
    :param bigfix_ca_bundle: Path to a PEM file of CA certificates that BigFix's server certificate
        must chain to, for a private CA. Defaults to Requests' CA bundle. Optional.
    :type duo_api_key: str
    :param duo_api_key: The Duo api key. Optional.
    :type duo_api_key: str
    :param duo_api_key: The Duo api secret. Optional.
    :type duo_api_hostname: str
    :param duo_api_hostname: The Duo api hostname, e.g. "api-abc123.duosecurity.com". Optional.
    :type workday_api_url: str
    :param workday_api_url: The Workday API URL. Optional.
    :type workday_api_login: str
    :param workday_api_login: The Workday API login username. Optional.
    :type workday_api_password: str
    :param workday_api_password: The Workday API password. Optional.
    :type gitlab_url: str
    :param gitlab_url: The GitLab instance URL. Defaults to "https://gitlab.com".
    :type gitlab_token: str
    :param gitlab_token: GitLab personal access token for API authentication. Optional.
    :type gitlab_organization_id: int
    :param gitlab_organization_id: GitLab organization (top-level group) ID to sync. Optional.
    :type gitlab_commits_since_days: int
    :param gitlab_commits_since_days: Number of days of commit history to fetch. Defaults to 90.
    :type bitbucket_workspaces: str
    :param bitbucket_workspaces: Comma-separated Bitbucket workspace slugs to sync. Required for the
        bitbucket module to run - Bitbucket has no endpoint to discover workspaces by credential alone.
    :type bitbucket_auth_method: str
    :param bitbucket_auth_method: Either "token" or "oauth". Defaults to "token".
    :type bitbucket_token: str
    :param bitbucket_token: Bitbucket API token or Access token for API authentication. Optional.
    :type bitbucket_oauth_client_id: str
    :param bitbucket_oauth_client_id: Bitbucket OAuth consumer key. Optional.
    :type bitbucket_oauth_client_secret: str
    :param bitbucket_oauth_client_secret: Bitbucket OAuth consumer secret. Optional.
    :type bitbucket_oauth_refresh_token: str
    :param bitbucket_oauth_refresh_token: Bitbucket OAuth refresh token obtained out-of-band. Optional.
    :param semgrep_app_token: The Semgrep api token. Optional.
    :type semgrep_app_token: str
    :param semgrep_dependency_ecosystems: Comma-separated list of Semgrep dependency ecosystems to fetch. Optional.
    :type semgrep_dependency_ecosystems: str
    :param semgrep_skip_dependency_cleanup: Load Semgrep dependencies without cleaning them up. For orchestrators
        that sync several deployments into one graph with the same update tag and then call
        cartography.intel.semgrep.dependencies.cleanup_dependencies() once. Optional.
    :type semgrep_skip_dependency_cleanup: bool
    :type snipeit_base_uri: string
    :param snipeit_base_uri: SnipeIT data provider base URI. Optional.
    :type snipeit_token: string
    :param snipeit_token: Token used to authenticate to the SnipeIT data provider. Optional.
    :type snipeit_tenant_id: string
    :param snipeit_tenant_id: Token used to authenticate to the SnipeIT data provider. Optional.
    :type tailscale_token: str
    :param tailscale_token: Tailscale API token. Optional.
    :type tailscale_org: str
    :param tailscale_org: Tailnet ID, or the legacy ID of a tailnet created before Oct 2025. Optional.
    :type tailscale_base_url: str
    :param tailscale_base_url: Tailscale API base URL. Optional.
    :type tailscale_oauth_client_id: str
    :param tailscale_oauth_client_id: Tailscale OAuth client ID. When set with
        ``tailscale_oauth_client_secret``, exchanged for a short-lived bearer
        token at sync time. Optional.
    :type tailscale_oauth_client_secret: str
    :param tailscale_oauth_client_secret: Tailscale OAuth client secret.
        Optional.
    :type vercel_token: str
    :param vercel_token: Vercel API token. Optional.
    :type vercel_team_id: str
    :param vercel_team_id: Vercel team ID to sync. Optional.
    :type vercel_base_url: str
    :param vercel_base_url: Vercel API base URL. Optional.
    :type supabase_access_token: str
    :param supabase_access_token: Supabase personal access token used against the
        Management API. Optional.
    :type supabase_organizations: str
    :param supabase_organizations: Comma-separated list of Supabase organization
        slugs to restrict the sync to. When unset, every organization the token can
        see is synced. Optional.
    :type supabase_base_url: str
    :param supabase_base_url: Supabase Management API base URL. Optional.
    :type railway_token: str
    :param railway_token: Railway account or workspace API token. Optional.
    :type railway_workspace_id: str
    :param railway_workspace_id: Railway workspace ID to sync. If unset, every workspace
        visible to the token is synced. Optional.
    :type railway_base_url: str
    :param railway_base_url: Railway GraphQL API base URL. Optional.
    :type netlify_token: str
    :param netlify_token: Netlify personal access token. Optional.
    :type netlify_account_slug: str
    :param netlify_account_slug: Netlify team slug to sync. Optional.
    :type netlify_base_url: str
    :param netlify_base_url: Netlify API base URL. Optional.
    :type circleci_token: str
    :param circleci_token: CircleCI personal API token. Optional.
    :type circleci_base_url: str
    :param circleci_base_url: CircleCI API v2 base URL. Optional.
    :type circleci_project_slugs: list
    :param circleci_project_slugs: CircleCI project slugs to sync (project-scoped
        resources cannot be enumerated via API v2). Optional.
    :type modal_token_id: str
    :param modal_token_id: Modal API token id (ak-...). Optional.
    :type modal_token_secret: str
    :param modal_token_secret: Modal API token secret (as-...). Optional.
    :type modal_environments: list
    :param modal_environments: Modal environment names whose contents should be synced.
        Defaults to every environment in the workspace. Optional.
    :type cloudflare_token: string
    :param cloudflare_token: Cloudflare API key. Optional.
    :type devin_api_key: string
    :param devin_api_key: Devin Enterprise v3 bearer credential. Optional.
    :type devin_enterprise_id: string
    :param devin_enterprise_id: Stable graph identifier for the Devin enterprise. Optional.
    :type devin_api_url: string
    :param devin_api_url: HTTPS Devin API origin. Optional.
    :type openai_apikey: string
    :param openai_apikey: OpenAI API key. Optional.
    :type openai_org_id: string
    :param openai_org_id: OpenAI organization id. Optional.
    :type anthropic_apikey: string
    :param anthropic_apikey: Anthropic API key. Optional.
    :type anthropic_identity_token_file: string
    :param anthropic_identity_token_file: Path to an OIDC token file for Anthropic workload identity federation. Optional.
    :type anthropic_federation_rule_id: string
    :param anthropic_federation_rule_id: Anthropic federation rule ID (fdrl_...). Optional.
    :type anthropic_organization_id: string
    :param anthropic_organization_id: Anthropic organization UUID used for workload identity federation. Optional.
    :type anthropic_service_account_id: string
    :param anthropic_service_account_id: Anthropic service account ID (svac_...). Optional.
    :type anthropic_workspace_id: string
    :param anthropic_workspace_id: Anthropic workspace ID, needed when the federation rule covers several workspaces. Optional.
    :type anthropic_compliance_apikey: string
    :param anthropic_compliance_apikey: Anthropic Compliance Access Key used to read organization settings. Optional.
    :type fireworks_apikey: string
    :param fireworks_apikey: Fireworks AI API key. Optional.
    :type fireworks_account_id: string
    :param fireworks_account_id: Fireworks AI account ID to sync. Optional.
    :type hex_api_token: str
    :param hex_api_token: Read-only Hex workspace token. Optional.
    :type hex_workspace_id: str
    :param hex_workspace_id: Expected Hex workspace ID. Optional.
    :type hex_api_url: str
    :param hex_api_url: Hex HTTPS origin. Optional.
    :type fivetran_account_id: str
    :param fivetran_account_id: Stable Fivetran account ID used to scope the sync. Optional.
    :type fivetran_api_key: str
    :param fivetran_api_key: Fivetran API key for HTTP Basic authentication. Optional.
    :type fivetran_api_secret: str
    :param fivetran_api_secret: Fivetran API secret for HTTP Basic authentication. Optional.
    :type pylon_api_token: string
    :param pylon_api_token: Pylon API token. Optional.
    :type pylon_base_url: string
    :param pylon_base_url: Pylon API base URL. Defaults to the region in the token prefix. Optional.
    :type baseten_api_key: str
    :param baseten_api_key: Baseten API key used to read the Management API. Optional.
    :type baseten_skip_cleanup: bool
    :param baseten_skip_cleanup: Load Baseten data without removing stale nodes, for API keys that can't see the full organization.
    :type socketdev_token: str
    :param socketdev_token: Socket.dev API token. Optional.
    :type airbyte_client_id: str
    :param airbyte_client_id: Airbyte client ID for API authentication. Optional.
    :type airbyte_client_secret: str
    :param airbyte_client_secret: Airbyte client secret for API authentication. Optional.
    :type airbyte_api_url: str
    :param airbyte_api_url: Airbyte API base URL, e.g. https://api.airbyte.com/v1. Optional.
    :type langsmith_pat: str
    :param langsmith_pat: LangSmith personal access token (lsv2_pt_...). Optional.
    :type langsmith_api_url: str
    :param langsmith_api_url: LangSmith control plane base URL. Optional.
    :type langsmith_host_api_url: str
    :param langsmith_host_api_url: LangGraph Platform (api-host) base URL. Optional.
    :type langsmith_org_id: str
    :param langsmith_org_id: Restrict the LangSmith sync to a single organization UUID. Optional.
    :type neon_api_key: str
    :param neon_api_key: Neon API key, either personal or organization-scoped.
        Optional.
    :type neon_org_ids: str
    :param neon_org_ids: Comma-separated list of Neon organization IDs to sync.
        Required with an organization API key. When unset, every organization the
        key's user belongs to is synced. Optional.
    :type neon_base_url: str
    :param neon_base_url: Neon API base URL. Optional.
    :type datadog_api_key: str
    :param datadog_api_key: Datadog API key. Required with an application key; optional with a service access token.
    :type datadog_app_key: str
    :param datadog_app_key: Datadog application key or service access token. Optional.
    :type datadog_site: str
    :param datadog_site: Datadog site, for example datadoghq.com or datadoghq.eu. Optional.
    :type databricks_workspace_url: str
    :param databricks_workspace_url: Databricks workspace URL, e.g. https://dbc-xxxx.cloud.databricks.com. Optional.
    :type databricks_token: str
    :param databricks_token: Databricks personal access token (PAT). Optional.
    :type databricks_client_id: str
    :param databricks_client_id: Databricks OAuth M2M client ID. Optional.
    :type databricks_client_secret: str
    :param databricks_client_secret: Databricks OAuth M2M client secret. Optional.
    :type databricks_account_id: str
    :param databricks_account_id: Databricks account ID (AWS / GCP account console). Optional.
    :type databricks_account_host: str
    :param databricks_account_host: Databricks account API host, e.g. https://accounts.cloud.databricks.com. Optional.
    :type databricks_account_client_id: str
    :param databricks_account_client_id: Databricks account-level OAuth M2M client ID. Optional.
    :type databricks_account_client_secret: str
    :param databricks_account_client_secret: Databricks account-level OAuth M2M client secret. Optional.
    :type databricks_skip_cleanup: bool
    :param databricks_skip_cleanup: Load Databricks data without running cleanup. For orchestrators that sync several
        workspaces into one graph with the same update tag and then call
        cartography.intel.databricks.cleanup_databricks() once. Optional.
    :type databricks_azure_tenant_id: str
    :param databricks_azure_tenant_id: Microsoft Entra ID tenant ID of the service principal used for an Azure
        Databricks workspace. Optional.
    :type databricks_azure_client_id: str
    :param databricks_azure_client_id: Microsoft Entra ID service principal client ID. Optional.
    :type databricks_azure_client_secret: str
    :param databricks_azure_client_secret: Microsoft Entra ID service principal client secret. Optional.
    :type snowflake_account: str
    :param snowflake_account: Snowflake account identifier, e.g. MYORG-MYACCOUNT or MYORG.MYACCOUNT. Optional.
    :type snowflake_user: str
    :param snowflake_user: Snowflake user Cartography authenticates as. Optional.
    :type snowflake_pat: str
    :param snowflake_pat: Snowflake programmatic access token (PAT). Optional.
    :type snowflake_private_key: str
    :param snowflake_private_key: PEM-encoded RSA private key for key-pair (JWT) authentication. Optional.
    :type snowflake_private_key_passphrase: str
    :param snowflake_private_key_passphrase: Passphrase protecting the Snowflake private key. Optional.
    :type snowflake_role: str
    :param snowflake_role: Snowflake role used for SQL API statements. Optional.
    :type snowflake_warehouse: str
    :param snowflake_warehouse: Snowflake warehouse used to run SQL API statements. Optional.
    :type snowflake_databases: str
    :param snowflake_databases: Comma-separated list of Snowflake databases to sync. If unset, every
        readable database is synced. Optional.
    :type docker_scout_results_dir: str
    :param docker_scout_results_dir: Local directory containing Docker Scout recommendation text reports. Optional.
    :type docker_scout_source: str
    :param docker_scout_source: Report source locator for Docker Scout reports. Accepts local paths,
        s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix. Optional.
    :type docker_scout_s3_bucket: str
    :param docker_scout_s3_bucket: S3 bucket name containing Docker Scout recommendation text reports. Optional.
    :type docker_scout_s3_prefix: str
    :param docker_scout_s3_prefix: S3 prefix path for Docker Scout recommendation text reports. Optional.
    :type trivy_s3_bucket: str
    :param trivy_s3_bucket: The S3 bucket name containing Trivy scan results. Optional.
    :type trivy_source: str
    :param trivy_source: Report source locator for Trivy results. Accepts local paths,
        s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix. Optional.
    :type trivy_s3_prefix: str
    :param trivy_s3_prefix: The S3 prefix path containing Trivy scan results. Optional.
    :type ontology_users_source: str
    :param ontology_users_source: Comma-separated list of sources of truth for user data in the ontology. Optional.
    :type ontology_devices_source: str
    :param ontology_devices_source: Comma-separated list of sources of truth for client computers data in the ontology.
        Optional.
    :type trivy_results_dir: str
    :param trivy_results_dir: Local directory containing Trivy scan results. Optional.
    :type scaleway_access_key: str
    :param scaleway_access_key: Scaleway access key. Optional.
    :type scaleway_secret_key: str
    :param scaleway_secret_key: Scaleway secret key. Optional.
    :type scaleway_org: str
    :param scaleway_org: Scaleway organization id. Optional.
    :type sentinelone_api_url: string
    :param sentinelone_api_url: SentinelOne API URL. Optional.
    :type sentinelone_api_token: string
    :param sentinelone_api_token: SentinelOne API token for authentication. Optional.
    :type sentinelone_account_ids: list[str]
    :param sentinelone_account_ids: List of SentinelOne account IDs to sync. Optional.
    :type sentinelone_site_ids: list[str]
    :param sentinelone_site_ids: List of SentinelOne site IDs to sync. Optional.
    :type sentra_api_key: str
    :param sentra_api_key: Sentra API key. Optional.
    :type sentra_api_url: str
    :param sentra_api_url: Sentra API base URL. Optional.
    :type wiz_graphql_url: str
    :param wiz_graphql_url: Wiz GraphQL API endpoint. Optional.
    :type wiz_auth_url: str
    :param wiz_auth_url: Wiz OAuth token endpoint. Optional.
    :type wiz_client_id: str
    :param wiz_client_id: Wiz API client ID. Optional.
    :type wiz_client_secret: str
    :param wiz_client_secret: Wiz API client secret. Optional.
    :type wiz_tenant_id: str
    :param wiz_tenant_id: Identifier used to scope Wiz nodes. Optional.
    :type wiz_project_ids: list[str]
    :param wiz_project_ids: List of Wiz project IDs to import. Optional.
    :type wiz_lookback_days: int | None
    :param wiz_lookback_days: Number of days of Wiz updates to fetch without cleanup. Optional.
    :type spacelift_api_endpoint: string
    :param spacelift_api_endpoint: Spacelift GraphQL API endpoint. Optional.
    :type spacelift_api_token: string
    :param spacelift_api_token: Spacelift API token for authentication. Optional (can use API key instead).
    :type spacelift_api_key_id: string
    :param spacelift_api_key_id: Spacelift API key ID for token exchange authentication. Optional (alternative to token).
    :type spacelift_api_key_secret: string
    :param spacelift_api_key_secret: Spacelift API key secret for token exchange authentication. Optional (alternative to token).
    :type spacelift_ec2_ownership_aws_profile: string
    :param spacelift_ec2_ownership_aws_profile: AWS profile for fetching EC2 ownership data from S3. Optional.
    :type spacelift_ec2_ownership_s3_bucket: string
    :param spacelift_ec2_ownership_s3_bucket: S3 bucket name containing EC2 ownership data from Athena. Optional.
    :type spacelift_ec2_ownership_s3_prefix: string
    :param spacelift_ec2_ownership_s3_prefix: S3 prefix for EC2 ownership data from Athena. All JSON files under this prefix will be processed. Optional.
    :type keycloak_client_id: str
    :param keycloak_client_id: Keycloak client ID for API authentication. Optional.
    :type keycloak_client_secret: str
    :param keycloak_client_secret: Keycloak client secret for API authentication. Optional.
    :type keycloak_realm: str
    :param keycloak_realm: Keycloak realm for authentication (all realms will be synced). Optional.
    :type keycloak_url: str
    :param keycloak_url: Keycloak base URL, e.g. https://keycloak.example.com. Optional.
    :type salesforce_login_url: str
    :param salesforce_login_url: Salesforce OAuth login URL (e.g. https://login.salesforce.com or a My Domain URL). Optional.
    :type salesforce_client_id: str
    :param salesforce_client_id: Salesforce connected app consumer key. Optional.
    :type salesforce_client_secret: str
    :param salesforce_client_secret: Salesforce connected app consumer secret, for the client credentials flow. Optional.
    :type salesforce_username: str
    :param salesforce_username: Salesforce username to impersonate, for the JWT bearer flow. Optional.
    :type salesforce_private_key: str
    :param salesforce_private_key: PEM-encoded private key, for the JWT bearer flow. Optional.
    :type slack_token: str
    :param slack_token: Slack API token. Optional.
    :type slack_teams: list[str]
    :param slack_teams: List of Slack team IDs to sync. Optional.
    :type slack_channels_memberships: bool
    :param slack_channels_memberships: If True, sync Slack channel membership data. Optional.
    :type syft_results_dir: str
    :param syft_results_dir: Local directory containing Syft JSON results. Optional.
    :type syft_source: str
    :param syft_source: Report source locator for Syft results. Accepts local paths,
        s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix. Optional.
    :type syft_s3_bucket: str
    :param syft_s3_bucket: S3 bucket containing Syft scan results. Optional.
    :type syft_s3_prefix: str
    :param syft_s3_prefix: S3 prefix path containing Syft scan results. Optional.
    :type workos_api_key: str
    :param workos_api_key: WorkOS API key. Optional.
    :type workos_client_id: str
    :param workos_client_id: WorkOS client ID. Optional.
    :type zitadel_url: str
    :param zitadel_url: ZITADEL instance base URL, e.g. https://auth.example.com. Optional.
    :type zitadel_token: str
    :param zitadel_token: ZITADEL personal access token of a service user. Optional.
    :type sentry_token: str
    :param sentry_token: Sentry internal integration auth token. Optional.
    :type sentry_org: str
    :param sentry_org: Sentry organization slug. Required when using an internal integration token. Optional.
    :type sentry_host: str
    :param sentry_host: Sentry host URL, defaults to https://sentry.io. Optional.
    :type aibom_results_dir: str
    :param aibom_results_dir: Local directory containing AIBOM JSON results. Optional.
    :type aibom_source: str
    :param aibom_source: Report source locator for AIBOM results. Accepts local paths,
        s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix. Optional.
    :type aibom_s3_bucket: str
    :param aibom_s3_bucket: S3 bucket containing AIBOM scan results. Optional.
    :type aibom_s3_prefix: str
    :param aibom_s3_prefix: S3 prefix path containing AIBOM scan results. Optional.
    :type bbot_source: str
    :param bbot_source: Report source locator for BBOT JSON event streams. Accepts local paths,
        s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix. Optional.
    :type trufflehog_source: str
    :param trufflehog_source: Report source locator for TruffleHog image scan results.
        Accepts local paths, s3://bucket/prefix, gs://bucket/prefix, or
        azblob://account/container/prefix. Optional.
    :type zizmor_source: str
    :param zizmor_source: Report source locator for the Zizmor repository mapping file.
        Accepts a local file, s3://bucket/key, gs://bucket/object, or
        azblob://account/container/blob. Optional.
    :type onepassword_source: str
    :param onepassword_source: Report source locator for 1Password collector snapshots.
        Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or
        azblob://account/container/prefix. Optional.
    :type sweet_api_key: str
    :param sweet_api_key: Sweet Security API key. Optional.
    :type sweet_api_secret: str
    :param sweet_api_secret: Secret paired with the Sweet Security API key. Optional.
    :type sweet_tenant_id: str
    :param sweet_tenant_id: Stable identifier for the Sweet Security tenant, used as the
        SweetTenant node ID. Optional.
    :type sweet_api_url: str
    :param sweet_api_url: Sweet Security API origin. Defaults to
        https://eapi.sweet.security. Optional.
    :type sweet_min_score: float
    :param sweet_min_score: Lowest Sweet score, from 0 to 10, of the vulnerabilities to
        sync. Defaults to syncing every active vulnerability. Optional.
    :type zoom_account_id: str
    :param zoom_account_id: Zoom account ID for server-to-server OAuth. Optional.
    :type zoom_client_id: str
    :param zoom_client_id: Zoom server-to-server OAuth client ID. Optional.
    :type zoom_client_secret: str
    :param zoom_client_secret: Zoom server-to-server OAuth client secret. Optional.
    :type zoom_sections: str
    :param zoom_sections: Comma-separated optional Zoom inventories. Empty syncs users only.
    :type zoom_lookback_days: int
    :param zoom_lookback_days: UTC calendar days of recordings to inventory, from 1 to 30.
    :type zoom_request_limit: int
    :param zoom_request_limit: Maximum logical Zoom GET requests per sync. Optional.
    :type jumpcloud_api_key: str
    :param jumpcloud_api_key: JumpCloud API key for authentication. Optional.
    :type jumpcloud_org_id: str
    :param jumpcloud_org_id: JumpCloud organization ID to sync, sent as ``x-org-id``. Optional: when unset,
        Cartography syncs the one organization the API key reaches.
    :type orca_api_endpoint: str
    :param orca_api_endpoint: Region-specific Orca Security API origin. Optional.
    :type orca_api_token: str
    :param orca_api_token: Orca Security API token. Optional.
    :type zendesk_subdomain: str
    :param zendesk_subdomain: Zendesk account subdomain, e.g. acme. Optional.
    :type zendesk_oauth_token: str
    :param zendesk_oauth_token: OAuth access token used to authenticate Zendesk ingestion. Optional.
    :type bloodhound_source: str
    :param bloodhound_source: Report source locator for BloodHound CE collector output (zip archives
        or JSON files). Accepts local paths, s3://bucket/prefix, gs://bucket/prefix, or
        azblob://account/container/prefix. Optional.
    :type bloodhound_collected_at: str
    :param bloodhound_collected_at: ISO 8601 collection time to record on imported BloodHound data,
        overriding the timestamp in SharpHound file names. Optional.
    """

    def __init__(
        self,
        neo4j_uri,
        neo4j_user=None,
        neo4j_password=None,
        neo4j_max_connection_lifetime=None,
        neo4j_liveness_check_timeout=None,
        neo4j_database=None,
        selected_modules=None,
        update_tag=None,
        aws_sync_all_profiles=False,
        aws_regions=None,
        aws_best_effort_mode=False,
        aws_cloudtrail_management_events_lookback_hours=None,
        experimental_aws_inspector_batch=1000,
        aws_tagging_api_cleanup_batch=1000,
        aws_ssm_public_parameter_prefix_allowlist=None,
        azure_sync_all_subscriptions=False,
        azure_sp_auth=None,
        azure_tenant_id=None,
        azure_client_id=None,
        azure_client_secret=None,
        azure_subscription_id: str | None = None,
        entra_tenant_id=None,
        entra_client_id=None,
        entra_client_secret=None,
        aws_requested_syncs=None,
        aws_guardduty_severity_threshold=None,
        analysis_job_directory=None,
        oci_sync_all_profiles=None,
        okta_org_id=None,
        okta_api_key=None,
        okta_base_domain="okta.com",
        okta_saml_role_regex=None,
        github_config=None,
        github_commit_lookback_days=30,
        digitalocean_token=None,
        permission_relationships_file=None,
        azure_permission_relationships_file=None,
        gcp_requested_syncs=None,
        gcp_permission_relationships_file=None,
        jamf_base_uri=None,
        jamf_user=None,
        jamf_password=None,
        kandji_base_uri=None,
        kandji_tenant_id=None,
        kandji_token=None,
        miradore_base_uri=None,
        miradore_site_name=None,
        miradore_api_key=None,
        huntress_base_uri=None,
        huntress_api_key=None,
        huntress_api_secret=None,
        k8s_kubeconfig=None,
        managed_kubernetes=None,
        statsd_enabled=False,
        statsd_prefix=None,
        statsd_host=None,
        statsd_port=None,
        pagerduty_api_key=None,
        pagerduty_request_timeout=None,
        nist_cve_url=None,
        cve_enabled=False,
        cve_api_key: str | None = None,
        cve_metadata_src: list[str] | None = None,
        cve_metadata_nist_api_key: str | None = None,
        crowdstrike_client_id=None,
        crowdstrike_client_secret=None,
        crowdstrike_api_url=None,
        gsuite_auth_method=None,
        gsuite_config=None,
        googleworkspace_auth_method=None,
        googleworkspace_config=None,
        lastpass_cid=None,
        lastpass_provhash=None,
        bigfix_username=None,
        bigfix_password=None,
        bigfix_root_url=None,
        duo_api_key=None,
        duo_api_secret=None,
        duo_api_hostname=None,
        workday_api_url=None,
        workday_api_login=None,
        workday_api_password=None,
        gitlab_url="https://gitlab.com",
        gitlab_token=None,
        gitlab_organization_id=None,
        gitlab_commits_since_days=90,
        semgrep_app_token=None,
        semgrep_dependency_ecosystems=None,
        semgrep_oss_source=None,
        snipeit_base_uri=None,
        snipeit_token=None,
        snipeit_tenant_id=None,
        tailscale_token=None,
        tailscale_org=None,
        tailscale_base_url=None,
        tailscale_oauth_client_id=None,
        tailscale_oauth_client_secret=None,
        vercel_token=None,
        vercel_team_id=None,
        vercel_base_url=None,
        supabase_access_token=None,
        supabase_organizations=None,
        supabase_base_url=None,
        railway_token=None,
        railway_workspace_id=None,
        railway_base_url=None,
        circleci_token=None,
        circleci_base_url=None,
        circleci_project_slugs=None,
        modal_token_id=None,
        modal_token_secret=None,
        modal_environments=None,
        cloudflare_token=None,
        openai_apikey=None,
        openai_org_id=None,
        anthropic_apikey=None,
        subimage_client_id=None,
        subimage_client_secret=None,
        subimage_tenant_url=None,
        subimage_authkit_url="https://auth.subimage.io",
        airbyte_client_id=None,
        airbyte_client_secret=None,
        airbyte_api_url=None,
        databricks_workspace_url=None,
        databricks_token=None,
        databricks_client_id=None,
        databricks_client_secret=None,
        databricks_account_id=None,
        databricks_account_host=None,
        databricks_account_client_id=None,
        databricks_account_client_secret=None,
        docker_scout_source=None,
        docker_scout_results_dir=None,
        docker_scout_s3_bucket=None,
        docker_scout_s3_prefix=None,
        trivy_source=None,
        trivy_s3_bucket=None,
        trivy_s3_prefix=None,
        ontology_users_source=None,
        ontology_devices_source=None,
        trivy_results_dir=None,
        scaleway_access_key=None,
        scaleway_secret_key=None,
        scaleway_org=None,
        sentinelone_api_url=None,
        sentinelone_api_token=None,
        sentinelone_account_ids=None,
        sentinelone_site_ids=None,
        wiz_graphql_url=None,
        wiz_auth_url="https://auth.app.wiz.io/oauth/token",
        wiz_client_id=None,
        wiz_client_secret=None,
        wiz_tenant_id=None,
        wiz_project_ids=None,
        wiz_lookback_days=None,
        tenable_url=None,
        tenable_tenant_id=None,
        tenable_access_key=None,
        tenable_secret_key=None,
        tenable_findings_lookback_days=180,
        spacelift_api_endpoint=None,
        spacelift_api_token=None,
        spacelift_api_key_id=None,
        spacelift_api_key_secret=None,
        spacelift_ec2_ownership_aws_profile=None,
        spacelift_ec2_ownership_s3_bucket=None,
        spacelift_ec2_ownership_s3_prefix=None,
        keycloak_client_id=None,
        keycloak_client_secret=None,
        keycloak_realm=None,
        keycloak_url=None,
        salesforce_login_url="https://login.salesforce.com",
        salesforce_client_id=None,
        salesforce_client_secret=None,
        salesforce_username=None,
        salesforce_private_key=None,
        slack_token=None,
        slack_teams=None,
        slack_channels_memberships=False,
        syft_source=None,
        syft_results_dir=None,
        syft_s3_bucket=None,
        syft_s3_prefix=None,
        workos_api_key=None,
        workos_client_id=None,
        sentry_token=None,
        sentry_org=None,
        sentry_host="https://sentry.io",
        aibom_source=None,
        aibom_results_dir=None,
        aibom_s3_bucket=None,
        aibom_s3_prefix=None,
        zizmor_source=None,
        ubuntu_security_enabled=False,
        ubuntu_security_api_url=None,
        jumpcloud_api_key=None,
        jumpcloud_org_id=None,
        socketdev_token=None,
        neo4j_connection_timeout=None,
        neo4j_keep_alive=None,
        neo4j_max_transaction_retry_time=None,
        neo4j_max_connection_pool_size=None,
        neo4j_connection_acquisition_timeout=None,
        _warn_on_legacy_report_source=True,
        aws_organization_account_ids=None,
        microsoft_tenant_id=None,
        microsoft_client_id=None,
        microsoft_client_secret=None,
        netlify_token=None,
        netlify_account_slug=None,
        netlify_base_url=None,
        bbot_source=None,
        snowflake_account=None,
        snowflake_user=None,
        snowflake_pat=None,
        snowflake_private_key=None,
        snowflake_private_key_passphrase=None,
        snowflake_role=None,
        snowflake_warehouse=None,
        snowflake_databases=None,
        gcp_excluded_org_ids=None,
        gcp_excluded_folder_ids=None,
        gcp_exclude_org_root_projects=False,
        orca_api_endpoint=None,
        orca_api_token=None,
        microsoft_delegated_auth=False,
        zoom_account_id=None,
        zoom_client_id=None,
        zoom_client_secret=None,
        jira_cloud_id=None,
        jira_email=None,
        jira_api_token=None,
        jira_site_url=None,
        zendesk_subdomain=None,
        zendesk_oauth_token=None,
        notion_config=None,
        microsoft_requested_syncs=None,
        zoom_sections="",
        zoom_lookback_days=7,
        zoom_request_limit=100000,
        azure_access_token: str | None = None,
        microsoft_access_token: str | None = None,
        azure_requested_syncs: str | None = None,
        opsgenie_api_key=None,
        opsgenie_api_url="https://api.opsgenie.com",
        opsgenie_request_timeout=60,
        bloodhound_source=None,
        bloodhound_collected_at=None,
        okta_client_id=None,
        okta_private_key=None,
        okta_private_key_id=None,
        okta_scopes=None,
        okta_dpop_enabled=True,
        gke_clusters: list[str] | None = None,
        gke_endpoint: str = "dns",
        gke_impersonate_service_account: str | None = None,
        gke_credentials: "GoogleCredentials | None" = None,
        databricks_skip_cleanup: bool = False,
        databricks_azure_tenant_id: str | None = None,
        databricks_azure_client_id: str | None = None,
        databricks_azure_client_secret: str | None = None,
        semgrep_skip_dependency_cleanup: bool = False,
        langsmith_pat: str | None = None,
        langsmith_api_url: str | None = None,
        langsmith_host_api_url: str | None = None,
        langsmith_org_id: str | None = None,
        anthropic_identity_token_file: str | None = None,
        anthropic_federation_rule_id: str | None = None,
        anthropic_organization_id: str | None = None,
        anthropic_service_account_id: str | None = None,
        anthropic_workspace_id: str | None = None,
        fireworks_apikey: str | None = None,
        fireworks_account_id: str | None = None,
        pylon_api_token: str | None = None,
        pylon_base_url: str | None = None,
        onepassword_source: str | None = None,
        sentra_api_key: str | None = None,
        sentra_api_url: str | None = None,
        sweet_api_key: str | None = None,
        sweet_api_secret: str | None = None,
        sweet_tenant_id: str | None = None,
        sweet_api_url: str | None = None,
        sweet_min_score: float | None = None,
        bitbucket_workspaces: str | None = None,
        bitbucket_auth_method: str | None = None,
        bitbucket_token: str | None = None,
        bitbucket_oauth_client_id: str | None = None,
        bitbucket_oauth_client_secret: str | None = None,
        bitbucket_oauth_refresh_token: str | None = None,
        neon_api_key: str | None = None,
        neon_org_ids: str | None = None,
        neon_base_url: str | None = None,
        trufflehog_source: str | None = None,
        baseten_api_key: str | None = None,
        baseten_skip_cleanup: bool = False,
        datadog_api_key: str | None = None,
        datadog_app_key: str | None = None,
        datadog_site: str | None = None,
        hex_api_token: str | None = None,
        hex_workspace_id: str | None = None,
        hex_api_url: str | None = None,
        fivetran_account_id: str | None = None,
        fivetran_api_key: str | None = None,
        fivetran_api_secret: str | None = None,
        anthropic_compliance_apikey: str | None = None,
        oci_registry_url: str | None = None,
        oci_registry_username: str | None = None,
        oci_registry_password: str | None = None,
        oci_registry_repositories: list[str] | None = None,
        oci_sdk_config: dict[str, Any] | None = None,
        aws_inspector_ecr_in_use_days: int | None = None,
        github_enterprise_server_token_source: str | None = None,
        zitadel_url: str | None = None,
        zitadel_token: str | None = None,
        devin_api_key: str | None = None,
        devin_enterprise_id: str | None = None,
        devin_api_url: str | None = None,
        bigfix_ca_bundle: str | None = None,
        harbor_url: str | None = None,
        harbor_username: str | None = None,
        harbor_password: str | None = None,
        harbor_sync_sboms: bool = False,
    ):
        self.neo4j_uri = neo4j_uri
        self.neo4j_user = neo4j_user
        self.neo4j_password = neo4j_password
        self.neo4j_max_connection_lifetime = neo4j_max_connection_lifetime
        self.neo4j_liveness_check_timeout = neo4j_liveness_check_timeout
        self.neo4j_connection_timeout = neo4j_connection_timeout
        self.neo4j_keep_alive = neo4j_keep_alive
        self.neo4j_max_transaction_retry_time = neo4j_max_transaction_retry_time
        self.neo4j_max_connection_pool_size = neo4j_max_connection_pool_size
        self.neo4j_connection_acquisition_timeout = neo4j_connection_acquisition_timeout
        self.neo4j_database = neo4j_database
        self.selected_modules = selected_modules
        self.update_tag = update_tag
        self.aws_sync_all_profiles = aws_sync_all_profiles
        self.aws_regions = aws_regions
        self.aws_organization_account_ids = aws_organization_account_ids
        self.aws_best_effort_mode = aws_best_effort_mode
        self.aws_cloudtrail_management_events_lookback_hours = (
            aws_cloudtrail_management_events_lookback_hours
        )
        self.experimental_aws_inspector_batch = experimental_aws_inspector_batch
        self.aws_inspector_ecr_in_use_days = aws_inspector_ecr_in_use_days
        self.aws_tagging_api_cleanup_batch = aws_tagging_api_cleanup_batch
        self.aws_ssm_public_parameter_prefix_allowlist = (
            aws_ssm_public_parameter_prefix_allowlist
        )
        self.azure_sync_all_subscriptions = azure_sync_all_subscriptions
        self.azure_sp_auth = azure_sp_auth
        self.azure_tenant_id = azure_tenant_id
        self.azure_client_id = azure_client_id
        self.azure_client_secret = azure_client_secret
        self.azure_subscription_id = azure_subscription_id
        self.azure_access_token = azure_access_token
        self.azure_requested_syncs = azure_requested_syncs
        (
            self.microsoft_tenant_id,
            self.microsoft_client_id,
            self.microsoft_client_secret,
        ) = _resolve_microsoft_credentials_config(
            microsoft_tenant_id=microsoft_tenant_id,
            microsoft_client_id=microsoft_client_id,
            microsoft_client_secret=microsoft_client_secret,
            entra_tenant_id=entra_tenant_id,
            entra_client_id=entra_client_id,
            entra_client_secret=entra_client_secret,
        )
        # DEPRECATED: constructor-time compatibility snapshots for legacy Entra
        # config names. Later assignments do not propagate to microsoft_*.
        # Remove in v1.0.0.
        self.entra_tenant_id = self.microsoft_tenant_id
        self.entra_client_id = self.microsoft_client_id
        self.entra_client_secret = self.microsoft_client_secret
        microsoft_delegated_auth = microsoft_delegated_auth or bool(
            microsoft_access_token
        )
        if microsoft_delegated_auth:
            if not self.microsoft_tenant_id:
                raise ValueError(
                    "Microsoft delegated authentication requires a Microsoft "
                    "tenant ID.",
                )
            if self.microsoft_client_id or self.microsoft_client_secret:
                raise ValueError(
                    "Microsoft delegated authentication cannot be combined with "
                    "a Microsoft client ID or client secret.",
                )
        self.microsoft_delegated_auth = microsoft_delegated_auth
        self.microsoft_access_token = microsoft_access_token
        self.microsoft_requested_syncs = microsoft_requested_syncs
        self.aws_requested_syncs = aws_requested_syncs
        self.aws_guardduty_severity_threshold = aws_guardduty_severity_threshold
        self.analysis_job_directory = analysis_job_directory
        self.oci_sync_all_profiles = oci_sync_all_profiles
        self.okta_org_id = okta_org_id
        self.okta_api_key = okta_api_key
        if bool(okta_client_id) != bool(okta_private_key):
            raise ValueError(
                "Okta OAuth requires both okta_client_id and okta_private_key.",
            )
        self.okta_client_id = okta_client_id
        self.okta_private_key = okta_private_key
        self.okta_private_key_id = okta_private_key_id
        self.okta_scopes = okta_scopes
        self.okta_dpop_enabled = okta_dpop_enabled
        self.okta_base_domain = okta_base_domain
        self.okta_saml_role_regex = okta_saml_role_regex
        self.github_config = github_config
        self.github_commit_lookback_days = github_commit_lookback_days
        self.github_enterprise_server_token_source = (
            github_enterprise_server_token_source
        )
        self.notion_config = notion_config
        self.digitalocean_token = digitalocean_token
        self.permission_relationships_file = permission_relationships_file
        self.azure_permission_relationships_file = azure_permission_relationships_file
        self.gcp_requested_syncs = gcp_requested_syncs
        self.gcp_permission_relationships_file = gcp_permission_relationships_file
        self.gcp_excluded_org_ids = (
            set(gcp_excluded_org_ids) if gcp_excluded_org_ids else set()
        )
        self.gcp_excluded_folder_ids = (
            set(gcp_excluded_folder_ids) if gcp_excluded_folder_ids else set()
        )
        self.gcp_exclude_org_root_projects = gcp_exclude_org_root_projects
        self.jamf_base_uri = jamf_base_uri
        self.jamf_user = jamf_user
        self.jamf_password = jamf_password
        self.harbor_url = harbor_url
        self.harbor_username = harbor_username
        self.harbor_password = harbor_password
        self.harbor_sync_sboms = harbor_sync_sboms
        self.oci_registry_url = oci_registry_url
        self.oci_registry_username = oci_registry_username
        self.oci_registry_password = oci_registry_password
        self.oci_registry_repositories = oci_registry_repositories
        self.oci_sdk_config = oci_sdk_config
        self.kandji_base_uri = kandji_base_uri
        self.kandji_tenant_id = kandji_tenant_id
        self.kandji_token = kandji_token
        self.miradore_base_uri = miradore_base_uri
        self.miradore_site_name = miradore_site_name
        self.miradore_api_key = miradore_api_key
        self.huntress_base_uri = huntress_base_uri
        self.huntress_api_key = huntress_api_key
        self.huntress_api_secret = huntress_api_secret
        self.k8s_kubeconfig = k8s_kubeconfig
        self.managed_kubernetes = managed_kubernetes
        self.gke_clusters = gke_clusters
        self.gke_endpoint = gke_endpoint
        self.gke_impersonate_service_account = gke_impersonate_service_account
        self.gke_credentials = gke_credentials
        self.statsd_enabled = statsd_enabled
        self.statsd_prefix = statsd_prefix
        self.statsd_host = statsd_host
        self.statsd_port = statsd_port
        self.pagerduty_api_key = pagerduty_api_key
        self.pagerduty_request_timeout = pagerduty_request_timeout
        self.nist_cve_url = nist_cve_url
        self.cve_enabled = cve_enabled
        self.cve_api_key: str | None = cve_api_key
        self.cve_metadata_src: list[str] | None = cve_metadata_src
        self.cve_metadata_nist_api_key: str | None = cve_metadata_nist_api_key
        self.crowdstrike_client_id = crowdstrike_client_id
        self.crowdstrike_client_secret = crowdstrike_client_secret
        self.crowdstrike_api_url = crowdstrike_api_url
        self.gsuite_auth_method = gsuite_auth_method
        self.gsuite_config = gsuite_config
        self.googleworkspace_auth_method = googleworkspace_auth_method
        self.googleworkspace_config = googleworkspace_config
        self.jira_cloud_id = jira_cloud_id
        self.jira_email = jira_email
        self.jira_api_token = jira_api_token
        self.jira_site_url = jira_site_url
        self.lastpass_cid = lastpass_cid
        self.lastpass_provhash = lastpass_provhash
        self.bigfix_username = bigfix_username
        self.bigfix_password = bigfix_password
        self.bigfix_root_url = bigfix_root_url
        self.bigfix_ca_bundle = bigfix_ca_bundle
        self.duo_api_key = duo_api_key
        self.duo_api_secret = duo_api_secret
        self.duo_api_hostname = duo_api_hostname
        self.workday_api_url = workday_api_url
        self.workday_api_login = workday_api_login
        self.workday_api_password = workday_api_password
        self.gitlab_url = gitlab_url
        self.gitlab_token = gitlab_token
        self.gitlab_organization_id = gitlab_organization_id
        self.gitlab_commits_since_days = gitlab_commits_since_days
        self.bitbucket_workspaces = bitbucket_workspaces
        self.bitbucket_auth_method = bitbucket_auth_method
        self.bitbucket_token = bitbucket_token
        self.bitbucket_oauth_client_id = bitbucket_oauth_client_id
        self.bitbucket_oauth_client_secret = bitbucket_oauth_client_secret
        self.bitbucket_oauth_refresh_token = bitbucket_oauth_refresh_token
        self.semgrep_app_token = semgrep_app_token
        self.semgrep_dependency_ecosystems = semgrep_dependency_ecosystems
        self.semgrep_oss_source = semgrep_oss_source
        self.semgrep_skip_dependency_cleanup = semgrep_skip_dependency_cleanup
        self.snipeit_base_uri = snipeit_base_uri
        self.snipeit_token = snipeit_token
        self.snipeit_tenant_id = snipeit_tenant_id
        self.tailscale_token = tailscale_token
        self.tailscale_org = tailscale_org
        self.tailscale_base_url = tailscale_base_url
        self.tailscale_oauth_client_id = tailscale_oauth_client_id
        self.tailscale_oauth_client_secret = tailscale_oauth_client_secret
        self.vercel_token = vercel_token
        self.vercel_team_id = vercel_team_id
        self.vercel_base_url = vercel_base_url
        self.supabase_access_token = supabase_access_token
        self.supabase_organizations = supabase_organizations
        self.supabase_base_url = supabase_base_url
        self.railway_token = railway_token
        self.railway_workspace_id = railway_workspace_id
        self.railway_base_url = railway_base_url
        self.netlify_token = netlify_token
        self.netlify_account_slug = netlify_account_slug
        self.netlify_base_url = netlify_base_url
        self.circleci_token = circleci_token
        self.circleci_base_url = circleci_base_url
        self.circleci_project_slugs = circleci_project_slugs
        self.modal_token_id = modal_token_id
        self.modal_token_secret = modal_token_secret
        self.modal_environments = modal_environments
        self.cloudflare_token = cloudflare_token
        self.devin_api_key = devin_api_key
        self.devin_enterprise_id = devin_enterprise_id
        self.devin_api_url = devin_api_url
        self.openai_apikey = openai_apikey
        self.openai_org_id = openai_org_id
        self.anthropic_apikey = anthropic_apikey
        self.anthropic_identity_token_file = anthropic_identity_token_file
        self.anthropic_federation_rule_id = anthropic_federation_rule_id
        self.anthropic_organization_id = anthropic_organization_id
        self.anthropic_service_account_id = anthropic_service_account_id
        self.anthropic_workspace_id = anthropic_workspace_id
        self.anthropic_compliance_apikey = anthropic_compliance_apikey
        self.fireworks_apikey = fireworks_apikey
        self.fireworks_account_id = fireworks_account_id
        self.hex_api_token = hex_api_token
        self.hex_workspace_id = hex_workspace_id
        self.hex_api_url = hex_api_url
        self.fivetran_account_id = fivetran_account_id
        self.fivetran_api_key = fivetran_api_key
        self.fivetran_api_secret = fivetran_api_secret
        self.pylon_api_token = pylon_api_token
        self.pylon_base_url = pylon_base_url
        self.baseten_api_key = baseten_api_key
        self.baseten_skip_cleanup = baseten_skip_cleanup
        self.subimage_client_id = subimage_client_id
        self.subimage_client_secret = subimage_client_secret
        self.subimage_tenant_url = subimage_tenant_url
        self.subimage_authkit_url = subimage_authkit_url
        self.airbyte_client_id = airbyte_client_id
        self.airbyte_client_secret = airbyte_client_secret
        self.airbyte_api_url = airbyte_api_url
        self.langsmith_pat = langsmith_pat
        self.langsmith_api_url = langsmith_api_url
        self.langsmith_host_api_url = langsmith_host_api_url
        self.langsmith_org_id = langsmith_org_id
        self.neon_api_key = neon_api_key
        self.neon_org_ids = neon_org_ids
        self.neon_base_url = neon_base_url
        self.datadog_api_key = datadog_api_key
        self.datadog_app_key = datadog_app_key
        self.datadog_site = datadog_site
        self.databricks_workspace_url = databricks_workspace_url
        self.databricks_token = databricks_token
        self.databricks_client_id = databricks_client_id
        self.databricks_client_secret = databricks_client_secret
        self.databricks_account_id = databricks_account_id
        self.databricks_account_host = databricks_account_host
        self.databricks_account_client_id = databricks_account_client_id
        self.databricks_account_client_secret = databricks_account_client_secret
        self.databricks_skip_cleanup = databricks_skip_cleanup
        self.databricks_azure_tenant_id = databricks_azure_tenant_id
        self.databricks_azure_client_id = databricks_azure_client_id
        self.databricks_azure_client_secret = databricks_azure_client_secret
        self.bbot_source = _resolve_report_source_config(
            module="bbot",
            source=bbot_source,
            local_path=None,
            s3_bucket=None,
            s3_prefix=None,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        # DEPRECATED: `*_results_dir` and `*_s3_*` compat shims; removed in Cartography v1.0.0.
        self.docker_scout_source = _resolve_report_source_config(
            module="docker_scout",
            source=docker_scout_source,
            local_path=docker_scout_results_dir,
            s3_bucket=docker_scout_s3_bucket,
            s3_prefix=docker_scout_s3_prefix,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        self.docker_scout_results_dir = docker_scout_results_dir
        self.docker_scout_s3_bucket = docker_scout_s3_bucket
        self.docker_scout_s3_prefix = docker_scout_s3_prefix
        self.trivy_source = _resolve_report_source_config(
            module="trivy",
            source=trivy_source,
            local_path=trivy_results_dir,
            s3_bucket=trivy_s3_bucket,
            s3_prefix=trivy_s3_prefix,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        self.trivy_s3_bucket = trivy_s3_bucket
        self.trivy_s3_prefix = trivy_s3_prefix
        self.ontology_users_source = ontology_users_source
        self.ontology_devices_source = ontology_devices_source
        self.trivy_results_dir = trivy_results_dir
        self.scaleway_access_key = scaleway_access_key
        self.scaleway_secret_key = scaleway_secret_key
        self.scaleway_org = scaleway_org
        self.sentinelone_api_url = sentinelone_api_url
        self.sentinelone_api_token = sentinelone_api_token
        self.sentinelone_account_ids = sentinelone_account_ids
        self.sentinelone_site_ids = sentinelone_site_ids
        self.sentra_api_key = sentra_api_key
        self.sentra_api_url = sentra_api_url
        self.wiz_graphql_url = wiz_graphql_url
        self.wiz_auth_url = wiz_auth_url
        self.wiz_client_id = wiz_client_id
        self.wiz_client_secret = wiz_client_secret
        self.wiz_tenant_id = wiz_tenant_id
        self.wiz_project_ids = wiz_project_ids
        self.wiz_lookback_days = wiz_lookback_days
        self.tenable_url = tenable_url
        self.tenable_tenant_id = tenable_tenant_id
        self.tenable_access_key = tenable_access_key
        self.tenable_secret_key = tenable_secret_key
        self.tenable_findings_lookback_days = tenable_findings_lookback_days
        self.spacelift_api_endpoint = spacelift_api_endpoint
        self.spacelift_api_token = spacelift_api_token
        self.spacelift_api_key_id = spacelift_api_key_id
        self.spacelift_api_key_secret = spacelift_api_key_secret
        self.spacelift_ec2_ownership_aws_profile = spacelift_ec2_ownership_aws_profile
        self.spacelift_ec2_ownership_s3_bucket = spacelift_ec2_ownership_s3_bucket
        self.spacelift_ec2_ownership_s3_prefix = spacelift_ec2_ownership_s3_prefix
        self.keycloak_client_id = keycloak_client_id
        self.keycloak_client_secret = keycloak_client_secret
        self.keycloak_realm = keycloak_realm
        self.keycloak_url = keycloak_url
        self.salesforce_login_url = salesforce_login_url
        self.salesforce_client_id = salesforce_client_id
        self.salesforce_client_secret = salesforce_client_secret
        self.salesforce_username = salesforce_username
        self.salesforce_private_key = salesforce_private_key
        self.slack_token = slack_token
        self.slack_teams = slack_teams
        self.slack_channels_memberships = slack_channels_memberships
        self.syft_source = _resolve_report_source_config(
            module="syft",
            source=syft_source,
            local_path=syft_results_dir,
            s3_bucket=syft_s3_bucket,
            s3_prefix=syft_s3_prefix,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        self.syft_results_dir = syft_results_dir
        self.syft_s3_bucket = syft_s3_bucket
        self.syft_s3_prefix = syft_s3_prefix
        self.workos_api_key = workos_api_key
        self.workos_client_id = workos_client_id
        self.zitadel_url = zitadel_url
        self.zitadel_token = zitadel_token
        self.sentry_token = sentry_token
        self.sentry_org = sentry_org
        self.sentry_host = sentry_host
        self.aibom_source = _resolve_report_source_config(
            module="aibom",
            source=aibom_source,
            local_path=aibom_results_dir,
            s3_bucket=aibom_s3_bucket,
            s3_prefix=aibom_s3_prefix,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        self.aibom_results_dir = aibom_results_dir
        self.aibom_s3_bucket = aibom_s3_bucket
        self.aibom_s3_prefix = aibom_s3_prefix
        self.trufflehog_source = trufflehog_source
        self.zizmor_source = zizmor_source
        self.onepassword_source = onepassword_source
        self.sweet_api_key = sweet_api_key
        self.sweet_api_secret = sweet_api_secret
        self.sweet_tenant_id = sweet_tenant_id
        self.sweet_api_url = sweet_api_url
        self.sweet_min_score = sweet_min_score
        self.ubuntu_security_enabled = ubuntu_security_enabled
        self.ubuntu_security_api_url = ubuntu_security_api_url
        self.zoom_account_id = zoom_account_id
        self.zoom_client_id = zoom_client_id
        self.zoom_client_secret = zoom_client_secret
        self.zoom_sections = zoom_sections
        self.zoom_lookback_days = zoom_lookback_days
        self.zoom_request_limit = zoom_request_limit
        self.jumpcloud_api_key = jumpcloud_api_key
        self.jumpcloud_org_id = jumpcloud_org_id
        self.socketdev_token = socketdev_token
        self.snowflake_account = snowflake_account
        self.snowflake_user = snowflake_user
        self.snowflake_pat = snowflake_pat
        self.snowflake_private_key = snowflake_private_key
        self.snowflake_private_key_passphrase = snowflake_private_key_passphrase
        self.snowflake_role = snowflake_role
        self.snowflake_warehouse = snowflake_warehouse
        self.snowflake_databases = snowflake_databases
        self.orca_api_endpoint = orca_api_endpoint
        self.orca_api_token = orca_api_token
        self.zendesk_subdomain = zendesk_subdomain
        self.zendesk_oauth_token = zendesk_oauth_token
        self.bloodhound_source = _resolve_report_source_config(
            module="bloodhound",
            source=bloodhound_source,
            local_path=None,
            s3_bucket=None,
            s3_prefix=None,
            warn_on_legacy=_warn_on_legacy_report_source,
        )
        self.bloodhound_collected_at = bloodhound_collected_at
        self.opsgenie_api_key = opsgenie_api_key
        self.opsgenie_api_url = opsgenie_api_url
        self.opsgenie_request_timeout = opsgenie_request_timeout
