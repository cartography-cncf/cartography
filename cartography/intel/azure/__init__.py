import logging

import neo4j

from cartography.analysis.azure.analysis import AZURE_COMPUTE_ASSET_EXPOSURE_JOBS
from cartography.analysis.azure.analysis import AZURE_FIREWALL_LB_PROTECTION
from cartography.analysis.azure.analysis import AZURE_LB_EXPOSURE
from cartography.analysis.azure.analysis import AZURE_TAG_REFERENCED_IMAGES
from cartography.config import Config
from cartography.util import run_analysis_job
from cartography.util import run_typed_analysis_job
from cartography.util import timeit

from . import aks
from . import app_service
from . import application_gateways
from . import compute
from . import container_apps
from . import container_instances
from . import container_registry
from . import cosmosdb
from . import data_factory
from . import data_factory_dataset
from . import data_factory_linked_service
from . import data_factory_pipeline
from . import data_lake
from . import event_grid
from . import event_hub
from . import event_hub_namespace
from . import firewall
from . import functions
from . import group_containers
from . import key_vaults
from . import load_balancers
from . import logic_apps
from . import management_groups
from . import monitor
from . import network
from . import permission_relationships
from . import rbac
from . import resource_groups
from . import security_center
from . import sql
from . import storage
from . import subscription
from . import synapse
from . import tenant
from . import workload_identity
from .data_factory_util import AzureDataFactoryTransientError
from .util.common import requested_azure_syncs
from .util.credentials import Authenticator
from .util.credentials import Credentials

logger = logging.getLogger(__name__)

TAG_LINK_SYNCS = frozenset(
    {"container_registry", "container_apps", "container_instances", "functions"},
)


def _sync_data_factory(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    try:
        factories_raw = data_factory.sync_data_factories(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
        linked_services_by_factory = (
            data_factory_linked_service.sync_data_factory_linked_services(
                neo4j_session,
                credentials,
                factories_raw,
                subscription_id,
                update_tag,
                common_job_parameters,
            )
        )
        datasets_by_factory = data_factory_dataset.sync_data_factory_datasets(
            neo4j_session,
            credentials,
            factories_raw,
            linked_services_by_factory,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
        data_factory_pipeline.sync_data_factory_pipelines(
            neo4j_session,
            credentials,
            factories_raw,
            datasets_by_factory,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    except AzureDataFactoryTransientError as error:
        logger.warning(
            "Skipping Azure Data Factory sync after transient API failures "
            "for subscription %s (operation=%s, status_code=%s).",
            subscription_id,
            error.operation,
            error.status_code,
        )


def _sync_one_subscription(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
    requested_syncs: set[str] | None = None,
) -> None:
    def is_requested(resource: str) -> bool:
        return requested_syncs is None or resource in requested_syncs

    if is_requested("compute"):
        compute.sync(
            neo4j_session,
            credentials.credential,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("container_registry"):
        container_registry.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("cosmosdb"):
        cosmosdb.sync(
            neo4j_session,
            credentials.credential,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("app_service"):
        app_service.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("functions"):
        functions.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("container_apps"):
        container_apps.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("event_grid"):
        event_grid.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("logic_apps"):
        logic_apps.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("rbac"):
        rbac.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("workload_identity"):
        # Runs after compute/functions/container_apps (identity principal ids) and rbac (role
        # assignments) so it can join them into the canonical ASSUMES edges.
        workload_identity.sync(
            neo4j_session,
            subscription_id,
            update_tag,
        )
    if is_requested("sql"):
        sql.sync(
            neo4j_session,
            credentials.credential,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("storage"):
        storage.sync(
            neo4j_session,
            credentials.credential,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("resource_groups"):
        resource_groups.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("key_vaults"):
        key_vaults.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("aks"):
        aks.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("event_hub"):
        namespaces = event_hub_namespace.sync_event_hub_namespaces(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
        event_hub.sync_event_hubs(
            neo4j_session,
            credentials,
            namespaces,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("data_factory"):
        _sync_data_factory(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("data_lake"):
        data_lake.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("network"):
        network.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("container_instances"):
        group_containers.sync_group_containers(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
        container_instances.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("firewall"):
        firewall.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("load_balancers"):
        load_balancers.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("application_gateways"):
        application_gateways.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("synapse"):
        synapse.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("monitor"):
        monitor.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("security_center"):
        security_center.sync(
            neo4j_session,
            credentials,
            subscription_id,
            update_tag,
            common_job_parameters,
        )
    if is_requested("permission_relationships"):
        permission_relationships.sync(
            neo4j_session,
            subscription_id,
            update_tag,
            common_job_parameters,
        )


def _sync_tenant(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    logger.info("Syncing Azure Tenant: %s", credentials.tenant_id)
    tenant.sync(
        neo4j_session,
        credentials.tenant_id or "",
        None,
        update_tag,
        common_job_parameters,
    )


def _sync_management_groups(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    update_tag: int,
    common_job_parameters: dict,
) -> list[dict]:
    logger.info("Syncing Azure management groups for tenant: %s", credentials.tenant_id)
    return management_groups.sync(
        neo4j_session,
        credentials,
        credentials.tenant_id or "",
        update_tag,
        common_job_parameters,
    )


def _sync_multiple_subscriptions(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    tenant_id: str,
    subscriptions: list[dict],
    update_tag: int,
    common_job_parameters: dict,
    requested_syncs: set[str] | None = None,
) -> None:
    logger.info("Syncing Azure subscriptions")

    subscription.sync(
        neo4j_session,
        credentials,
        tenant_id,
        subscriptions,
        update_tag,
        common_job_parameters,
    )

    try:
        for sub in subscriptions:
            logger.info(
                "Syncing Azure Subscription with ID '%s'", sub["subscriptionId"]
            )
            common_job_parameters["AZURE_SUBSCRIPTION_ID"] = sub["subscriptionId"]

            _sync_one_subscription(
                neo4j_session,
                credentials,
                sub["subscriptionId"],
                update_tag,
                common_job_parameters,
                requested_syncs,
            )
    finally:
        common_job_parameters.pop("AZURE_SUBSCRIPTION_ID", None)


@timeit
def start_azure_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    common_job_parameters = {
        "UPDATE_TAG": config.update_tag,
        "permission_relationships_file": config.permission_relationships_file,
        "azure_permission_relationships_file": config.azure_permission_relationships_file,
    }

    credentials: Credentials | None
    if config.azure_access_token:
        if config.azure_sp_auth:
            raise ValueError(
                "Azure access token authentication cannot be combined with "
                "Service Principal authentication.",
            )
        credentials = Authenticator().authenticate_access_token(
            config.azure_access_token,
        )
    elif config.azure_sp_auth:
        if not (
            config.azure_tenant_id
            and config.azure_client_id
            and config.azure_client_secret
        ):
            raise ValueError(
                "Azure Service Principal authentication requested, but tenant ID, client ID, "
                "and client secret were not all provided.",
            )

        credentials = Authenticator().authenticate_sp(
            config.azure_tenant_id,
            config.azure_client_id,
            config.azure_client_secret,
        )
    else:
        credentials = Authenticator().authenticate_cli()

    if not credentials:
        raise RuntimeError(
            "Azure authentication failed. Ensure Azure CLI login or Service Principal credentials are configured.",
        )

    common_job_parameters["TENANT_ID"] = credentials.tenant_id
    requested_syncs = requested_azure_syncs(config)
    if requested_syncs is not None:
        logger.info(
            "Azure selective sync enabled for: %s", ", ".join(sorted(requested_syncs))
        )
    sync_management_groups = (
        requested_syncs is None or "management_groups" in requested_syncs
    )

    _sync_tenant(
        neo4j_session,
        credentials,
        config.update_tag,
        common_job_parameters,
    )
    # IMPORTANT: Azure hierarchy cleanup is deferred like GCP hierarchy cleanup.
    # The upper hierarchy is tenant -> management groups -> subscriptions, while
    # subscription-contained resources are owned by AzureSubscription. Load the
    # current management groups and subscriptions first, then clean stale
    # subscriptions before stale management groups so parent cleanup does not
    # orphan child resources or hierarchy edges. If management-group enumeration
    # fails, skip management-group cleanup for this run to preserve prior data.
    management_groups_synced = False
    management_group_data: list[dict] = []
    if sync_management_groups:
        try:
            management_group_data = _sync_management_groups(
                neo4j_session,
                credentials,
                config.update_tag,
                common_job_parameters,
            )
            management_groups_synced = True
        except RuntimeError as e:
            logger.warning(
                "Skipping Azure management groups sync. Details: %s",
                e,
            )
    if credentials.tenant_id:
        if config.azure_sync_all_subscriptions:
            subscriptions = subscription.get_all_azure_subscriptions(credentials)

        else:
            sub_id_to_sync = config.azure_subscription_id or credentials.subscription_id
            subscriptions = subscription.get_current_azure_subscription(
                credentials,
                sub_id_to_sync,
            )

        if not subscriptions:
            raise RuntimeError(
                "No Azure subscriptions found. Ensure the credentials have access to at least one subscription.",
            )

        _sync_multiple_subscriptions(
            neo4j_session,
            credentials,
            credentials.tenant_id,
            subscriptions,
            config.update_tag,
            common_job_parameters,
            requested_syncs,
        )
        if management_groups_synced:
            rbac.sync_management_group_role_assignments_for_management_groups(
                neo4j_session,
                credentials,
                management_group_data,
                subscriptions[0]["subscriptionId"],
                config.update_tag,
                common_job_parameters,
            )
            logger.debug("Running deferred Azure management group cleanup")
            management_groups.cleanup(
                neo4j_session,
                common_job_parameters,
                cascade_delete=True,
            )

        for job in AZURE_COMPUTE_ASSET_EXPOSURE_JOBS:
            run_typed_analysis_job(job, neo4j_session, common_job_parameters)

        # DEPRECATED: compatibility migration that swaps the AzureContainerInstance
        # and AzureGroupContainer labels so AzureContainerInstance now labels the
        # individual container and AzureGroupContainer labels the group. Remove in
        # v1.0.0.
        run_analysis_job(
            "azure_container_label_swap_migration.json",
            neo4j_session,
            common_job_parameters,
        )

        try:
            for sub in subscriptions:
                common_job_parameters["AZURE_SUBSCRIPTION_ID"] = sub["subscriptionId"]
                run_typed_analysis_job(
                    AZURE_LB_EXPOSURE,
                    neo4j_session,
                    common_job_parameters,
                )
                run_typed_analysis_job(
                    AZURE_FIREWALL_LB_PROTECTION,
                    neo4j_session,
                    common_job_parameters,
                )
                # A workload's own cleanup drops its tag links, so relink
                # whenever the registry or a workload that names its image by
                # tag was synced.
                if requested_syncs is None or requested_syncs & TAG_LINK_SYNCS:
                    run_typed_analysis_job(
                        AZURE_TAG_REFERENCED_IMAGES,
                        neo4j_session,
                        common_job_parameters,
                    )
        finally:
            common_job_parameters.pop("AZURE_SUBSCRIPTION_ID", None)
