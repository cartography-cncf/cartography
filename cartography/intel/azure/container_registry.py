import logging
from concurrent.futures import ThreadPoolExecutor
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
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# The registry exchanges an Entra ID token for its own access token. It accepts an
# Azure Resource Manager token unless the registry disables that, so the
# credential that lists registries (a pre-issued ARM token included) can usually
# read their repositories and manifests too.
ARM_TOKEN_AUDIENCE = "https://management.azure.com"
REGISTRY_TOKEN_AUDIENCE = "https://containerregistry.azure.net"

# Requests in flight against one registry's data plane. The Basic tier throttles
# a registry well below what a dozen concurrent clients send.
DATA_PLANE_MAX_WORKERS = 8

MANIFEST_LIST_MEDIA_TYPES = frozenset(
    {
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
    }
)
IMAGE_CONFIG_MEDIA_TYPES = frozenset(
    {
        "application/vnd.oci.image.config.v1+json",
        "application/vnd.docker.container.image.v1+json",
    }
)


# ARM returns these when Microsoft.ContainerRegistry cannot be used in the
# subscription. Any other error means the listing failed and must surface.
_PROVIDER_UNAVAILABLE_CODES = frozenset(
    {"DisallowedProvider", "MissingSubscriptionRegistration"},
)


@timeit
def get_registries(credentials: Credentials, subscription_id: str) -> list[dict] | None:
    client = ContainerRegistryManagementClient(credentials.credential, subscription_id)
    try:
        return [registry.as_dict() for registry in client.registries.list()]
    except HttpResponseError as error:
        if error.error is None or error.error.code not in _PROVIDER_UNAVAILABLE_CODES:
            raise
        logger.warning(
            "Skipping Azure Container Registry for subscription %s: %s",
            subscription_id,
            error,
        )
        return None


def _manifest_attributes(manifests: list[Any]) -> list[dict[str, Any]]:
    # The generated attributes keep architecture and OS as the registry's strings;
    # ArtifactManifestProperties turns the values it knows into enums.
    return [manifest.as_dict() for manifest in manifests]


def _get_manifest(
    client: ContainerRegistryClient,
    login_server: str,
    repository: str,
    digest: str,
) -> dict[str, Any] | None:
    try:
        result = client.get_manifest(repository, digest)
    except (HttpResponseError, ValueError) as e:
        logger.warning(
            "Failed to read manifest %s/%s@%s: %s", login_server, repository, digest, e
        )
        return None
    return {"media_type": result.media_type, "manifest": result.manifest}


def _list_manifests(
    client: ContainerRegistryClient,
    login_server: str,
    repository: str,
) -> tuple[list[dict[str, Any]] | None, bool]:
    """
    The repository's manifests, or None when it can't be listed, and whether
    the listing is trustworthy: a repository deleted since the catalog listed
    it is simply gone, but one the registry refused may still exist.
    """
    try:
        return (
            list(client.list_manifest_properties(repository, cls=_manifest_attributes)),
            True,
        )
    except ResourceNotFoundError:
        return None, True
    except (HttpResponseError, ServiceRequestError) as e:
        logger.warning(
            "Failed to list manifests in repository %s/%s: %s",
            login_server,
            repository,
            e,
        )
        return None, False


@timeit
def get_repositories(
    credentials: Credentials, login_server: str, audience: str
) -> tuple[list[dict[str, Any]], bool] | None:
    """
    Return each repository in the registry with its manifests, and whether
    every repository could be read. Return None when the registry's data plane
    cannot be read at all (a missing role, a private endpoint or firewall rule,
    or a pre-issued ARM token on a registry that refuses one).
    """
    with ContainerRegistryClient(
        f"https://{login_server}",
        credentials.credential,
        audience=audience,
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

        with ThreadPoolExecutor(max_workers=DATA_PLANE_MAX_WORKERS) as executor:
            listed = list(
                executor.map(
                    lambda name: _list_manifests(client, login_server, name),
                    repository_names,
                )
            )
            repositories = [
                {"name": name, "manifests": manifests}
                for name, (manifests, _) in zip(repository_names, listed)
                if manifests is not None
            ]
            # The listing reports neither media type nor the members of a
            # manifest list, and it reports a platform only for images. Read the
            # other manifests once per registry, since a digest's content is the
            # same in every repository that holds it.
            unread = {
                manifest["digest"]: repository["name"]
                for repository in repositories
                for manifest in repository["manifests"]
                if manifest.get("architecture") is None
            }
            contents = dict(
                zip(
                    unread,
                    executor.map(
                        lambda item: _get_manifest(
                            client, login_server, item[1], item[0]
                        ),
                        unread.items(),
                    ),
                )
            )

    for repository in repositories:
        for manifest in repository["manifests"]:
            content = contents.get(manifest["digest"])
            if content is not None:
                manifest.update(content)
    return repositories, all(trustworthy for _, trustworthy in listed)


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
                "arm_token_auth_status": (
                    policies.get("azureADAuthenticationAsArmPolicy") or {}
                ).get("status"),
                "role_assignment_mode": properties.get("roleAssignmentMode"),
            }
        )
    return transformed


def _is_attestation(platform: dict[str, Any], annotations: dict[str, Any]) -> bool:
    return (
        platform.get("architecture") == "unknown" and platform.get("os") == "unknown"
    ) or annotations.get("vnd.docker.reference.type") == "attestation-manifest"


def _image_type(manifest: dict[str, Any]) -> str:
    if manifest.get("media_type") in MANIFEST_LIST_MEDIA_TYPES:
        return "manifest_list"
    platform = {
        "architecture": manifest.get("architecture"),
        "os": manifest.get("operating_system"),
    }
    if _is_attestation(platform, {}):
        return "attestation"
    if platform["architecture"] is not None:
        return "image"
    config = (manifest.get("manifest") or {}).get("config") or {}
    if config.get("mediaType") in IMAGE_CONFIG_MEDIA_TYPES:
        return "image"
    return "artifact"


def _platform_image_digests(manifest: dict[str, Any]) -> list[str]:
    return [
        entry["digest"]
        for entry in (manifest.get("manifest") or {}).get("manifests") or []
        if not _is_attestation(
            entry.get("platform") or {}, entry.get("annotations") or {}
        )
    ]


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
            image_type = _image_type(manifest)
            child_digests = (
                _platform_image_digests(manifest)
                if image_type == "manifest_list"
                else []
            )
            image_records.append(
                {
                    "digest": digest,
                    "uri": f"{repository_id}@{digest}",
                    "type": image_type,
                    "media_type": manifest.get("media_type"),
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
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict,
    contents_complete: bool,
) -> None:
    # Repositories, images and tags are scoped to the subscription, so a
    # registry or repository this run could not read would lose everything it
    # held. Keep them until a run reads every registry in the subscription.
    schemas: tuple[CartographyNodeSchema, ...] = (
        AzureContainerRegistrySchema(),
        ContainerRegistryTagsSchema(),
    )
    if contents_complete:
        schemas = (
            AzureContainerRegistryImageTagSchema(),
            AzureContainerRegistryImageSchema(),
            AzureContainerRegistryRepositorySchema(),
        ) + schemas
    else:
        logger.warning(
            "Keeping container registry repositories, images and tags from earlier "
            "syncs of subscription %s because some registry contents could not "
            "be read.",
            common_job_parameters["AZURE_SUBSCRIPTION_ID"],
        )
    for schema in schemas:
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
    if raw_registries is None:
        return
    registries = transform_registries(raw_registries)
    load_registries(neo4j_session, registries, subscription_id, update_tag)
    load_registry_tags(neo4j_session, raw_registries, subscription_id, update_tag)

    all_repositories: list[dict] = []
    all_images: list[dict] = []
    all_tags: list[dict] = []
    contents_complete = True
    for registry in registries:
        if not registry["login_server"]:
            continue
        audience = (
            REGISTRY_TOKEN_AUDIENCE
            if registry["arm_token_auth_status"] == "disabled"
            else ARM_TOKEN_AUDIENCE
        )
        contents = get_repositories(credentials, registry["login_server"], audience)
        if contents is None:
            contents_complete = False
            continue
        repositories, complete = contents
        contents_complete = contents_complete and complete
        repository_records, image_records, tag_records = transform_repositories(
            registry, repositories
        )
        all_repositories.extend(repository_records)
        all_images.extend(image_records)
        all_tags.extend(tag_records)

    logger.info(
        "Loading %d container registries with %d repositories, %d image records "
        "and %d tags for subscription %s.",
        len(registries),
        len(all_repositories),
        len(all_images),
        len(all_tags),
        subscription_id,
    )
    load_registry_contents(
        neo4j_session,
        all_repositories,
        all_images,
        all_tags,
        subscription_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters, contents_complete)
