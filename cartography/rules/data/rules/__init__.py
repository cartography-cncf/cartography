from cartography.rules.data.rules.aws_admin_users_with_access_keys import (
    aws_admin_users_with_access_keys,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_bigquery_datasets_publicly_accessible,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_bigquery_datasets_without_default_cmek,
)
from cartography.rules.data.rules.cis_4_0_gcp import gcp_bigquery_tables_without_cmek
from cartography.rules.data.rules.cis_4_0_gcp import gcp_bucket_uniform_access_disabled
from cartography.rules.data.rules.cis_4_0_gcp import gcp_cloud_dns_dnssec_disabled
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloud_dns_dnssec_key_signing_uses_rsasha1,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloud_dns_dnssec_zone_signing_uses_rsasha1,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_authorized_networks_open_to_internet,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_automated_backups_disabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_mysql_local_infile_not_off,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_mysql_skip_show_database_not_on,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_connections_not_on,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_disconnections_not_on,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_error_verbosity_too_permissive,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_min_duration_statement_not_disabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_min_error_statement_below_error,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_log_min_messages_below_warning,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_postgres_pgaudit_not_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import gcp_cloudsql_public_ips
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_contained_database_authentication_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_cross_db_ownership_chaining_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_external_scripts_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_remote_access_not_off,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_trace_flag_3625_not_on,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_user_connections_limiting,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_cloudsql_sqlserver_user_options_configured,
)
from cartography.rules.data.rules.cis_4_0_gcp import gcp_cloudsql_ssl_not_enforced
from cartography.rules.data.rules.cis_4_0_gcp import gcp_compute_instance_public_ips
from cartography.rules.data.rules.cis_4_0_gcp import gcp_default_network_exists
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_default_service_account_full_cloud_api_scope,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_instances_not_blocking_project_wide_ssh_keys,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_instances_using_default_service_account,
)
from cartography.rules.data.rules.cis_4_0_gcp import gcp_instances_with_ip_forwarding
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_instances_with_serial_port_access,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_instances_without_confidential_computing_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_instances_without_shielded_vm_enabled,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_kms_keys_without_rotation_policy,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_projects_without_effective_os_login,
)
from cartography.rules.data.rules.cis_4_0_gcp import (
    gcp_subnets_without_compliant_vpc_flow_logs,
)
from cartography.rules.data.rules.cis_4_0_gcp import gcp_unrestricted_rdp_access
from cartography.rules.data.rules.cis_4_0_gcp import gcp_unrestricted_ssh_access
from cartography.rules.data.rules.cis_aws_iam import aws_access_keys_not_rotated
from cartography.rules.data.rules.cis_aws_iam import aws_expired_ssl_tls_certificates
from cartography.rules.data.rules.cis_aws_iam import (
    aws_policies_with_full_administrative_privileges,
)
from cartography.rules.data.rules.cis_aws_iam import aws_root_user_access_keys
from cartography.rules.data.rules.cis_aws_iam import aws_root_user_mfa_disabled
from cartography.rules.data.rules.cis_aws_iam import aws_unused_credentials
from cartography.rules.data.rules.cis_aws_iam import (
    aws_users_with_direct_policy_attachments,
)
from cartography.rules.data.rules.cis_aws_iam import (
    aws_users_with_multiple_active_access_keys,
)
from cartography.rules.data.rules.cis_aws_logging import aws_cloudtrail_kms_encryption
from cartography.rules.data.rules.cis_aws_logging import (
    aws_cloudtrail_log_file_validation,
)
from cartography.rules.data.rules.cis_aws_logging import aws_cloudtrail_multi_region
from cartography.rules.data.rules.cis_aws_logging import (
    aws_cloudtrail_s3_bucket_access_logging,
)
from cartography.rules.data.rules.cis_aws_networking import (
    aws_cifs_access_restricted_to_trusted_networks,
)
from cartography.rules.data.rules.cis_aws_networking import (
    aws_default_security_group_restricts_traffic,
)
from cartography.rules.data.rules.cis_aws_networking import aws_ebs_volume_encryption
from cartography.rules.data.rules.cis_aws_networking import aws_ec2_instances_use_imdsv2
from cartography.rules.data.rules.cis_aws_networking import (
    aws_ipv4_remote_administration_ports_open_to_internet,
)
from cartography.rules.data.rules.cis_aws_networking import (
    aws_ipv6_remote_administration_ports_open_to_internet,
)
from cartography.rules.data.rules.cis_aws_storage import aws_rds_encryption_at_rest
from cartography.rules.data.rules.cis_aws_storage import (
    aws_rds_instances_publicly_accessible,
)
from cartography.rules.data.rules.cis_aws_storage import aws_s3_block_public_access
from cartography.rules.data.rules.cis_aws_storage import aws_s3_bucket_mfa_delete
from cartography.rules.data.rules.cis_google_workspace import (
    googleworkspace_admins_without_enforced_2sv,
)
from cartography.rules.data.rules.cis_google_workspace import (
    googleworkspace_super_admin_accounts_used_for_daily_admin,
)
from cartography.rules.data.rules.cis_google_workspace import (
    googleworkspace_too_few_super_admin_accounts,
)
from cartography.rules.data.rules.cis_google_workspace import (
    googleworkspace_too_many_super_admin_accounts,
)
from cartography.rules.data.rules.cis_google_workspace import (
    googleworkspace_users_without_enforced_2sv,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_bind_impersonate_escalate_permissions,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_cluster_admin_role_usage,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_csr_approval_subresource_access,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_default_service_account_bindings,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_node_proxy_subresource_access,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_roles_grant_persistent_volume_creation,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_roles_grant_pod_creation,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_roles_grant_secret_access,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_service_account_token_creation_access,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_system_masters_group_usage,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import (
    kubernetes_webhook_configuration_access,
)
from cartography.rules.data.rules.cis_kubernetes_rbac import kubernetes_wildcard_roles
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_containers_allowing_privilege_escalation,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_containers_using_hostports,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_missing_runtime_default_seccomp,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_running_in_default_namespace,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_sharing_host_ipc_namespace,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_sharing_host_network_namespace,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_sharing_host_pid_namespace,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_pods_using_hostpath_volumes,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_secrets_used_as_environment_variables,
)
from cartography.rules.data.rules.cis_kubernetes_workloads import (
    kubernetes_service_account_tokens_mounted_in_pods,
)
from cartography.rules.data.rules.cloud_security_product_deactivated import (
    cloud_security_product_deactivated,
)
from cartography.rules.data.rules.compute_instance_exposed import (
    compute_instance_exposed,
)
from cartography.rules.data.rules.database_backup_gaps import (
    aws_rds_automated_backups_disabled,
)
from cartography.rules.data.rules.database_instance_exposed import (
    database_instance_exposed,
)
from cartography.rules.data.rules.databricks_security import (
    databricks_ip_access_list_allows_all,
)
from cartography.rules.data.rules.databricks_security import (
    databricks_pat_never_expires,
)
from cartography.rules.data.rules.databricks_security import (
    databricks_public_delta_sharing_recipient,
)
from cartography.rules.data.rules.delegation_boundary_modifiable import (
    delegation_boundary_modifiable,
)
from cartography.rules.data.rules.device_security_posture_gaps import (
    device_malware_protection_gaps,
)
from cartography.rules.data.rules.device_security_posture_gaps import (
    device_management_gaps,
)
from cartography.rules.data.rules.device_security_posture_gaps import (
    device_security_posture_gaps,
)
from cartography.rules.data.rules.device_security_posture_gaps import device_update_gaps
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_detailed_monitoring,
)
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_internal_ports_exposed,
)
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_managed_by_ssm,
)
from cartography.rules.data.rules.ec2_compute_hygiene import aws_ec2_instance_max_age
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_multiple_enis,
)
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_paravirtual,
)
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_profile_attached,
)
from cartography.rules.data.rules.ec2_compute_hygiene import aws_ec2_instance_public_ip
from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_public_with_profile,
)
from cartography.rules.data.rules.ec2_compute_hygiene import aws_launch_template_imdsv2
from cartography.rules.data.rules.ec2_ebs_hygiene import aws_ec2_ebs_snapshot_encryption
from cartography.rules.data.rules.ec2_ebs_hygiene import aws_ec2_ebs_volume_has_snapshot
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_elastic_ip_unassigned,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_networkacl_ingress_any_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_networkacl_ingress_rdp,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_networkacl_ingress_ssh,
)
from cartography.rules.data.rules.ec2_network_exposure import aws_ec2_networkacl_unused
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_all_ports_open,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_any_port_open,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_cassandra_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_elasticsearch_kibana_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_ftp_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_high_risk_tcp_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_kafka_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_launch_wizard,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_memcached_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_mongodb_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_mysql_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_oracle_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_postgres_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_redis_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_rule_sprawl,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_specific_public_ip,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_sqlserver_ports,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_telnet_port,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_unused,
)
from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_securitygroup_wide_public_cidrs,
)
from cartography.rules.data.rules.eol_software import eol_software
from cartography.rules.data.rules.github_posture import github_codeowners_coverage
from cartography.rules.data.rules.github_posture import github_default_branch_protection
from cartography.rules.data.rules.github_posture import (
    github_personal_access_token_hygiene,
)
from cartography.rules.data.rules.github_security_configuration import (
    github_actions_permissive_policy,
)
from cartography.rules.data.rules.github_security_configuration import (
    github_app_sensitive_permissions,
)
from cartography.rules.data.rules.github_security_configuration import (
    github_organization_security_settings,
)
from cartography.rules.data.rules.github_security_configuration import (
    github_secret_scanning_disabled,
)
from cartography.rules.data.rules.github_security_configuration import (
    github_webhook_insecure_delivery,
)
from cartography.rules.data.rules.guardduty_active_threat import guardduty_active_threat
from cartography.rules.data.rules.iam_role_external_account_trust import (
    iam_role_external_account_trust,
)
from cartography.rules.data.rules.identity_administration_privileges import (
    identity_administration_privileges,
)
from cartography.rules.data.rules.identity_mfa_gaps import identity_mfa_gaps
from cartography.rules.data.rules.inactive_user_active_accounts import (
    inactive_user_active_accounts,
)
from cartography.rules.data.rules.kubernetes_control_plane_exposed import (
    kubernetes_control_plane_exposed,
)
from cartography.rules.data.rules.kubernetes_storage_security import (
    kubernetes_containers_using_raw_block_persistent_storage,
)
from cartography.rules.data.rules.kubernetes_storage_security import (
    kubernetes_internet_exposed_containers_with_writable_persistent_storage,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_api_key_never_expires,
)
from cartography.rules.data.rules.langsmith_security import langsmith_api_key_unused
from cartography.rules.data.rules.langsmith_security import (
    langsmith_bulk_export_static_credentials,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_deployment_static_cloud_credentials,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_disabled_member_credentials,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_key_lifetime_uncapped,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_oauth_client_insecure_redirect,
)
from cartography.rules.data.rules.langsmith_security import langsmith_public_share
from cartography.rules.data.rules.langsmith_security import (
    langsmith_shareable_deployment,
)
from cartography.rules.data.rules.langsmith_security import (
    langsmith_sso_default_role_can_deploy,
)
from cartography.rules.data.rules.langsmith_security import langsmith_sso_not_enforced
from cartography.rules.data.rules.langsmith_security import langsmith_webhook_plaintext
from cartography.rules.data.rules.malicious_npm_dependencies_shai_hulud import (
    malicious_npm_dependencies_shai_hulud,
)
from cartography.rules.data.rules.mfa_missing import missing_mfa_rule
from cartography.rules.data.rules.nist_ai_rmf import ai_admin_app_authorizations
from cartography.rules.data.rules.nist_ai_rmf import ai_provider_api_key_hygiene
from cartography.rules.data.rules.nist_ai_rmf import ai_third_party_app_inventory
from cartography.rules.data.rules.nist_ai_rmf import ai_third_party_app_sensitive_scopes
from cartography.rules.data.rules.nist_ai_rmf import aibom_agent_inventory
from cartography.rules.data.rules.nist_ai_rmf import aibom_coverage_gaps
from cartography.rules.data.rules.object_storage_public import object_storage_public
from cartography.rules.data.rules.okta_stig import (
    okta_admin_console_idle_timeout_too_long,
)
from cartography.rules.data.rules.okta_stig import okta_admin_console_mfa_not_required
from cartography.rules.data.rules.okta_stig import (
    okta_admin_console_phishing_resistant_not_required,
)
from cartography.rules.data.rules.okta_stig import okta_anonymizer_blocklist_missing
from cartography.rules.data.rules.okta_stig import okta_api_token_owned_by_super_admin
from cartography.rules.data.rules.okta_stig import okta_api_token_without_network_zone
from cartography.rules.data.rules.okta_stig import okta_app_policy_without_network_zones
from cartography.rules.data.rules.okta_stig import okta_dashboard_mfa_not_required
from cartography.rules.data.rules.okta_stig import (
    okta_dashboard_phishing_resistant_not_required,
)
from cartography.rules.data.rules.okta_stig import (
    okta_global_session_idle_timeout_too_long,
)
from cartography.rules.data.rules.okta_stig import okta_global_session_lifetime_too_long
from cartography.rules.data.rules.okta_stig import (
    okta_global_session_persistent_cookies,
)
from cartography.rules.data.rules.okta_stig import (
    okta_global_session_without_network_zones,
)
from cartography.rules.data.rules.okta_stig import okta_inactive_users_not_disabled
from cartography.rules.data.rules.okta_stig import (
    okta_password_common_password_check_disabled,
)
from cartography.rules.data.rules.okta_stig import okta_password_history_too_short
from cartography.rules.data.rules.okta_stig import (
    okta_password_lockout_threshold_too_high,
)
from cartography.rules.data.rules.okta_stig import okta_password_lowercase_not_required
from cartography.rules.data.rules.okta_stig import okta_password_max_age_too_long
from cartography.rules.data.rules.okta_stig import okta_password_min_age_too_short
from cartography.rules.data.rules.okta_stig import okta_password_min_length_too_short
from cartography.rules.data.rules.okta_stig import okta_password_number_not_required
from cartography.rules.data.rules.okta_stig import okta_password_symbol_not_required
from cartography.rules.data.rules.okta_stig import okta_password_uppercase_not_required
from cartography.rules.data.rules.okta_stig import okta_system_log_not_streamed
from cartography.rules.data.rules.okta_stig import (
    okta_verify_fips_compliance_not_required,
)
from cartography.rules.data.rules.policy_administration_privileges import (
    policy_administration_privileges,
)
from cartography.rules.data.rules.public_snapshots import public_snapshots
from cartography.rules.data.rules.pylon_admin_service_accounts import (
    pylon_admin_service_accounts,
)
from cartography.rules.data.rules.security_monitoring_gaps import (
    aws_security_hub_configuration_gaps,
)
from cartography.rules.data.rules.sentry_security import sentry_data_scrubbing_disabled
from cartography.rules.data.rules.serverless_workload_exposed import (
    serverless_workload_exposed,
)
from cartography.rules.data.rules.subimage_coverage import aws_account_not_synced
from cartography.rules.data.rules.subimage_coverage import container_image_not_found
from cartography.rules.data.rules.subimage_coverage import (
    repository_without_slsa_provenance,
)
from cartography.rules.data.rules.subimage_coverage import (
    subimage_framework_disabled_module_enabled,
)
from cartography.rules.data.rules.subimage_coverage import (
    subimage_module_not_configured,
)
from cartography.rules.data.rules.tailscale_security_configuration_gaps import (
    tailscale_device_auto_updates_disabled,
)
from cartography.rules.data.rules.tailscale_security_configuration_gaps import (
    tailscale_device_key_expiry_disabled,
)
from cartography.rules.data.rules.tailscale_security_configuration_gaps import (
    tailscale_network_flow_logging_disabled,
)
from cartography.rules.data.rules.tailscale_security_configuration_gaps import (
    tailscale_tailnet_approval_disabled,
)
from cartography.rules.data.rules.transport_encryption_gaps import (
    azure_sql_minimum_tls_below_1_2,
)
from cartography.rules.data.rules.unmanaged_accounts import unmanaged_accounts
from cartography.rules.data.rules.unpinned_github_actions import unpinned_github_actions
from cartography.rules.data.rules.workload_identity_admin_capabilities import (
    workload_identity_admin_capabilities,
)
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_code_injection,
)
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_compromised_actions,
)
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_privileged_untrusted_triggers,
)
from cartography.rules.data.rules.zoom_security_review import zoom_security_review

# Rule registry - all available rules
RULES = {
    # EC2 compute, network and storage hygiene
    aws_ec2_instance_detailed_monitoring.id: aws_ec2_instance_detailed_monitoring,
    aws_ec2_instance_internal_ports_exposed.id: aws_ec2_instance_internal_ports_exposed,
    aws_ec2_instance_managed_by_ssm.id: aws_ec2_instance_managed_by_ssm,
    aws_ec2_instance_max_age.id: aws_ec2_instance_max_age,
    aws_ec2_instance_multiple_enis.id: aws_ec2_instance_multiple_enis,
    aws_ec2_instance_paravirtual.id: aws_ec2_instance_paravirtual,
    aws_ec2_instance_profile_attached.id: aws_ec2_instance_profile_attached,
    aws_ec2_instance_public_ip.id: aws_ec2_instance_public_ip,
    aws_ec2_instance_public_with_profile.id: aws_ec2_instance_public_with_profile,
    aws_launch_template_imdsv2.id: aws_launch_template_imdsv2,
    aws_ec2_ebs_snapshot_encryption.id: aws_ec2_ebs_snapshot_encryption,
    aws_ec2_ebs_volume_has_snapshot.id: aws_ec2_ebs_volume_has_snapshot,
    aws_ec2_elastic_ip_unassigned.id: aws_ec2_elastic_ip_unassigned,
    aws_ec2_networkacl_ingress_any_port.id: aws_ec2_networkacl_ingress_any_port,
    aws_ec2_networkacl_ingress_rdp.id: aws_ec2_networkacl_ingress_rdp,
    aws_ec2_networkacl_ingress_ssh.id: aws_ec2_networkacl_ingress_ssh,
    aws_ec2_networkacl_unused.id: aws_ec2_networkacl_unused,
    aws_ec2_securitygroup_all_ports_open.id: aws_ec2_securitygroup_all_ports_open,
    aws_ec2_securitygroup_any_port_open.id: aws_ec2_securitygroup_any_port_open,
    aws_ec2_securitygroup_cassandra_ports.id: aws_ec2_securitygroup_cassandra_ports,
    aws_ec2_securitygroup_elasticsearch_kibana_ports.id: aws_ec2_securitygroup_elasticsearch_kibana_ports,
    aws_ec2_securitygroup_ftp_ports.id: aws_ec2_securitygroup_ftp_ports,
    aws_ec2_securitygroup_high_risk_tcp_ports.id: aws_ec2_securitygroup_high_risk_tcp_ports,
    aws_ec2_securitygroup_kafka_port.id: aws_ec2_securitygroup_kafka_port,
    aws_ec2_securitygroup_launch_wizard.id: aws_ec2_securitygroup_launch_wizard,
    aws_ec2_securitygroup_memcached_port.id: aws_ec2_securitygroup_memcached_port,
    aws_ec2_securitygroup_mongodb_ports.id: aws_ec2_securitygroup_mongodb_ports,
    aws_ec2_securitygroup_mysql_port.id: aws_ec2_securitygroup_mysql_port,
    aws_ec2_securitygroup_oracle_ports.id: aws_ec2_securitygroup_oracle_ports,
    aws_ec2_securitygroup_postgres_port.id: aws_ec2_securitygroup_postgres_port,
    aws_ec2_securitygroup_redis_port.id: aws_ec2_securitygroup_redis_port,
    aws_ec2_securitygroup_rule_sprawl.id: aws_ec2_securitygroup_rule_sprawl,
    aws_ec2_securitygroup_specific_public_ip.id: aws_ec2_securitygroup_specific_public_ip,
    aws_ec2_securitygroup_sqlserver_ports.id: aws_ec2_securitygroup_sqlserver_ports,
    aws_ec2_securitygroup_telnet_port.id: aws_ec2_securitygroup_telnet_port,
    aws_ec2_securitygroup_unused.id: aws_ec2_securitygroup_unused,
    aws_ec2_securitygroup_wide_public_cidrs.id: aws_ec2_securitygroup_wide_public_cidrs,
    zoom_security_review.id: zoom_security_review,
    # GitHub Rules
    github_secret_scanning_disabled.id: github_secret_scanning_disabled,
    github_organization_security_settings.id: github_organization_security_settings,
    github_actions_permissive_policy.id: github_actions_permissive_policy,
    github_app_sensitive_permissions.id: github_app_sensitive_permissions,
    github_webhook_insecure_delivery.id: github_webhook_insecure_delivery,
    github_default_branch_protection.id: github_default_branch_protection,
    github_codeowners_coverage.id: github_codeowners_coverage,
    github_personal_access_token_hygiene.id: github_personal_access_token_hygiene,
    # Sentry Rules
    sentry_data_scrubbing_disabled.id: sentry_data_scrubbing_disabled,
    # Databricks Rules
    databricks_pat_never_expires.id: databricks_pat_never_expires,
    databricks_ip_access_list_allows_all.id: databricks_ip_access_list_allows_all,
    databricks_public_delta_sharing_recipient.id: databricks_public_delta_sharing_recipient,
    langsmith_api_key_never_expires.id: langsmith_api_key_never_expires,
    langsmith_bulk_export_static_credentials.id: langsmith_bulk_export_static_credentials,
    langsmith_api_key_unused.id: langsmith_api_key_unused,
    langsmith_key_lifetime_uncapped.id: langsmith_key_lifetime_uncapped,
    langsmith_sso_not_enforced.id: langsmith_sso_not_enforced,
    langsmith_sso_default_role_can_deploy.id: langsmith_sso_default_role_can_deploy,
    langsmith_public_share.id: langsmith_public_share,
    langsmith_shareable_deployment.id: langsmith_shareable_deployment,
    langsmith_deployment_static_cloud_credentials.id: langsmith_deployment_static_cloud_credentials,
    langsmith_webhook_plaintext.id: langsmith_webhook_plaintext,
    langsmith_oauth_client_insecure_redirect.id: langsmith_oauth_client_insecure_redirect,
    langsmith_disabled_member_credentials.id: langsmith_disabled_member_credentials,
    # CIS AWS IAM Rules (Section 2)
    aws_root_user_access_keys.id: aws_root_user_access_keys,
    aws_root_user_mfa_disabled.id: aws_root_user_mfa_disabled,
    aws_unused_credentials.id: aws_unused_credentials,
    aws_users_with_multiple_active_access_keys.id: aws_users_with_multiple_active_access_keys,
    aws_access_keys_not_rotated.id: aws_access_keys_not_rotated,
    aws_users_with_direct_policy_attachments.id: aws_users_with_direct_policy_attachments,
    aws_policies_with_full_administrative_privileges.id: aws_policies_with_full_administrative_privileges,
    aws_expired_ssl_tls_certificates.id: aws_expired_ssl_tls_certificates,
    # CIS AWS Storage Rules (Section 3)
    aws_s3_bucket_mfa_delete.id: aws_s3_bucket_mfa_delete,
    aws_s3_block_public_access.id: aws_s3_block_public_access,
    aws_rds_encryption_at_rest.id: aws_rds_encryption_at_rest,
    aws_rds_instances_publicly_accessible.id: aws_rds_instances_publicly_accessible,
    # CIS AWS Logging Rules (Section 4)
    aws_cloudtrail_multi_region.id: aws_cloudtrail_multi_region,
    aws_cloudtrail_log_file_validation.id: aws_cloudtrail_log_file_validation,
    aws_cloudtrail_s3_bucket_access_logging.id: aws_cloudtrail_s3_bucket_access_logging,
    aws_cloudtrail_kms_encryption.id: aws_cloudtrail_kms_encryption,
    # CIS AWS Networking Rules (Section 6)
    aws_ebs_volume_encryption.id: aws_ebs_volume_encryption,
    aws_cifs_access_restricted_to_trusted_networks.id: aws_cifs_access_restricted_to_trusted_networks,
    aws_ipv4_remote_administration_ports_open_to_internet.id: aws_ipv4_remote_administration_ports_open_to_internet,
    aws_ipv6_remote_administration_ports_open_to_internet.id: aws_ipv6_remote_administration_ports_open_to_internet,
    aws_default_security_group_restricts_traffic.id: aws_default_security_group_restricts_traffic,
    aws_ec2_instances_use_imdsv2.id: aws_ec2_instances_use_imdsv2,
    # Subimage Coverage Rules
    subimage_module_not_configured.id: subimage_module_not_configured,
    subimage_framework_disabled_module_enabled.id: subimage_framework_disabled_module_enabled,
    container_image_not_found.id: container_image_not_found,
    repository_without_slsa_provenance.id: repository_without_slsa_provenance,
    aws_account_not_synced.id: aws_account_not_synced,
    # Security Rules
    compute_instance_exposed.id: compute_instance_exposed,
    aws_rds_automated_backups_disabled.id: aws_rds_automated_backups_disabled,
    database_instance_exposed.id: database_instance_exposed,
    delegation_boundary_modifiable.id: delegation_boundary_modifiable,
    device_malware_protection_gaps.id: device_malware_protection_gaps,
    device_management_gaps.id: device_management_gaps,
    device_security_posture_gaps.id: device_security_posture_gaps,
    device_update_gaps.id: device_update_gaps,
    eol_software.id: eol_software,
    iam_role_external_account_trust.id: iam_role_external_account_trust,
    aws_admin_users_with_access_keys.id: aws_admin_users_with_access_keys,
    identity_administration_privileges.id: identity_administration_privileges,
    identity_mfa_gaps.id: identity_mfa_gaps,
    inactive_user_active_accounts.id: inactive_user_active_accounts,
    kubernetes_control_plane_exposed.id: kubernetes_control_plane_exposed,
    kubernetes_containers_using_raw_block_persistent_storage.id: kubernetes_containers_using_raw_block_persistent_storage,
    kubernetes_internet_exposed_containers_with_writable_persistent_storage.id: kubernetes_internet_exposed_containers_with_writable_persistent_storage,
    missing_mfa_rule.id: missing_mfa_rule,
    object_storage_public.id: object_storage_public,
    policy_administration_privileges.id: policy_administration_privileges,
    public_snapshots.id: public_snapshots,
    pylon_admin_service_accounts.id: pylon_admin_service_accounts,
    tailscale_tailnet_approval_disabled.id: tailscale_tailnet_approval_disabled,
    tailscale_network_flow_logging_disabled.id: tailscale_network_flow_logging_disabled,
    tailscale_device_auto_updates_disabled.id: tailscale_device_auto_updates_disabled,
    tailscale_device_key_expiry_disabled.id: tailscale_device_key_expiry_disabled,
    azure_sql_minimum_tls_below_1_2.id: azure_sql_minimum_tls_below_1_2,
    serverless_workload_exposed.id: serverless_workload_exposed,
    unmanaged_accounts.id: unmanaged_accounts,
    workload_identity_admin_capabilities.id: workload_identity_admin_capabilities,
    cloud_security_product_deactivated.id: cloud_security_product_deactivated,
    guardduty_active_threat.id: guardduty_active_threat,
    aws_security_hub_configuration_gaps.id: aws_security_hub_configuration_gaps,
    malicious_npm_dependencies_shai_hulud.id: malicious_npm_dependencies_shai_hulud,
    unpinned_github_actions.id: unpinned_github_actions,
    github_actions_code_injection.id: github_actions_code_injection,
    github_actions_privileged_untrusted_triggers.id: github_actions_privileged_untrusted_triggers,
    github_actions_compromised_actions.id: github_actions_compromised_actions,
    # NIST AI RMF Rules
    ai_third_party_app_inventory.id: ai_third_party_app_inventory,
    ai_third_party_app_sensitive_scopes.id: ai_third_party_app_sensitive_scopes,
    ai_admin_app_authorizations.id: ai_admin_app_authorizations,
    aibom_agent_inventory.id: aibom_agent_inventory,
    aibom_coverage_gaps.id: aibom_coverage_gaps,
    ai_provider_api_key_hygiene.id: ai_provider_api_key_hygiene,
    # CIS GCP 4.0 Rules
    gcp_default_network_exists.id: gcp_default_network_exists,
    gcp_cloud_dns_dnssec_disabled.id: gcp_cloud_dns_dnssec_disabled,
    gcp_cloud_dns_dnssec_key_signing_uses_rsasha1.id: gcp_cloud_dns_dnssec_key_signing_uses_rsasha1,
    gcp_cloud_dns_dnssec_zone_signing_uses_rsasha1.id: gcp_cloud_dns_dnssec_zone_signing_uses_rsasha1,
    gcp_subnets_without_compliant_vpc_flow_logs.id: gcp_subnets_without_compliant_vpc_flow_logs,
    gcp_unrestricted_ssh_access.id: gcp_unrestricted_ssh_access,
    gcp_unrestricted_rdp_access.id: gcp_unrestricted_rdp_access,
    gcp_instances_using_default_service_account.id: gcp_instances_using_default_service_account,
    gcp_default_service_account_full_cloud_api_scope.id: gcp_default_service_account_full_cloud_api_scope,
    gcp_instances_not_blocking_project_wide_ssh_keys.id: gcp_instances_not_blocking_project_wide_ssh_keys,
    gcp_projects_without_effective_os_login.id: gcp_projects_without_effective_os_login,
    gcp_instances_with_serial_port_access.id: gcp_instances_with_serial_port_access,
    gcp_instances_with_ip_forwarding.id: gcp_instances_with_ip_forwarding,
    gcp_instances_without_shielded_vm_enabled.id: gcp_instances_without_shielded_vm_enabled,
    gcp_kms_keys_without_rotation_policy.id: gcp_kms_keys_without_rotation_policy,
    gcp_compute_instance_public_ips.id: gcp_compute_instance_public_ips,
    gcp_instances_without_confidential_computing_enabled.id: gcp_instances_without_confidential_computing_enabled,
    gcp_bucket_uniform_access_disabled.id: gcp_bucket_uniform_access_disabled,
    gcp_cloudsql_mysql_skip_show_database_not_on.id: gcp_cloudsql_mysql_skip_show_database_not_on,
    gcp_cloudsql_mysql_local_infile_not_off.id: gcp_cloudsql_mysql_local_infile_not_off,
    gcp_cloudsql_postgres_log_error_verbosity_too_permissive.id: gcp_cloudsql_postgres_log_error_verbosity_too_permissive,
    gcp_cloudsql_postgres_log_connections_not_on.id: gcp_cloudsql_postgres_log_connections_not_on,
    gcp_cloudsql_postgres_log_disconnections_not_on.id: gcp_cloudsql_postgres_log_disconnections_not_on,
    gcp_cloudsql_postgres_log_min_messages_below_warning.id: gcp_cloudsql_postgres_log_min_messages_below_warning,
    gcp_cloudsql_postgres_log_min_error_statement_below_error.id: gcp_cloudsql_postgres_log_min_error_statement_below_error,
    gcp_cloudsql_postgres_log_min_duration_statement_not_disabled.id: gcp_cloudsql_postgres_log_min_duration_statement_not_disabled,
    gcp_cloudsql_postgres_pgaudit_not_enabled.id: gcp_cloudsql_postgres_pgaudit_not_enabled,
    gcp_cloudsql_sqlserver_external_scripts_enabled.id: gcp_cloudsql_sqlserver_external_scripts_enabled,
    gcp_cloudsql_sqlserver_cross_db_ownership_chaining_enabled.id: gcp_cloudsql_sqlserver_cross_db_ownership_chaining_enabled,
    gcp_cloudsql_sqlserver_user_connections_limiting.id: gcp_cloudsql_sqlserver_user_connections_limiting,
    gcp_cloudsql_sqlserver_user_options_configured.id: gcp_cloudsql_sqlserver_user_options_configured,
    gcp_cloudsql_sqlserver_remote_access_not_off.id: gcp_cloudsql_sqlserver_remote_access_not_off,
    gcp_cloudsql_sqlserver_trace_flag_3625_not_on.id: gcp_cloudsql_sqlserver_trace_flag_3625_not_on,
    gcp_cloudsql_sqlserver_contained_database_authentication_enabled.id: gcp_cloudsql_sqlserver_contained_database_authentication_enabled,
    gcp_cloudsql_ssl_not_enforced.id: gcp_cloudsql_ssl_not_enforced,
    gcp_cloudsql_authorized_networks_open_to_internet.id: gcp_cloudsql_authorized_networks_open_to_internet,
    gcp_cloudsql_public_ips.id: gcp_cloudsql_public_ips,
    gcp_cloudsql_automated_backups_disabled.id: gcp_cloudsql_automated_backups_disabled,
    gcp_bigquery_datasets_publicly_accessible.id: gcp_bigquery_datasets_publicly_accessible,
    gcp_bigquery_tables_without_cmek.id: gcp_bigquery_tables_without_cmek,
    gcp_bigquery_datasets_without_default_cmek.id: gcp_bigquery_datasets_without_default_cmek,
    # CIS Google Workspace Rules
    googleworkspace_too_few_super_admin_accounts.id: googleworkspace_too_few_super_admin_accounts,
    googleworkspace_too_many_super_admin_accounts.id: googleworkspace_too_many_super_admin_accounts,
    googleworkspace_super_admin_accounts_used_for_daily_admin.id: googleworkspace_super_admin_accounts_used_for_daily_admin,
    googleworkspace_users_without_enforced_2sv.id: googleworkspace_users_without_enforced_2sv,
    googleworkspace_admins_without_enforced_2sv.id: googleworkspace_admins_without_enforced_2sv,
    # DISA Okta IDaaS STIG Rules
    okta_inactive_users_not_disabled.id: okta_inactive_users_not_disabled,
    okta_verify_fips_compliance_not_required.id: okta_verify_fips_compliance_not_required,
    okta_global_session_idle_timeout_too_long.id: okta_global_session_idle_timeout_too_long,
    okta_global_session_lifetime_too_long.id: okta_global_session_lifetime_too_long,
    okta_global_session_persistent_cookies.id: okta_global_session_persistent_cookies,
    okta_global_session_without_network_zones.id: okta_global_session_without_network_zones,
    okta_admin_console_idle_timeout_too_long.id: okta_admin_console_idle_timeout_too_long,
    okta_dashboard_phishing_resistant_not_required.id: okta_dashboard_phishing_resistant_not_required,
    okta_admin_console_phishing_resistant_not_required.id: okta_admin_console_phishing_resistant_not_required,
    okta_admin_console_mfa_not_required.id: okta_admin_console_mfa_not_required,
    okta_dashboard_mfa_not_required.id: okta_dashboard_mfa_not_required,
    okta_password_lockout_threshold_too_high.id: okta_password_lockout_threshold_too_high,
    okta_password_min_length_too_short.id: okta_password_min_length_too_short,
    okta_password_uppercase_not_required.id: okta_password_uppercase_not_required,
    okta_password_lowercase_not_required.id: okta_password_lowercase_not_required,
    okta_password_number_not_required.id: okta_password_number_not_required,
    okta_password_symbol_not_required.id: okta_password_symbol_not_required,
    okta_password_min_age_too_short.id: okta_password_min_age_too_short,
    okta_password_max_age_too_long.id: okta_password_max_age_too_long,
    okta_password_common_password_check_disabled.id: okta_password_common_password_check_disabled,
    okta_password_history_too_short.id: okta_password_history_too_short,
    okta_system_log_not_streamed.id: okta_system_log_not_streamed,
    okta_api_token_without_network_zone.id: okta_api_token_without_network_zone,
    okta_api_token_owned_by_super_admin.id: okta_api_token_owned_by_super_admin,
    okta_anonymizer_blocklist_missing.id: okta_anonymizer_blocklist_missing,
    okta_app_policy_without_network_zones.id: okta_app_policy_without_network_zones,
    # CIS Kubernetes Benchmark v1.12 Rules
    kubernetes_cluster_admin_role_usage.id: kubernetes_cluster_admin_role_usage,
    kubernetes_roles_grant_secret_access.id: kubernetes_roles_grant_secret_access,
    kubernetes_wildcard_roles.id: kubernetes_wildcard_roles,
    kubernetes_roles_grant_pod_creation.id: kubernetes_roles_grant_pod_creation,
    kubernetes_default_service_account_bindings.id: kubernetes_default_service_account_bindings,
    kubernetes_system_masters_group_usage.id: kubernetes_system_masters_group_usage,
    kubernetes_bind_impersonate_escalate_permissions.id: kubernetes_bind_impersonate_escalate_permissions,
    kubernetes_roles_grant_persistent_volume_creation.id: kubernetes_roles_grant_persistent_volume_creation,
    kubernetes_node_proxy_subresource_access.id: kubernetes_node_proxy_subresource_access,
    kubernetes_csr_approval_subresource_access.id: kubernetes_csr_approval_subresource_access,
    kubernetes_webhook_configuration_access.id: kubernetes_webhook_configuration_access,
    kubernetes_service_account_token_creation_access.id: kubernetes_service_account_token_creation_access,
    kubernetes_service_account_tokens_mounted_in_pods.id: kubernetes_service_account_tokens_mounted_in_pods,
    kubernetes_pods_sharing_host_pid_namespace.id: kubernetes_pods_sharing_host_pid_namespace,
    kubernetes_pods_sharing_host_ipc_namespace.id: kubernetes_pods_sharing_host_ipc_namespace,
    kubernetes_pods_sharing_host_network_namespace.id: kubernetes_pods_sharing_host_network_namespace,
    kubernetes_containers_allowing_privilege_escalation.id: kubernetes_containers_allowing_privilege_escalation,
    kubernetes_pods_using_hostpath_volumes.id: kubernetes_pods_using_hostpath_volumes,
    kubernetes_containers_using_hostports.id: kubernetes_containers_using_hostports,
    kubernetes_pods_missing_runtime_default_seccomp.id: kubernetes_pods_missing_runtime_default_seccomp,
    kubernetes_secrets_used_as_environment_variables.id: kubernetes_secrets_used_as_environment_variables,
    kubernetes_pods_running_in_default_namespace.id: kubernetes_pods_running_in_default_namespace,
}
