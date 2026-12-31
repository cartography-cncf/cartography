import logging
from typing import Any

import neo4j
from azure.core.exceptions import HttpResponseError
from azure.core.exceptions import ResourceNotFoundError
from azure.core.exceptions import ServiceRequestError
from azure.core.exceptions import ServiceResponseError
from azure.mgmt.containerinstance import ContainerInstanceManagementClient

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.container_arch import normalize_os
from cartography.intel.container_image import image_tag_uri
from cartography.intel.container_image import parse_image_uri
from cartography.models.azure.container_instance import AzureContainerInstanceSchema
from cartography.util import timeit

from .util.credentials import Credentials

logger = logging.getLogger(__name__)


# ARM returns these when Microsoft.ContainerInstance cannot be used in the
# subscription. Any other error means the listing failed, and it must not reach
# cleanup as an empty subscription.
_PROVIDER_UNAVAILABLE_CODES = frozenset(
    {"DisallowedProvider", "MissingSubscriptionRegistration"},
)


def list_container_groups(
    client: ContainerInstanceManagementClient, subscription_id: str
) -> list[dict] | None:
    """The subscription's container groups, or None when the provider is unavailable."""
    try:
        return [group.as_dict() for group in client.container_groups.list()]
    except HttpResponseError as error:
        if error.error is None or error.error.code not in _PROVIDER_UNAVAILABLE_CODES:
            raise
        logger.warning(
            "Skipping Azure Container Instances for subscription %s: %s",
            subscription_id,
            error,
        )
        return None


def _resource_group(resource_id: str) -> str:
    parts = resource_id.split("/")
    return parts[[part.lower() for part in parts].index("resourcegroups") + 1]


class _GroupReadFailed(Exception):
    pass


def _with_instance_view(
    client: ContainerInstanceManagementClient, group: dict
) -> dict | None:
    # The list response leaves out each container's instance view, which holds
    # its runtime state, so read the group itself. None means it was deleted
    # since the listing.
    try:
        return client.container_groups.get(
            _resource_group(group["id"]), group["name"]
        ).as_dict()
    except ResourceNotFoundError:
        return None
    except (HttpResponseError, ServiceRequestError, ServiceResponseError) as error:
        logger.warning(
            "Failed to read the instance view of container group %s: %s",
            group["id"],
            error,
        )
        raise _GroupReadFailed from error


@timeit
def get_container_instances(
    credentials: Credentials, subscription_id: str
) -> tuple[list[dict], bool] | None:
    """
    Return the container groups with their instance views, and whether every
    group could be read. A group that couldn't be read is left out, so its
    containers keep what earlier syncs found. Return None when the provider
    is unavailable in the subscription.
    """
    client = ContainerInstanceManagementClient(credentials.credential, subscription_id)
    groups = list_container_groups(client, subscription_id)
    if groups is None:
        return None
    read: list[dict] = []
    complete = True
    for group in groups:
        try:
            detail = _with_instance_view(client, group)
        except _GroupReadFailed:
            complete = False
            continue
        if detail is not None:
            read.append(detail)
    return read, complete


def transform_container_instances(container_groups: list[dict]) -> list[dict]:
    transformed: list[dict[str, Any]] = []
    for group in container_groups:
        group_id = group.get("id")
        os_normalized = normalize_os(group.get("os_type"))
        for container in group.get("containers", []):
            image, image_digest = parse_image_uri(container.get("image"))

            resources = container.get("resources", {})
            requests = resources.get("requests", {})
            limits = resources.get("limits", {})

            # Per-container runtime state lives on instance_view.current_state.state,
            # separate from the container group's provisioning_state.
            instance_view = container.get("instance_view") or {}
            current_state = instance_view.get("current_state") or {}
            state = current_state.get("state")

            transformed.append(
                {
                    "id": f"{group_id}/{container.get('name')}",
                    "name": container.get("name"),
                    "group_id": group_id,
                    "image": image,
                    "image_digest": image_digest,
                    "image_tag_uri": image_tag_uri(image),
                    # ACI does not expose host architecture via its API, and ARM64 support
                    # is not yet GA. All ACI workloads run on amd64 hosts.
                    "architecture": "amd64",
                    "architecture_normalized": "amd64",
                    "architecture_source": "platform_requirement",
                    "os_normalized": os_normalized,
                    "state": state,
                    "cpu_request": requests.get("cpu"),
                    "memory_request_gb": requests.get("memory_in_gb"),
                    "cpu_limit": limits.get("cpu"),
                    "memory_limit_gb": limits.get("memory_in_gb"),
                },
            )
    return transformed


@timeit
def load_container_instances(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerInstanceSchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup_container_instances(
    neo4j_session: neo4j.Session, common_job_parameters: dict
) -> None:
    GraphJob.from_node_schema(
        AzureContainerInstanceSchema(), common_job_parameters
    ).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    credentials: Credentials,
    subscription_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    logger.info(
        f"Syncing Azure Container Instances for subscription {subscription_id}."
    )
    result = get_container_instances(credentials, subscription_id)
    if result is None:
        return
    raw_groups, complete = result
    transformed = transform_container_instances(raw_groups)
    load_container_instances(neo4j_session, transformed, subscription_id, update_tag)
    if complete:
        cleanup_container_instances(neo4j_session, common_job_parameters)
    else:
        logger.warning(
            "Keeping Container Instances from earlier syncs of subscription %s "
            "because some container groups could not be read.",
            subscription_id,
        )
