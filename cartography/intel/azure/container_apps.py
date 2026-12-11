import logging
from typing import Any

import neo4j
from azure.core.exceptions import HttpResponseError
from azure.mgmt.appcontainers import ContainerAppsAPIClient

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.azure.util.common import extract_identity_principal_ids
from cartography.intel.azure.util.tag import transform_tags
from cartography.intel.container_arch import normalize_architecture
from cartography.intel.container_image import image_tag_uri
from cartography.intel.container_image import parse_image_uri
from cartography.intel.dns_utils import normalize_hostname
from cartography.intel.dns_utils import normalize_hostname_values
from cartography.models.azure.container_app import AzureContainerAppSchema
from cartography.models.azure.container_app_container import (
    AzureContainerAppContainerSchema,
)
from cartography.models.azure.tags.container_app_tag import AzureContainerAppTagsSchema
from cartography.util import timeit

from .util.credentials import Credentials

logger = logging.getLogger(__name__)


# ARM returns these when Microsoft.App cannot be used in the subscription. Any
# other error means the listing is incomplete, so it must not reach cleanup.
_PROVIDER_UNAVAILABLE_CODES = frozenset(
    {"DisallowedProvider", "MissingSubscriptionRegistration"},
)


@timeit
def get_container_apps(
    client: ContainerAppsAPIClient, subscription_id: str
) -> list[dict] | None:
    try:
        return [app.as_dict() for app in client.container_apps.list_by_subscription()]
    except HttpResponseError as error:
        if error.error is None or error.error.code not in _PROVIDER_UNAVAILABLE_CODES:
            raise
        logger.warning(
            "Skipping Azure Container Apps for subscription %s: %s",
            subscription_id,
            error,
        )
        return None


@timeit
def get_managed_environments(client: ContainerAppsAPIClient) -> list[dict]:
    return [env.as_dict() for env in client.managed_environments.list_by_subscription()]


def _environment_internal_by_id(environments: list[dict]) -> dict[str, bool]:
    # ARM does not guarantee the casing of an environment ID to match between
    # the environment and the apps that reference it.
    return {
        env["id"].lower(): bool(
            ((env.get("properties") or {}).get("vnetConfiguration") or {}).get(
                "internal"
            )
        )
        for env in environments
    }


def transform_container_apps(
    apps: list[dict], environments: list[dict]
) -> list[dict[str, Any]]:
    environment_internal = _environment_internal_by_id(environments)
    transformed: list[dict[str, Any]] = []
    for app in apps:
        properties = app.get("properties") or {}
        ingress = (properties.get("configuration") or {}).get("ingress") or {}
        environment_id = properties.get("managedEnvironmentId") or properties.get(
            "environmentId"
        )
        transformed.append(
            {
                "id": app["id"],
                "name": app["name"],
                "location": app.get("location"),
                "tags": app.get("tags"),
                "provisioning_state": properties.get("provisioningState"),
                "running_status": properties.get("runningStatus"),
                "environment_id": environment_id,
                "environment_internal": (
                    environment_internal.get(environment_id.lower())
                    if environment_id
                    else None
                ),
                "workload_profile_name": properties.get("workloadProfileName"),
                "latest_revision_name": properties.get("latestRevisionName"),
                "latest_ready_revision_name": properties.get("latestReadyRevisionName"),
                # An app without ingress has no `ingress` block at all; keep the
                # ingress fields null rather than claiming it is internal.
                "ingress_external": ingress.get("external"),
                "ingress_fqdn": normalize_hostname(ingress.get("fqdn")),
                "ingress_target_port": ingress.get("targetPort"),
                "ingress_transport": ingress.get("transport"),
                "ingress_allow_insecure": ingress.get("allowInsecure"),
                "custom_domains": normalize_hostname_values(
                    domain["name"] for domain in ingress.get("customDomains") or []
                ),
                "outbound_ip_addresses": properties.get("outboundIpAddresses"),
                "identity_principal_ids": extract_identity_principal_ids(
                    app.get("identity"),
                ),
            },
        )
    return transformed


def transform_container_app_containers(apps: list[dict]) -> list[dict[str, Any]]:
    transformed: list[dict[str, Any]] = []
    for app in apps:
        template = (app.get("properties") or {}).get("template") or {}
        declared = [(c, False) for c in template.get("containers") or []] + [
            (c, True) for c in template.get("initContainers") or []
        ]
        for container, init_container in declared:
            image, image_digest = parse_image_uri(container.get("image"))
            resources = container.get("resources") or {}
            transformed.append(
                {
                    "id": f"{app['id']}/{container['name']}",
                    "name": container["name"],
                    "app_id": app["id"],
                    "init_container": init_container,
                    "image": image,
                    "image_digest": image_digest,
                    "image_tag_uri": image_tag_uri(image),
                    "architecture": "amd64",
                    "architecture_normalized": normalize_architecture("amd64"),
                    "architecture_source": "platform_requirement",
                    "os_normalized": "linux",
                    "cpu": resources.get("cpu"),
                    "memory": resources.get("memory"),
                },
            )
    return transformed


@timeit
def load_container_apps(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerAppSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_container_app_containers(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerAppContainerSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_container_app_tags(
    neo4j_session: neo4j.Session,
    apps: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerAppTagsSchema(),
        transform_tags(apps, subscription_id),
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup(neo4j_session: neo4j.Session, common_job_parameters: dict) -> None:
    for schema in (
        AzureContainerAppContainerSchema(),
        AzureContainerAppTagsSchema(),
        AzureContainerAppSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    logger.info("Syncing Azure Container Apps for subscription %s.", subscription_id)
    client = ContainerAppsAPIClient(credentials.credential, subscription_id)
    raw_apps = get_container_apps(client, subscription_id)
    if raw_apps is None:
        return
    environments = get_managed_environments(client) if raw_apps else []
    apps = transform_container_apps(raw_apps, environments)
    containers = transform_container_app_containers(raw_apps)
    load_container_apps(neo4j_session, apps, subscription_id, update_tag)
    load_container_app_containers(
        neo4j_session, containers, subscription_id, update_tag
    )
    load_container_app_tags(neo4j_session, apps, subscription_id, update_tag)
    cleanup(neo4j_session, common_job_parameters)
