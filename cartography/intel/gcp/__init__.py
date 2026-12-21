import logging
from collections import namedtuple
from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import NamedTuple
from typing import Optional
from typing import Set

import neo4j
from google.auth.credentials import Credentials as GoogleCredentials
from google.cloud.asset_v1 import AssetServiceClient
from googleapiclient.discovery import HttpError
from googleapiclient.discovery import Resource

from cartography.analysis.gcp.analysis import GCP_BUCKET_PUBLIC_PROJECTION
from cartography.analysis.gcp.analysis import GCP_COMPUTE_CLOUDRUN_EXPOSURE
from cartography.analysis.gcp.analysis import GCP_COMPUTE_EXPOSURE_JOBS
from cartography.analysis.gcp.analysis import GCP_COMPUTE_INSTANCE_VPC_ANALYSIS
from cartography.analysis.gcp.analysis import GCP_GKE_ASSET_EXPOSURE
from cartography.analysis.gcp.analysis import GCP_GKE_BASIC_AUTH
from cartography.analysis.gcp.analysis import GCP_LB_EXPOSURE
from cartography.client.core.tx import read_list_of_values_tx
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.intel.gcp import apikeys
from cartography.intel.gcp import artifact_registry
from cartography.intel.gcp import bigquery_connection
from cartography.intel.gcp import bigquery_dataset
from cartography.intel.gcp import bigquery_routine
from cartography.intel.gcp import bigquery_table
from cartography.intel.gcp import bigtable_app_profile
from cartography.intel.gcp import bigtable_backup
from cartography.intel.gcp import bigtable_cluster
from cartography.intel.gcp import bigtable_instance
from cartography.intel.gcp import bigtable_table
from cartography.intel.gcp import cai
from cartography.intel.gcp import cloud_sql_backup_config
from cartography.intel.gcp import cloud_sql_database
from cartography.intel.gcp import cloud_sql_instance
from cartography.intel.gcp import cloud_sql_user
from cartography.intel.gcp import compute
from cartography.intel.gcp import dns
from cartography.intel.gcp import gcf
from cartography.intel.gcp import gke
from cartography.intel.gcp import iam
from cartography.intel.gcp import kms
from cartography.intel.gcp import permission_relationships
from cartography.intel.gcp import policy_bindings
from cartography.intel.gcp import secretsmanager
from cartography.intel.gcp import storage
from cartography.intel.gcp import workload_identity
from cartography.intel.gcp.clients import build_asset_client
from cartography.intel.gcp.clients import build_client
from cartography.intel.gcp.clients import get_gcp_credentials
from cartography.intel.gcp.cloudrun import execution as cloudrun_execution
from cartography.intel.gcp.cloudrun import job as cloudrun_job
from cartography.intel.gcp.cloudrun import revision as cloudrun_revision
from cartography.intel.gcp.cloudrun import service as cloudrun_service
from cartography.intel.gcp.cloudrun.util import discover_cloud_run_locations
from cartography.intel.gcp.crm.folders import sync_gcp_folders
from cartography.intel.gcp.crm.orgs import sync_gcp_organizations
from cartography.intel.gcp.crm.projects import sync_gcp_projects
from cartography.intel.gcp.labels import cleanup as cleanup_labels
from cartography.intel.gcp.util import classify_gcp_http_error
from cartography.intel.gcp.util import parse_and_validate_gcp_requested_syncs
from cartography.intel.gcp.util import summarize_gcp_http_error
from cartography.intel.gcp.vertex.datasets import cleanup_vertex_ai_datasets
from cartography.intel.gcp.vertex.datasets import sync_vertex_ai_datasets
from cartography.intel.gcp.vertex.deployed_models import (
    cleanup_vertex_ai_deployed_models,
)
from cartography.intel.gcp.vertex.deployed_models import sync_vertex_ai_deployed_models
from cartography.intel.gcp.vertex.endpoints import cleanup_vertex_ai_endpoints
from cartography.intel.gcp.vertex.endpoints import sync_vertex_ai_endpoints
from cartography.intel.gcp.vertex.feature_groups import cleanup_feature_groups
from cartography.intel.gcp.vertex.feature_groups import sync_feature_groups
from cartography.intel.gcp.vertex.instances import cleanup_workbench_instances
from cartography.intel.gcp.vertex.instances import sync_workbench_instances
from cartography.intel.gcp.vertex.models import cleanup_vertex_ai_models
from cartography.intel.gcp.vertex.models import get_vertex_ai_locations
from cartography.intel.gcp.vertex.models import sync_vertex_ai_models
from cartography.intel.gcp.vertex.training_pipelines import cleanup_training_pipelines
from cartography.intel.gcp.vertex.training_pipelines import sync_training_pipelines
from cartography.models.gcp.crm.folders import GCPFolderSchema
from cartography.models.gcp.crm.organizations import GCPOrganizationSchema
from cartography.models.gcp.crm.projects import GCPProjectSchema
from cartography.util import run_analysis_job
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Mapping of service short names to their full names as in docs. See https://developers.google.com/apis-explorer,
# and https://cloud.google.com/service-usage/docs/reference/rest/v1/services#ServiceConfig
Services = namedtuple(
    "Services",
    "compute storage gke dns iam kms bigtable cai aiplatform cloud_sql gcf secretsmanager artifact_registry cloud_run bigquery bigquery_connection apikeys",
)
service_names = Services(
    compute="compute.googleapis.com",
    storage="storage.googleapis.com",
    gke="container.googleapis.com",
    dns="dns.googleapis.com",
    iam="iam.googleapis.com",
    kms="cloudkms.googleapis.com",
    bigtable="bigtableadmin.googleapis.com",
    cai="cloudasset.googleapis.com",
    aiplatform="aiplatform.googleapis.com",
    cloud_sql="sqladmin.googleapis.com",
    gcf="cloudfunctions.googleapis.com",
    secretsmanager="secretmanager.googleapis.com",
    artifact_registry="artifactregistry.googleapis.com",
    cloud_run="run.googleapis.com",
    bigquery="bigquery.googleapis.com",
    bigquery_connection="bigqueryconnection.googleapis.com",
    apikeys="apikeys.googleapis.com",
)


CleanupFunction = Callable[[neo4j.Session, dict[str, Any]], None]


class _ServiceCleanup(NamedTuple):
    labels: frozenset[str]
    cleanups: tuple[CleanupFunction, ...]


def _label_cleanup(resource_type: str) -> CleanupFunction:
    return lambda neo4j_session, params: cleanup_labels(
        neo4j_session,
        resource_type,
        params,
    )


# The cleanup each module runs at the end of its sync, run on its own when the
# module's API is disabled on a project: the API then lists nothing, so what an
# earlier sync ingested is gone. It runs only while the project still holds one
# of the module's labels, so a project that never used the API costs no writes.
# IAM is not here because a project with the IAM API disabled is read through
# Cloud Asset Inventory instead. Artifact Registry is not here because its
# images and layers are shared across projects and are cleaned up within its
# sync.
_DISABLED_SERVICE_CLEANUPS: dict[str, _ServiceCleanup] = {
    service_names.compute: _ServiceCleanup(
        frozenset(
            {
                "GCPBackendService",
                "GCPCloudArmorPolicy",
                "GCPFirewall",
                "GCPForwardingRule",
                "GCPInstance",
                "GCPInstanceGroup",
                "GCPIpRange",
                "GCPIpRule",
                "GCPNetworkEndpointGroup",
                "GCPNetworkInterface",
                "GCPNetworkTag",
                "GCPNicAccessConfig",
                "GCPSslPolicy",
                "GCPSubnet",
                "GCPTargetHttpsProxy",
                "GCPTargetSslProxy",
                "GCPVpc",
                "GCPVpcPeering",
                "GCPVpnGateway",
                "GCPVpnTunnel",
            }
        ),
        (compute.cleanup_gcp_compute,),
    ),
    service_names.storage: _ServiceCleanup(
        frozenset({"GCPBucket", "GCPBucketLabel"}),
        (_label_cleanup("gcp_bucket"), storage.cleanup_gcp_buckets),
    ),
    service_names.gke: _ServiceCleanup(
        frozenset({"GKECluster", "GKENodePool"}),
        (_label_cleanup("gke_cluster"), gke.cleanup_gke_clusters),
    ),
    service_names.dns: _ServiceCleanup(
        frozenset({"GCPDNSZone", "GCPRecordSet"}),
        (_label_cleanup("dns_zone"), dns.cleanup_dns_records),
    ),
    service_names.kms: _ServiceCleanup(
        frozenset({"GCPCryptoKey", "GCPKeyRing"}),
        (kms.cleanup_kms,),
    ),
    service_names.bigtable: _ServiceCleanup(
        frozenset(
            {
                "GCPBigtableAppProfile",
                "GCPBigtableBackup",
                "GCPBigtableCluster",
                "GCPBigtableInstance",
                "GCPBigtableTable",
            }
        ),
        (
            bigtable_backup.cleanup_bigtable_backups,
            bigtable_app_profile.cleanup_bigtable_app_profiles,
            bigtable_table.cleanup_bigtable_tables,
            bigtable_cluster.cleanup_bigtable_clusters,
            _label_cleanup("bigtable_instance"),
            bigtable_instance.cleanup_bigtable_instances,
        ),
    ),
    service_names.aiplatform: _ServiceCleanup(
        frozenset(
            {
                "GCPVertexAIDataset",
                "GCPVertexAIDeployedModel",
                "GCPVertexAIEndpoint",
                "GCPVertexAIFeatureGroup",
                "GCPVertexAIModel",
                "GCPVertexAITrainingPipeline",
                "GCPVertexAIWorkbenchInstance",
            }
        ),
        (
            cleanup_vertex_ai_deployed_models,
            cleanup_vertex_ai_endpoints,
            cleanup_vertex_ai_models,
            cleanup_workbench_instances,
            cleanup_training_pipelines,
            cleanup_feature_groups,
            cleanup_vertex_ai_datasets,
        ),
    ),
    service_names.cloud_sql: _ServiceCleanup(
        frozenset(
            {
                "GCPCloudSQLAuthorizedNetwork",
                "GCPCloudSQLBackupConfiguration",
                "GCPCloudSQLDatabase",
                "GCPCloudSQLInstance",
                "GCPCloudSQLUser",
            }
        ),
        (
            cloud_sql_backup_config.cleanup_sql_backup_configs,
            cloud_sql_user.cleanup_sql_users,
            cloud_sql_database.cleanup_sql_databases,
            _label_cleanup("cloud_sql_instance"),
            cloud_sql_instance.cleanup_sql_instances,
        ),
    ),
    service_names.gcf: _ServiceCleanup(
        frozenset({"GCPCloudFunction"}),
        (_label_cleanup("cloud_function"), gcf.cleanup_gcp_cloud_functions),
    ),
    service_names.secretsmanager: _ServiceCleanup(
        frozenset({"GCPSecretManagerSecret", "GCPSecretManagerSecretVersion"}),
        (
            _label_cleanup("secret_manager_secret"),
            secretsmanager.cleanup_secret_versions,
            secretsmanager.cleanup_secrets,
        ),
    ),
    service_names.cloud_run: _ServiceCleanup(
        frozenset(
            {
                "GCPCloudRunExecution",
                "GCPCloudRunJob",
                "GCPCloudRunJobContainer",
                "GCPCloudRunRevision",
                "GCPCloudRunService",
                "GCPCloudRunServiceContainer",
            }
        ),
        (
            cloudrun_execution.cleanup_executions,
            cloudrun_revision.cleanup_revisions,
            _label_cleanup("cloud_run_job"),
            cloudrun_job.cleanup_containers,
            cloudrun_job.cleanup_jobs,
            _label_cleanup("cloud_run_service"),
            cloudrun_service.cleanup_containers,
            cloudrun_service.cleanup_services,
        ),
    ),
    service_names.bigquery: _ServiceCleanup(
        frozenset({"GCPBigQueryDataset", "GCPBigQueryRoutine", "GCPBigQueryTable"}),
        (
            bigquery_routine.cleanup_bigquery_routines,
            bigquery_table.cleanup_bigquery_tables,
            bigquery_dataset.cleanup_bigquery_datasets,
        ),
    ),
    service_names.bigquery_connection: _ServiceCleanup(
        frozenset({"GCPBigQueryConnection"}),
        (bigquery_connection.cleanup_bigquery_connections,),
    ),
    service_names.apikeys: _ServiceCleanup(
        frozenset({"GCPApiKey"}),
        (apikeys.cleanup_api_keys,),
    ),
}


class GCPProjectResourcesSyncResult(NamedTuple):
    policy_bindings_cleanup_safe: bool
    policy_bindings_cleanup_skip_reason: str | None = None


def _services_enabled_on_project(
    serviceusage: Resource,
    project_id: str,
) -> Set[str] | None:
    """
    Return a list of all Google API services that are enabled on the given project ID.
    See https://cloud.google.com/service-usage/docs/reference/rest/v1/services/list for data shape.
    :param serviceusage: the serviceusage resource provider. See https://cloud.google.com/service-usage/docs/overview.
    :param project_id: The project ID number to sync.  See  the `projectId` field in
    https://cloud.google.com/resource-manager/reference/rest/v1/projects
    :return: The services enabled on the project, or None when they could not be listed
    """
    try:
        req = serviceusage.services().list(
            parent=f"projects/{project_id}",
            filter="state:ENABLED",
        )
        services = set()
        while req is not None:
            res = req.execute()
            if "services" in res:
                services.update({svc["config"]["name"] for svc in res["services"]})
            req = serviceusage.services().list_next(
                previous_request=req,
                previous_response=res,
            )
        return services
    except HttpError as http_error:
        category = classify_gcp_http_error(http_error)
        # This is set to log-level `info` because Google creates many projects under the hood that cartography cannot
        # audit (e.g. adding a script to a Google spreadsheet causes a project to get created) and we don't need to emit
        # a warning for these projects.
        logger.info(
            "HttpError when trying to get enabled services on project %s (%s). %s Skipping.",
            project_id,
            category,
            summarize_gcp_http_error(http_error),
        )
        # None, not an empty set: a project whose services could not be listed
        # keeps its data, while one that lists none has every API disabled.
        return None


def _cleanup_disabled_services(
    neo4j_session: neo4j.Session,
    services: Set[str],
    project_id: str,
    common_job_parameters: Dict,
) -> None:
    labels_in_graph = set(
        neo4j_session.execute_read(
            read_list_of_values_tx,
            """
            MATCH (:GCPProject {id: $project_id})-[:RESOURCE]->(n)
            UNWIND labels(n) AS label
            WITH DISTINCT label
            WHERE label IN $labels
            RETURN label
            """,
            project_id=project_id,
            labels=sorted(
                set().union(*(_DISABLED_SERVICE_CLEANUPS[s].labels for s in services))
            ),
        )
    )
    stale = sorted(
        s for s in services if _DISABLED_SERVICE_CLEANUPS[s].labels & labels_in_graph
    )
    if not stale:
        return
    logger.info(
        "APIs disabled on project %s: %s. Removing their resources from the graph.",
        project_id,
        ", ".join(stale),
    )
    # Modules name the project parameter of their cleanup jobs differently.
    params = {
        **common_job_parameters,
        "PROJECT_ID": project_id,
        "project_id": project_id,
        "projectId": project_id,
    }
    for service in stale:
        for cleanup in _DISABLED_SERVICE_CLEANUPS[service].cleanups:
            cleanup(neo4j_session, params)


def _sync_project_resources(
    neo4j_session: neo4j.Session,
    projects: List[Dict],
    gcp_update_tag: int,
    common_job_parameters: Dict,
    credentials: GoogleCredentials,
    requested_syncs: Set[str] | None = None,
    org_role_permissions_by_name: dict[str, list[str]] | None = None,
) -> GCPProjectResourcesSyncResult:
    """
    Syncs GCP service-specific resources (Compute, Storage, GKE, DNS, IAM) for each project.
    :param neo4j_session: The Neo4j session
    :param projects: A list of projects containing at minimum a "projectId" field.
    :param gcp_update_tag: The timestamp value to set our new Neo4j nodes with
    :param common_job_parameters: Other parameters sent to Neo4j
    :param credentials: GCP credentials to use for API calls.
    :param requested_syncs: Optional set of resource names to sync. If None, all resources are synced.
    :return: Summary of project resource sync state needed by org-scoped follow-up cleanup.
    """
    logger.info("Syncing resources for %d GCP projects.", len(projects))
    policy_bindings_requested = (
        requested_syncs is None or "policy_bindings" in requested_syncs
    )
    policy_bindings_cleanup_safe = policy_bindings_requested and len(projects) > 0
    policy_bindings_cleanup_skip_reason = (
        "no_projects" if policy_bindings_requested and not projects else None
    )
    inherited_binding_claim_state = policy_bindings.InheritedPolicyBindingClaimState()

    # Cloud Asset Inventory (CAI) clients are lazily initialized and reused across all projects.
    # CAI is used for:
    # 1. Fallback IAM sync when IAM API is disabled on target projects (cai_rest_client)
    # 2. Policy bindings sync (cai_grpc_client)
    #
    # Note: We do NOT explicitly set a quota project for CAI clients. Google's default behavior
    # will use the credential/default project for quota/billing; that project must have CAI
    # enabled and the caller must have the required CAI and Service Usage permissions.
    cai_rest_client: Optional[Resource] = None  # REST client for asset listing
    cai_grpc_client: Optional[AssetServiceClient] = None  # gRPC client for policy APIs
    policy_bindings_permission_ok: Optional[bool] = (
        None  # Track if we have permission for policy bindings
    )

    # Per-project sync across services
    for project in projects:
        project_id = project["projectId"]
        common_job_parameters["PROJECT_ID"] = project_id
        policy_bindings_status: policy_bindings.PolicyBindingsSyncStatus | None = None
        permission_context: (
            permission_relationships.GCPPrincipalPermissionContext | None
        ) = None
        role_permissions_by_name = dict(org_role_permissions_by_name or {})
        listed_services = _services_enabled_on_project(
            build_client("serviceusage", "v1", credentials=credentials),
            project_id,
        )
        enabled_services = listed_services or set()
        disabled_services = (
            set(_DISABLED_SERVICE_CLEANUPS) - listed_services
            if listed_services is not None
            else set()
        )

        # If the user specified --gcp-requested-syncs, filter enabled_services
        # to only include the requested ones. This mirrors the AWS selective sync pattern.
        if requested_syncs is not None:
            requested_service_apis = {
                getattr(service_names, r)
                for r in requested_syncs
                if hasattr(service_names, r)
            }
            enabled_services = enabled_services & requested_service_apis
            disabled_services = disabled_services & requested_service_apis

        if disabled_services:
            _cleanup_disabled_services(
                neo4j_session,
                disabled_services,
                project_id,
                common_job_parameters,
            )

        # Track whether IAM sync succeeded for this project.
        # Only run IAM cleanup if sync succeeded to avoid deleting valid data
        # when both IAM API is disabled and CAI fallback fails.
        iam_sync_succeeded = False
        # Reset per-project: key sync only runs in the IAM API path. The flag
        # is set by iam.sync; default False guards against leaking the flag
        # across projects when this project takes the CAI fallback.
        common_job_parameters["_iam_keys_sync_complete"] = False

        # IAM runs before the resource syncs that attach to service accounts
        # (e.g. compute below) so that the GCPServiceAccount nodes already exist
        # when those modules create their RUNS_AS / RESOURCE edges by matching on
        # service account email. The IAM cleanup still runs at the end of the
        # project, after all consumers, so deletion semantics are unchanged.
        # Caveat: under selective sync (e.g. `--gcp-requested-syncs compute`) IAM
        # may not run in this pass, so the GCPInstance-[:RUNS_AS]->GCPServiceAccount
        # edge is only created for service accounts already present in the graph
        # from a prior full sync.
        if service_names.iam in enabled_services:
            logger.info("Syncing GCP project %s for IAM.", project_id)
            iam_cred = build_client("iam", "v1", credentials=credentials)
            project_roles = iam.sync(
                neo4j_session,
                iam_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )
            role_permissions_by_name.update(
                iam.build_role_permissions_by_name(project_roles)
            )
            iam_sync_succeeded = True

            workload_identity.sync(
                neo4j_session,
                iam_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.compute in enabled_services:
            logger.info("Syncing GCP project %s for Compute.", project_id)
            compute_cred = build_client("compute", "v1", credentials=credentials)
            compute.sync(
                neo4j_session,
                compute_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.storage in enabled_services:
            logger.info("Syncing GCP project %s for Storage.", project_id)
            storage_cred = build_client("storage", "v1", credentials=credentials)
            storage.sync_gcp_buckets(
                neo4j_session,
                storage_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.gke in enabled_services:
            logger.info("Syncing GCP project %s for GKE.", project_id)
            container_cred = build_client("container", "v1", credentials=credentials)
            gke.sync_gke_clusters(
                neo4j_session,
                container_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
                project_number=project.get("projectNumber"),
            )

        if service_names.dns in enabled_services:
            logger.info("Syncing GCP project %s for DNS.", project_id)
            dns_cred = build_client("dns", "v1", credentials=credentials)
            dns.sync(
                neo4j_session,
                dns_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.gcf in enabled_services:
            logger.info("Syncing GCP project %s for Cloud Functions.", project_id)
            gcf_cred = build_client("cloudfunctions", "v1", credentials=credentials)
            gcf.sync(
                neo4j_session,
                gcf_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.kms in enabled_services:
            logger.info("Syncing GCP project %s for KMS.", project_id)
            kms_cred = build_client("cloudkms", "v1", credentials=credentials)
            kms.sync(
                neo4j_session,
                kms_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.iam not in enabled_services and (
            requested_syncs is None or "iam" in requested_syncs
        ):
            # Fallback to Cloud Asset Inventory even if the target project does not have the IAM API enabled.
            # CAI uses the service account's host project for quota by default (no explicit quota project needed).
            # Note: Predefined/org roles are synced at org level via sync_org_iam(); CAI only syncs
            # project-level service accounts and custom roles.
            # Lazily initialize the CAI REST client once and reuse it for all projects.
            if cai_rest_client is None:
                cai_rest_client = build_client(
                    "cloudasset",
                    "v1",
                    credentials=credentials,
                )

            logger.info(
                "IAM API not enabled. Attempting IAM sync for project %s via Cloud Asset Inventory.",
                project_id,
            )
            try:
                project_roles = cai.sync(
                    neo4j_session,
                    cai_rest_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )
                role_permissions_by_name.update(
                    iam.build_role_permissions_by_name(project_roles)
                )
                iam_sync_succeeded = True
            except HttpError as e:
                category = classify_gcp_http_error(e)
                status = getattr(e.resp, "status", None)
                if category in ("forbidden", "api_disabled", "billing_disabled") or (
                    category == "transient" and status == 403
                ):
                    logger.warning(
                        "CAI fallback skipped for project %s: %s. "
                        "Ensure Cloud Asset API is enabled and roles/cloudasset.viewer is granted.",
                        project_id,
                        summarize_gcp_http_error(e),
                    )
                    # Skipping the fallback is intentional: if we cannot see IAM data
                    # via CAI, we must leave iam_sync_succeeded=False so cleanup does
                    # not delete previously ingested IAM resources for this project.
                else:
                    raise
        if service_names.bigtable in enabled_services:
            logger.info(f"Syncing GCP project {project_id} for Bigtable.")
            bigtable_client = build_client(
                "bigtableadmin", "v2", credentials=credentials
            )
            instances_raw = bigtable_instance.sync_bigtable_instances(
                neo4j_session,
                bigtable_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

            if instances_raw is not None:
                clusters_raw = bigtable_cluster.sync_bigtable_clusters(
                    neo4j_session,
                    bigtable_client,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

                bigtable_table.sync_bigtable_tables(
                    neo4j_session,
                    bigtable_client,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

                bigtable_app_profile.sync_bigtable_app_profiles(
                    neo4j_session,
                    bigtable_client,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

                # Always run backup sync when instances_raw is not None.
                # Even if clusters_raw is empty (all instances deleted), we need to
                # run cleanup to remove stale backup nodes.
                bigtable_backup.sync_bigtable_backups(
                    neo4j_session,
                    bigtable_client,
                    clusters_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

        if service_names.aiplatform in enabled_services:
            logger.info(f"Syncing GCP project {project_id} for Vertex AI.")
            aiplatform_client = build_client(
                "aiplatform", "v1", credentials=credentials
            )
            vertex_locations = get_vertex_ai_locations(aiplatform_client, project_id)
            if vertex_locations is None:
                logger.warning(
                    "Skipping shared-location Vertex AI syncs for project %s to preserve existing "
                    "data because Vertex AI location discovery failed.",
                    project_id,
                )
            else:
                logger.info(
                    "Reusing %s cached Vertex AI locations across synced Vertex resources for project %s.",
                    len(vertex_locations),
                    project_id,
                )
                sync_vertex_ai_models(
                    neo4j_session,
                    aiplatform_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    locations=vertex_locations,
                )
                endpoints_raw = sync_vertex_ai_endpoints(
                    neo4j_session,
                    aiplatform_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    locations=vertex_locations,
                )
                # Always run deployed models sync when endpoints sync succeeded.
                # Even if endpoints_raw is empty (no endpoints), we need to
                # run cleanup to remove stale deployed model nodes.
                sync_vertex_ai_deployed_models(
                    neo4j_session,
                    endpoints_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )
            sync_workbench_instances(
                neo4j_session,
                aiplatform_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )
            if vertex_locations is not None:
                sync_training_pipelines(
                    neo4j_session,
                    aiplatform_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    locations=vertex_locations,
                )
                sync_feature_groups(
                    neo4j_session,
                    aiplatform_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    locations=vertex_locations,
                )
                sync_vertex_ai_datasets(
                    neo4j_session,
                    aiplatform_client,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    locations=vertex_locations,
                )

        if service_names.cloud_sql in enabled_services:
            logger.info("Syncing GCP project %s for Cloud SQL.", project_id)
            cloud_sql_cred = build_client(
                "sqladmin", "v1beta4", credentials=credentials
            )

            instances_raw = cloud_sql_instance.sync_sql_instances(
                neo4j_session,
                cloud_sql_cred,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

            if instances_raw is not None:
                cloud_sql_database.sync_sql_databases(
                    neo4j_session,
                    cloud_sql_cred,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

                cloud_sql_user.sync_sql_users(
                    neo4j_session,
                    cloud_sql_cred,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

                cloud_sql_backup_config.sync_sql_backup_configs(
                    neo4j_session,
                    instances_raw,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                )

        if service_names.secretsmanager in enabled_services:
            logger.info("Syncing GCP project %s for Secret Manager.", project_id)
            secretsmanager_client = build_client(
                "secretmanager", "v1", credentials=credentials
            )
            secretsmanager.sync(
                neo4j_session,
                secretsmanager_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.apikeys in enabled_services:
            logger.info("Syncing GCP project %s for API Keys.", project_id)
            apikeys_client = build_client("apikeys", "v2", credentials=credentials)
            apikeys.sync(
                neo4j_session,
                apikeys_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if service_names.artifact_registry in enabled_services:
            logger.info("Syncing GCP project %s for Artifact Registry.", project_id)
            artifact_registry.sync(
                neo4j_session,
                credentials,
                project_id,
                gcp_update_tag,
                common_job_parameters,
                sync_image_layers=(
                    requested_syncs is None
                    or "artifact_registry_image_layers" in requested_syncs
                ),
            )

        if service_names.cloud_run in enabled_services:
            logger.info("Syncing GCP project %s for Cloud Run.", project_id)
            cloud_run_discovery_client = build_client(
                "run",
                "v2",
                credentials=credentials,
            )
            cloud_run_locations = discover_cloud_run_locations(
                cloud_run_discovery_client,
                project_id,
                credentials=credentials,
            )
            if cloud_run_locations is None:
                logger.warning(
                    "Skipping Cloud Run sync for project %s because location discovery failed. "
                    "Preserving existing Cloud Run data.",
                    project_id,
                )
            else:
                cloudrun_service.sync_services(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    cloud_run_locations,
                    credentials,
                )
                cloudrun_revision.sync_revisions(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    cloud_run_locations,
                    credentials,
                )
                cloudrun_job.sync_jobs(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    cloud_run_locations,
                    credentials,
                )
                cloudrun_execution.sync_executions(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    cloud_run_locations,
                    credentials,
                )

        # Build the BigQuery v2 client once — used for datasets/tables/routines
        # and also for location discovery when syncing connections.
        bigquery_client = None
        if service_names.bigquery in enabled_services:
            bigquery_client = build_client(
                "bigquery",
                "v2",
                credentials=credentials,
            )

        if service_names.bigquery_connection in enabled_services:
            logger.info("Syncing GCP project %s for BigQuery connections.", project_id)
            bigquery_conn_client = build_client(
                "bigqueryconnection",
                "v1",
                credentials=credentials,
            )
            bigquery_connection.sync_bigquery_connections(
                neo4j_session,
                bigquery_conn_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
                bigquery_client=bigquery_client,
            )

        datasets_raw = None
        if bigquery_client is not None:
            logger.info("Syncing GCP project %s for BigQuery.", project_id)
            datasets_raw = bigquery_dataset.sync_bigquery_datasets(
                neo4j_session,
                bigquery_client,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        if bigquery_client is not None and datasets_raw is not None:
            bigquery_table.sync_bigquery_tables(
                neo4j_session,
                bigquery_client,
                datasets_raw,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

            bigquery_routine.sync_bigquery_routines(
                neo4j_session,
                bigquery_client,
                datasets_raw,
                project_id,
                gcp_update_tag,
                common_job_parameters,
            )

        # Policy bindings sync uses CAI gRPC client.
        # Runs after all resource modules so that APPLIES_TO matchlinks can find
        # target nodes (secretsmanager, artifact_registry, cloud_run, etc.).
        if policy_bindings_requested:
            if policy_bindings_permission_ok is False:
                policy_bindings_status = (
                    policy_bindings.PolicyBindingsSyncStatus.SKIPPED_PERMISSION_DENIED
                )
            if policy_bindings_status is None:
                # Lazily initialize CAI gRPC client for policy bindings.
                if cai_grpc_client is None:
                    cai_grpc_client = build_asset_client(
                        credentials=credentials,
                    )
                logger.info(
                    "Syncing IAM policies for GCP project %s.",
                    project_id,
                )
                policy_bindings_result = policy_bindings.sync(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    cai_grpc_client,
                    role_permissions_by_name,
                    inherited_binding_claim_state,
                )
                policy_bindings_status = policy_bindings_result.status
                permission_context = policy_bindings_result.permission_context
                # Track if we have permission. Once set to False (permission denied),
                # the outer condition will skip policy_bindings for remaining projects.
                if (
                    policy_bindings_status
                    == policy_bindings.PolicyBindingsSyncStatus.SKIPPED_PERMISSION_DENIED
                ):
                    policy_bindings_permission_ok = False
            if (
                policy_bindings_status
                != policy_bindings.PolicyBindingsSyncStatus.SUCCESS
            ):
                policy_bindings_cleanup_safe = False
                policy_bindings_cleanup_skip_reason = "project_sync_incomplete"

        permission_relationships_requested = (
            requested_syncs is None or "permission_relationships" in requested_syncs
        )
        if permission_relationships_requested:
            if not policy_bindings_requested:
                logger.warning(
                    "Skipping GCP permission relationships for project %s because policy bindings were not requested. "
                    "Permission relationships are calculated from policy bindings in the same sync run.",
                    project_id,
                )
            elif (
                policy_bindings_status
                != policy_bindings.PolicyBindingsSyncStatus.SUCCESS
            ):
                assert policy_bindings_status is not None
                status_label = policy_bindings_status.value.replace("_", " ")
                logger.warning(
                    "Skipping GCP permission relationships for project %s because policy bindings sync was %s. "
                    "Preserving existing permission relationships for this project.",
                    project_id,
                    status_label,
                )
            else:
                assert permission_context is not None
                permission_relationships.sync(
                    neo4j_session,
                    project_id,
                    gcp_update_tag,
                    common_job_parameters,
                    permission_context,
                )

        # Clean up project-level IAM resources (service accounts and project roles)
        # Only run cleanup if IAM sync succeeded to avoid deleting valid data
        # when sync was skipped due to permission issues.
        if iam_sync_succeeded:
            logger.debug(f"Running cleanup for IAM resources in project {project_id}")
            # Only clean up keys when iam.sync ran and every SA's keys were
            # enumerated cleanly. The CAI fallback does not sync keys, so it
            # leaves the flag at False — which correctly preserves any keys
            # ingested by previous IAM-API-path runs.
            if common_job_parameters.get("_iam_keys_sync_complete", False):
                iam.cleanup_service_account_keys(neo4j_session, common_job_parameters)
            else:
                logger.warning(
                    "Skipping GCP service account key cleanup for project %s: "
                    "key enumeration was incomplete or did not run.",
                    project_id,
                )
            iam.cleanup_service_accounts(neo4j_session, common_job_parameters)
            iam.cleanup_project_roles(neo4j_session, common_job_parameters)
        else:
            logger.debug(
                f"Skipping IAM cleanup for project {project_id} - IAM sync did not complete"
            )

        # Scoped analysis jobs - run per project after all syncs.
        # `gcp_compute_exposure` computes node properties (exposed_internet flags).
        # `gcp_lb_exposure` materializes EXPOSE edges for traversal/explanations.
        # We keep them split because they serve different outputs and cleanup scopes.
        for job in GCP_COMPUTE_EXPOSURE_JOBS:
            # Cloud Run exposure reads only Cloud Run service data, so it follows the
            # cloud_run sync; gating it on compute would leave its flags stale.
            required_sync = (
                "cloud_run" if job is GCP_COMPUTE_CLOUDRUN_EXPOSURE else "compute"
            )
            if requested_syncs is None or required_sync in requested_syncs:
                run_typed_analysis_job(job, neo4j_session, common_job_parameters)
        if requested_syncs is None or "compute" in requested_syncs:
            run_typed_analysis_job(
                GCP_LB_EXPOSURE,
                neo4j_session,
                common_job_parameters,
            )

        del common_job_parameters["PROJECT_ID"]

    return GCPProjectResourcesSyncResult(
        policy_bindings_cleanup_safe=policy_bindings_cleanup_safe,
        policy_bindings_cleanup_skip_reason=policy_bindings_cleanup_skip_reason,
    )


@timeit
def start_gcp_ingestion(
    neo4j_session: neo4j.Session,
    config: Config,
    credentials: Optional[GoogleCredentials] = None,
) -> None:
    """
    Starts the GCP ingestion process by initializing Google Application Default Credentials, creating the necessary
    resource objects, listing all GCP organizations and projects available to the GCP identity, and supplying that
    context to all intel modules.
    :param neo4j_session: The Neo4j session
    :param config: A `cartography.config` object
    :param credentials: Optional GCP credentials. If not provided, ADC will be used.
    :return: Nothing
    """
    # Initialize credentials from ADC if not provided. This ensures we have a single
    # credentials object used consistently across all API clients.
    if credentials is None:
        credentials = get_gcp_credentials()
        if credentials is None:
            raise RuntimeError(
                "GCP credentials are not available; cannot start GCP ingestion."
            )

    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "gcp_permission_relationships_file": config.gcp_permission_relationships_file,
    }

    requested_syncs: Set[str] | None = None
    if config.gcp_requested_syncs:
        requested_syncs = set(
            parse_and_validate_gcp_requested_syncs(config.gcp_requested_syncs),
        )
        logger.info(
            "GCP selective sync enabled for: %s", ", ".join(sorted(requested_syncs))
        )

        # Warn if modules are requested without their dependencies
        module_dependencies = {
            "policy_bindings": ["iam"],
            "permission_relationships": ["iam", "policy_bindings"],
            "bigquery_connection": ["bigquery"],
            "artifact_registry_image_layers": ["artifact_registry"],
        }
        for module, dependencies in module_dependencies.items():
            if module in requested_syncs:
                missing_deps = [
                    dep for dep in dependencies if dep not in requested_syncs
                ]
                if missing_deps:
                    logger.warning(
                        "GCP module '%s' is requested without its dependencies %s. "
                        "Some relationships may not be created if the dependency data doesn't exist in Neo4j.",
                        module,
                        missing_deps,
                    )

    # IMPORTANT: We defer cleanup for hierarchical resources (orgs, folders, projects) and run them
    # in reverse order. This prevents orphaned nodes when a parent is deleted.
    # Without this, deleting an org would break its relationships to projects/folders, leaving them
    # disconnected and unable to be cleaned up by their own cleanup jobs.
    #
    # Order of operations:
    # 1. Sync all orgs
    # 2. For each org:
    #    a. Sync folders and projects
    #    b. Sync project resources (with immediate cleanup)
    #    c. Clean up projects and folders for this org
    # 3. Clean up all orgs at the end
    #
    # This ensures children are cleaned up before their parents.

    orgs = sync_gcp_organizations(
        neo4j_session,
        config.update_tag,
        common_job_parameters,
        credentials=credentials,
        excluded_org_ids=config.gcp_excluded_org_ids,
    )

    # Track org cleanup jobs to run at the very end
    org_cleanup_jobs = []

    # Track policy-binding sync state across the org loop to guard analysis jobs
    # that depend on fresh APPLIES_TO edges. The projection runs only if at least
    # one org's policy bindings actually synced (`any_policy_bindings_synced`) AND
    # no org's sync failed (`policy_bindings_sync_failed` stays False). An empty
    # orgs list, a sync that never reaches a successful project, or any failure
    # along the way leaves the gate closed.
    any_policy_bindings_synced = False
    policy_bindings_sync_failed = False

    # For each org, sync its folders and projects (as sub-resources), then ingest per-project services
    for org in orgs:
        org_resource_name = org.get("name", "")  # e.g., organizations/123456789012
        if not org_resource_name or "/" not in org_resource_name:
            logger.error(f"Invalid org resource name: {org_resource_name}")
            continue

        # Store the full resource name for cleanup operations
        common_job_parameters["ORG_RESOURCE_NAME"] = org_resource_name

        # Sync folders under org
        folders = sync_gcp_folders(
            neo4j_session,
            config.update_tag,
            common_job_parameters,
            org_resource_name,
            credentials=credentials,
            excluded_folder_ids=config.gcp_excluded_folder_ids,
        )

        # Sync projects under org and each folder
        projects = sync_gcp_projects(
            neo4j_session,
            org_resource_name,
            folders,
            config.update_tag,
            common_job_parameters,
            credentials=credentials,
            exclude_org_root_projects=config.gcp_exclude_org_root_projects,
        )

        # Sync organization-level IAM (predefined roles + custom org roles) ONCE per org.
        # This is done before project resources so that roles exist when policy bindings are created.
        # Gate behind iam or policy_bindings since these are the only modules that need role nodes.
        if (
            requested_syncs is None
            or "iam" in requested_syncs
            or "policy_bindings" in requested_syncs
        ):
            logger.info(
                f"Syncing organization-level IAM for {org_resource_name}",
            )
            iam_client = build_client("iam", "v1", credentials=credentials)
            org_roles = iam.sync_org_iam(
                neo4j_session,
                iam_client,
                org_resource_name,
                config.update_tag,
                common_job_parameters,
            )
            org_role_permissions_by_name = iam.build_role_permissions_by_name(org_roles)
        else:
            org_role_permissions_by_name = {}

        # Ingest per-project resources (these run their own cleanup immediately since they're leaf nodes)
        project_resources_result = _sync_project_resources(
            neo4j_session,
            projects,
            config.update_tag,
            common_job_parameters,
            credentials=credentials,
            requested_syncs=requested_syncs,
            org_role_permissions_by_name=org_role_permissions_by_name,
        )

        policy_bindings_requested = (
            requested_syncs is None or "policy_bindings" in requested_syncs
        )
        if project_resources_result.policy_bindings_cleanup_safe:
            any_policy_bindings_synced = True
        else:
            policy_bindings_sync_failed = True
        if project_resources_result.policy_bindings_cleanup_safe:
            policy_bindings.cleanup_inherited_policy_bindings(
                neo4j_session,
                common_job_parameters,
                [folder["name"] for folder in folders if folder.get("name")],
            )
        elif policy_bindings_requested:
            if (
                project_resources_result.policy_bindings_cleanup_skip_reason
                == "no_projects"
            ):
                logger.info(
                    "Skipping inherited GCP policy bindings cleanup for %s because "
                    "no GCP projects were discovered. Preserving existing inherited "
                    "policy bindings.",
                    org_resource_name,
                )
            else:
                logger.warning(
                    "Skipping inherited GCP policy bindings cleanup for %s because "
                    "not every project policy bindings sync succeeded. Preserving "
                    "existing inherited policy bindings.",
                    org_resource_name,
                )

        # Clean up org-level roles for this org (after all project resources have been synced)
        if (
            requested_syncs is None
            or "iam" in requested_syncs
            or "policy_bindings" in requested_syncs
        ):
            logger.debug(
                f"Running cleanup for org-level IAM roles in {org_resource_name}"
            )
            iam.cleanup_org_roles(neo4j_session, common_job_parameters)

        # Clean up projects and folders for this org (children before parents).
        # Use cascade_delete=True to also delete orphaned child resources when a
        # project/folder is deleted. This handles the case where a project was deleted
        # between syncs - its resources would otherwise remain as orphans since resource
        # cleanup is scoped to PROJECT_ID and we only sync existing projects.
        logger.debug(f"Running cleanup for projects and folders in {org_resource_name}")
        if config.gcp_excluded_folder_ids or config.gcp_exclude_org_root_projects:
            logger.info(
                "Skipping GCP project cleanup for %s because exclusions make "
                "the project inventory incomplete. Preserving existing projects.",
                org_resource_name,
            )
        else:
            GraphJob.from_node_schema(
                GCPProjectSchema(), common_job_parameters, cascade_delete=True
            ).run(neo4j_session)

        if config.gcp_excluded_folder_ids:
            logger.info(
                "Skipping GCP folder cleanup for %s because exclusions make "
                "the folder inventory incomplete. Preserving existing folders.",
                org_resource_name,
            )
        else:
            GraphJob.from_node_schema(
                GCPFolderSchema(), common_job_parameters, cascade_delete=True
            ).run(neo4j_session)

        # Save org cleanup job for later (with cascade_delete for defense in depth)
        org_cleanup_jobs.append(
            (GCPOrganizationSchema, dict(common_job_parameters), True)
        )

        # Remove org ID from common job parameters after processing
        del common_job_parameters["ORG_RESOURCE_NAME"]

    # Run all org cleanup jobs at the very end, after all children have been cleaned up
    # Use cascade_delete=True to clean up any remaining org children
    logger.info("Running cleanup for GCP organizations")
    for schema_class, params, cascade in org_cleanup_jobs:
        GraphJob.from_node_schema(schema_class(), params, cascade_delete=cascade).run(
            neo4j_session
        )

    # Note: excluded organizations are deliberately NOT pruned here. An
    # exclusion means the org was never inventoried this run, so its existing
    # data is preserved; callers that want deletion can remove it explicitly.

    # Runs once here, after every project and the org cleanup, because whether a
    # digest-keyed GAR image or layer is orphaned depends on every project's links.
    # Running it per project would scan the whole graph once per project.
    if requested_syncs is None or "artifact_registry" in requested_syncs:
        run_analysis_job(
            "gcp_artifact_registry_orphan_cleanup.json",
            neo4j_session,
            common_job_parameters,
        )

    if requested_syncs is None or "compute" in requested_syncs:
        run_analysis_job(
            "gcp_ip_node_label_migration.json",
            neo4j_session,
            common_job_parameters,
        )

        run_typed_analysis_job(
            GCP_COMPUTE_INSTANCE_VPC_ANALYSIS,
            neo4j_session,
            common_job_parameters,
        )

    # DEPRECATED: compatibility migration for legacy role edges. Remove in v1.0.0.
    if requested_syncs is None or "iam" in requested_syncs:
        run_analysis_job(
            "gcp_role_resource_edge_migration.json",
            neo4j_session,
            common_job_parameters,
        )

    # DEPRECATED: compatibility migration for Cloud Run :Container labels. Remove in v1.0.0.
    if requested_syncs is None or "cloud_run" in requested_syncs:
        run_analysis_job(
            "gcp_cloudrun_label_migration.json",
            neo4j_session,
            common_job_parameters,
        )

    if requested_syncs is None or "gke" in requested_syncs:
        run_typed_analysis_job(
            GCP_GKE_ASSET_EXPOSURE,
            neo4j_session,
            common_job_parameters,
        )

        run_typed_analysis_job(
            GCP_GKE_BASIC_AUTH,
            neo4j_session,
            common_job_parameters,
        )

    # Derive `_ont_public` on GCPBucket from ACLs (collected at sync time) and
    # public IAM bindings (collected by the policy_bindings sync). Require storage
    # to have been requested AND policy_bindings to have actually succeeded for
    # every org — otherwise APPLIES_TO edges may be stale (cleanup is skipped on
    # failed binding syncs) and would yield false `_ont_public` values.
    storage_requested = requested_syncs is None or "storage" in requested_syncs
    policy_bindings_requested = (
        requested_syncs is None or "policy_bindings" in requested_syncs
    )
    policy_bindings_fully_synced = (
        any_policy_bindings_synced and not policy_bindings_sync_failed
    )
    if storage_requested and policy_bindings_requested and policy_bindings_fully_synced:
        run_typed_analysis_job(
            GCP_BUCKET_PUBLIC_PROJECTION,
            neo4j_session,
            common_job_parameters,
        )
    elif storage_requested and policy_bindings_requested:
        logger.warning(
            "Skipping GCP bucket _ont_public projection because policy bindings "
            "sync did not succeed for every org (or no orgs were discovered). "
            "Existing _ont_public values remain in place to avoid acting on "
            "stale APPLIES_TO edges."
        )
