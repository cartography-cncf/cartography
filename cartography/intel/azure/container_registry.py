import logging
from typing import Any

import neo4j
from azure.containerregistry import ContainerRegistryClient
from azure.core.exceptions import ClientAuthenticationError
from azure.core.exceptions import HttpResponseError
from azure.core.exceptions import ResourceNotFoundError
from azure.core.exceptions import ServiceRequestError
from azure.mgmt.containerregistry import ContainerRegistryManagementClient

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.azure.util.credentials import Credentials
from cartography.intel.azure.util.tag import transform_tags
from cartography.models.azure.container_registry.image import (
    AzureContainerRegistryImageSchema,
)
from cartography.models.azure.container_registry.image_tag import (
    AzureContainerRegistryImageTagSchema,
)
from cartography.models.azure.container_registry.registry import (
    AzureContainerRegistrySchema,
)
from cartography.models.azure.container_registry.repository import (
    AzureContainerRegistryRepositorySchema,
)
from cartography.models.azure.tags.container_registry_tag import (
    ContainerRegistryTagsSchema,
)
from cartography.util import timeit

logger = logging.getLogger(__name__)

# The registry exchanges an Entra ID token for its own access token and accepts
# an Azure Resource Manager token, so the credential that lists registries (a
# pre-issued ARM token included) can also read their repositories and manifests.
ACR_TOKEN_AUDIENCE = "https://management.azure.com"


@timeit
def get_registries(credentials: Credentials, subscription_id: str) -> list[dict]:
    try:
        client = ContainerRegistryManagementClient(
            credentials.credential, subscription_id
        )
        return [registry.as_dict() for registry in client.registries.list()]
    except (ClientAuthenticationError, HttpResponseError) as e:
        logger.warning(
            "Failed to get container registries for subscription %s: %s",
            subscription_id,
            e,
        )
        return []


def _manifest_attributes(manifests: list[Any]) -> list[dict[str, Any]]:
    # The SDK's ArtifactManifestProperties drops the manifest list references,
    # so keep the generated attributes, which carry them.
    return [manifest.as_dict() for manifest in manifests]


@timeit
def get_repositories(
    credentials: Credentials, login_server: str
) -> list[dict[str, Any]] | None:
    """
    Return each repository in the registry with its manifests, or None when the
    registry's data plane cannot be read (missing AcrPull, private endpoint,
    firewall rule).
    """
    with ContainerRegistryClient(
        f"https://{login_server}",
        credentials.credential,
        audience=ACR_TOKEN_AUDIENCE,
    ) as client:
        try:
            repository_names = list(client.list_repository_names())
        except (
            ClientAuthenticationError,
            HttpResponseError,
            ServiceRequestError,
        ) as e:
            logger.warning(
                "Failed to list repositories in container registry %s: %s",
                login_server,
                e,
            )
            return None

        repositories = []
        for name in repository_names:
            try:
                manifests = list(
                    client.list_manifest_properties(name, cls=_manifest_attributes),
                )
            except ResourceNotFoundError:
                continue
            except HttpResponseError as e:
                logger.warning(
                    "Failed to list manifests in repository %s/%s: %s",
                    login_server,
                    name,
                    e,
                )
                continue
            repositories.append({"name": name, "manifests": manifests})
        return repositories


def transform_registries(registries: list[dict]) -> list[dict]:
    transformed = []
    for registry in registries:
        properties = registry.get("properties") or {}
        policies = properties.get("policies") or {}
        transformed.append(
            {
                "id": registry["id"],
                "name": registry.get("name"),
                "location": registry.get("location"),
                "login_server": properties.get("loginServer"),
                "sku_name": (registry.get("sku") or {}).get("name"),
                "creation_date": properties.get("creationDate"),
                "provisioning_state": properties.get("provisioningState"),
                "admin_user_enabled": properties.get("adminUserEnabled"),
                "anonymous_pull_enabled": properties.get("anonymousPullEnabled"),
                "public_network_access": properties.get("publicNetworkAccess"),
                "network_rule_default_action": (
                    properties.get("networkRuleSet") or {}
                ).get("defaultAction"),
                "network_rule_bypass_options": properties.get(
                    "networkRuleBypassOptions"
                ),
                "data_endpoint_enabled": properties.get("dataEndpointEnabled"),
                "zone_redundancy": properties.get("zoneRedundancy"),
                "encryption_status": (properties.get("encryption") or {}).get("status"),
                "export_policy_status": (policies.get("exportPolicy") or {}).get(
                    "status"
                ),
            }
        )
    return transformed


def transform_repositories(
    registry: dict[str, Any],
    repositories: list[dict[str, Any]],
) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Flatten a registry's repositories into repository, image and tag records.
    An image record is emitted per repository holding the digest, so the image
    links to every repository it is in.
    """
    login_server = registry["login_server"]
    repository_records = []
    image_records = []
    tag_records = []
    for repository in repositories:
        repository_id = f"{login_server}/{repository['name']}"
        repository_records.append(
            {
                "id": repository_id,
                "name": repository["name"],
                "uri": repository_id,
                "location": registry["location"],
                "registry_id": registry["id"],
            }
        )
        for manifest in repository["manifests"]:
            digest = manifest.get("digest")
            if not digest:
                continue
            child_digests = [
                reference["digest"]
                for reference in manifest.get("related_artifacts") or []
                if reference.get("digest")
            ]
            image_records.append(
                {
                    "digest": digest,
                    "uri": f"{repository_id}@{digest}",
                    "type": "manifest_list" if child_digests else "image",
                    "architecture": manifest.get("architecture"),
                    "os": manifest.get("operating_system"),
                    "size_bytes": manifest.get("size"),
                    "created_at": manifest.get("created_on"),
                    "last_updated_at": manifest.get("last_updated_on"),
                    "child_image_digests": child_digests or None,
                    "repository_id": repository_id,
                }
            )
            for tag in manifest.get("tags") or []:
                tag_records.append(
                    {
                        "uri": f"{repository_id}:{tag}",
                        "name": tag,
                        "digest": digest,
                        "repository_id": repository_id,
                    }
                )
    return repository_records, image_records, tag_records


@timeit
def load_registries(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerRegistrySchema(),
        data,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_registry_tags(
    neo4j_session: neo4j.Session,
    registries: list[dict],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ContainerRegistryTagsSchema(),
        transform_tags(registries, subscription_id),
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def load_registry_contents(
    neo4j_session: neo4j.Session,
    repositories: list[dict[str, Any]],
    images: list[dict[str, Any]],
    tags: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AzureContainerRegistryRepositorySchema(),
        repositories,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )
    # Platform images load before manifest lists, so CONTAINS_IMAGE finds a
    # platform image that would otherwise land in a later load batch.
    load(
        neo4j_session,
        AzureContainerRegistryImageSchema(),
        sorted(images, key=lambda image: image["type"] == "manifest_list"),
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )
    load(
        neo4j_session,
        AzureContainerRegistryImageTagSchema(),
        tags,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup(neo4j_session: neo4j.Session, common_job_parameters: dict) -> None:
    for schema in (
        AzureContainerRegistryImageTagSchema(),
        AzureContainerRegistryImageSchema(),
        AzureContainerRegistryRepositorySchema(),
        AzureContainerRegistrySchema(),
        ContainerRegistryTagsSchema(),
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
    logger.info(
        "Syncing Azure Container Registries for subscription %s.", subscription_id
    )
    raw_registries = get_registries(credentials, subscription_id)
    registries = transform_registries(raw_registries)
    load_registries(neo4j_session, registries, subscription_id, update_tag)
    load_registry_tags(neo4j_session, raw_registries, subscription_id, update_tag)

    all_repositories: list[dict] = []
    all_images: list[dict] = []
    all_tags: list[dict] = []
    for registry in registries:
        if not registry["login_server"]:
            continue
        repositories = get_repositories(credentials, registry["login_server"])
        if repositories is None:
            continue
        repository_records, image_records, tag_records = transform_repositories(
            registry, repositories
        )
        all_repositories.extend(repository_records)
        all_images.extend(image_records)
        all_tags.extend(tag_records)

    load_registry_contents(
        neo4j_session,
        all_repositories,
        all_images,
        all_tags,
        subscription_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)
