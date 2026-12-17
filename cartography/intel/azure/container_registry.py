import json
import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import neo4j
from azure.containerregistry import ContainerRegistryClient
from azure.core.exceptions import ClientAuthenticationError
from azure.core.exceptions import HttpResponseError
from azure.core.exceptions import ResourceNotFoundError
from azure.core.exceptions import ServiceRequestError
from azure.core.exceptions import ServiceResponseError
from azure.mgmt.containerregistry import ContainerRegistryManagementClient

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.azure.util.credentials import Credentials
from cartography.intel.azure.util.tag import transform_tags
from cartography.intel.container_arch import normalize_architecture
from cartography.intel.container_image_layers import build_next_layer_rows
from cartography.intel.container_image_layers import ContainerImageLayerGraphShape
from cartography.intel.container_image_layers import EMPTY_LAYER_DIFF_ID
from cartography.intel.container_image_layers import get_complete_layer_digests
from cartography.intel.container_image_layers import refresh_layer_closures
from cartography.intel.supply_chain import decode_attestation_blob_to_predicate
from cartography.intel.supply_chain import extract_container_parent_image
from cartography.intel.supply_chain import extract_image_invocation_provenance
from cartography.intel.supply_chain import extract_image_source_provenance
from cartography.intel.supply_chain import extract_layers_from_oci_config
from cartography.intel.supply_chain import image_config_label_provenance
from cartography.intel.supply_chain import LABEL_PROVENANCE_VERSION
from cartography.models.azure.container_registry.image import (
    AzureContainerRegistryImageEnrichmentSchema,
)
from cartography.models.azure.container_registry.image import (
    AzureContainerRegistryImageSchema,
)
from cartography.models.azure.container_registry.image_layer import (
    AzureContainerRegistryImageLayerNextRelSchema,
)
from cartography.models.azure.container_registry.image_layer import (
    AzureContainerRegistryImageLayerNodeSchema,
)
from cartography.models.azure.container_registry.image_layer import (
    AzureContainerRegistryImageLayerSchema,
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
IN_TOTO_MEDIA_TYPE = "application/vnd.in-toto+json"
ATTESTATION_REFERENCE_TYPE = "attestation-manifest"
SLSA_PROVENANCE_PREDICATE = "slsa.dev/provenance"

ACR_LAYER_GRAPH = ContainerImageLayerGraphShape(
    image_label="AzureContainerRegistryImage",
    layer_label="AzureContainerRegistryImageLayer",
    scope_label="AzureSubscription",
    scope_properties=("id",),
    has_next=True,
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
    except (
        HttpResponseError,
        ServiceRequestError,
        ServiceResponseError,
        ValueError,
    ) as e:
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
    credentials: Credentials,
    login_server: str,
    audience: str,
    skip_digests: set[str],
) -> tuple[list[dict[str, Any]], bool] | None:
    """
    Return each repository in the registry with its manifests, and whether
    every repository and manifest could be read. A manifest whose read failed
    is marked `read_failed`. A platform image not in `skip_digests` carries
    what the graph keeps of its config and provenance under `supply_chain`, or
    is marked
    `supply_chain_read_failed`. Return None when the registry's data plane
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
            _apply_to_manifests(repositories, contents, "read_failed")
            _apply_to_manifests(
                repositories,
                _read_supply_chains(
                    client, login_server, executor, repositories, skip_digests
                ),
                "supply_chain_read_failed",
            )

    reads_complete = all(content is not None for content in contents.values())
    return repositories, reads_complete and all(t for _, t in listed)


def _apply_to_manifests(
    repositories: list[dict[str, Any]],
    reads: dict[str, dict[str, Any] | None],
    failure_flag: str,
) -> None:
    for repository in repositories:
        for manifest in repository["manifests"]:
            digest = manifest["digest"]
            if digest not in reads:
                continue
            if reads[digest] is None:
                manifest[failure_flag] = True
            else:
                manifest.update(reads[digest])


def _download_json(
    client: ContainerRegistryClient, repository: str, digest: str
) -> dict[str, Any]:
    with client.download_blob(repository, digest) as stream:
        return json.loads(b"".join(stream))


def _read_provenance(
    client: ContainerRegistryClient,
    repository: str,
    attestation: dict[str, Any],
) -> dict[str, Any] | None:
    """
    The SLSA provenance predicate in a BuildKit attestation manifest. The SBOM
    beside it is often a hundred times larger and isn't downloaded.
    """
    for layer in attestation.get("layers") or []:
        predicate_type = (layer.get("annotations") or {}).get(
            "in-toto.io/predicate-type", ""
        )
        if (
            layer.get("mediaType") == IN_TOTO_MEDIA_TYPE
            and SLSA_PROVENANCE_PREDICATE in predicate_type
        ):
            return decode_attestation_blob_to_predicate(
                _download_json(client, repository, layer["digest"])
            )
    return None


def _read_image_supply_chain(
    client: ContainerRegistryClient,
    login_server: str,
    repository_of: dict[str, str],
    manifest: dict[str, Any],
    attestation_digests: list[str],
) -> dict[str, Any] | None:
    """
    Read a platform image's config and the provenance its attestations carry,
    or return None when any read fails, so the image is read again next sync.
    """
    digest = manifest["digest"]
    repository = repository_of[digest]
    try:
        content = (
            manifest.get("manifest") or client.get_manifest(repository, digest).manifest
        )
        config_digest = (content.get("config") or {}).get("digest")
        config = (
            _download_json(client, repository, config_digest) if config_digest else {}
        )
        provenance = None
        for attestation_digest in attestation_digests:
            if attestation_digest not in repository_of:
                continue
            attestation_repository = repository_of[attestation_digest]
            provenance = provenance or _read_provenance(
                client,
                attestation_repository,
                client.get_manifest(
                    attestation_repository, attestation_digest
                ).manifest,
            )
    except (
        HttpResponseError,
        ServiceRequestError,
        ServiceResponseError,
        ValueError,
    ) as e:
        logger.warning(
            "Failed to read the config or provenance of %s/%s@%s: %s",
            login_server,
            repository,
            digest,
            e,
        )
        return None
    return {"supply_chain": _summarize_supply_chain(digest, config, provenance)}


def _read_supply_chains(
    client: ContainerRegistryClient,
    login_server: str,
    executor: ThreadPoolExecutor,
    repositories: list[dict[str, Any]],
    skip_digests: set[str],
) -> dict[str, dict[str, Any] | None]:
    """
    Read the config and provenance of each platform image once per registry,
    skipping the images an earlier sync already read.
    """
    list_entries = _manifest_list_entries(repositories)
    attestation_digests: dict[str, list[str]] = {}
    for digest, entry in list_entries.items():
        annotations = entry.get("annotations") or {}
        attested = annotations.get("vnd.docker.reference.digest")
        if attested and _is_attestation(entry.get("platform") or {}, annotations):
            attestation_digests.setdefault(attested, []).append(digest)

    repository_of: dict[str, str] = {}
    images: dict[str, dict[str, Any]] = {}
    for repository in repositories:
        for manifest in repository["manifests"]:
            digest = manifest["digest"]
            repository_of[digest] = repository["name"]
            if (
                digest not in skip_digests
                and not manifest.get("read_failed")
                and _image_type(manifest, list_entries.get(digest)) == "image"
            ):
                images[digest] = manifest
    return dict(
        zip(
            images,
            executor.map(
                lambda manifest: _read_image_supply_chain(
                    client,
                    login_server,
                    repository_of,
                    manifest,
                    attestation_digests.get(manifest["digest"], []),
                ),
                images.values(),
            ),
        )
    )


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
    ) or annotations.get("vnd.docker.reference.type") == ATTESTATION_REFERENCE_TYPE


def _manifest_list_entries(
    repositories: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Map each digest a manifest list references to its entry in that list. The
    entry's platform and annotations are authoritative: the registry's listing
    reports no variant, and only the annotations say which image an
    attestation is for.
    """
    entries: dict[str, dict[str, Any]] = {}
    for repository in repositories:
        for manifest in repository["manifests"]:
            if manifest.get("media_type") not in MANIFEST_LIST_MEDIA_TYPES:
                continue
            for entry in (manifest.get("manifest") or {}).get("manifests") or []:
                entries.setdefault(entry["digest"], entry)
    return entries


def _image_type(manifest: dict[str, Any], list_entry: dict[str, Any] | None) -> str:
    if manifest.get("media_type") in MANIFEST_LIST_MEDIA_TYPES:
        return "manifest_list"
    if list_entry is not None and _is_attestation(
        list_entry.get("platform") or {}, list_entry.get("annotations") or {}
    ):
        return "attestation"
    platform = {
        "architecture": manifest.get("architecture"),
        "os": manifest.get("operating_system"),
    }
    if _is_attestation(platform, {}):
        return "attestation"
    if platform["architecture"] is not None:
        return "image"
    content = manifest.get("manifest") or {}
    if any(
        layer.get("mediaType") == IN_TOTO_MEDIA_TYPE
        for layer in content.get("layers") or []
    ):
        return "attestation"
    if (content.get("config") or {}).get("mediaType") in IMAGE_CONFIG_MEDIA_TYPES:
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


# Platform images load before what references them: attestations link to the
# image they attest and manifest lists to their platform images, so both must
# find a target that would otherwise land in a later load batch.
_LOAD_ORDER = {"attestation": 1, "manifest_list": 2}


def _image_record(
    manifest: dict[str, Any],
    list_entry: dict[str, Any] | None,
    repository_id: str,
    digest: str,
) -> dict[str, Any]:
    image_type = _image_type(manifest, list_entry)
    entry_platform = (list_entry or {}).get("platform") or {}
    annotations = (list_entry or {}).get("annotations") or {}
    architecture = manifest.get("architecture") or entry_platform.get("architecture")
    is_attestation = image_type == "attestation"
    return {
        "digest": digest,
        "uri": f"{repository_id}@{digest}",
        "type": image_type,
        "media_type": manifest.get("media_type"),
        "architecture": (
            normalize_architecture(architecture) if architecture is not None else None
        ),
        "os": manifest.get("operating_system") or entry_platform.get("os"),
        "variant": entry_platform.get("variant"),
        "attestation_type": (
            annotations.get("vnd.docker.reference.type") if is_attestation else None
        ),
        "attests_digest": (
            annotations.get("vnd.docker.reference.digest") if is_attestation else None
        ),
        "size_bytes": manifest.get("size"),
        "created_at": manifest.get("created_on"),
        "last_updated_at": manifest.get("last_updated_on"),
        "child_image_digests": (
            _platform_image_digests(manifest) or None
            if image_type == "manifest_list"
            else None
        ),
        "repository_id": repository_id,
    }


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
    list_entries = _manifest_list_entries(repositories)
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
            # Its type is unknown without the manifest, so leave the node from
            # earlier syncs as it was rather than write a guess.
            if not manifest.get("read_failed"):
                image_records.append(
                    _image_record(
                        manifest, list_entries.get(digest), repository_id, digest
                    )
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


def _summarize_supply_chain(
    digest: str,
    config: dict[str, Any],
    predicate: dict[str, Any] | None,
) -> dict[str, Any]:
    """
    The image record and layer commands the graph keeps of a platform image's
    config and provenance. The documents are dropped once read: a registry's
    configs and BuildKit provenance, which can carry the whole build
    definition, are held until the registry loads and can exceed the sync's
    memory.
    """
    diff_ids, history = extract_layers_from_oci_config(config)
    # An empty layer, such as one from ENV or WORKDIR, has no diff_id. Images
    # built on the same base repeat its layers' commands, so interning holds one
    # copy of each until the registry loads.
    commands = [
        sys.intern(entry["created_by"]) if entry["created_by"] else None
        for entry in history
        if not entry["empty_layer"]
    ]
    return {
        "record": _supply_chain_record(digest, config, predicate, diff_ids),
        "layer_commands": commands,
    }


def _supply_chain_record(
    digest: str,
    config: dict[str, Any],
    predicate: dict[str, Any] | None,
    diff_ids: list[str],
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "digest": digest,
        "layer_diff_ids": diff_ids,
        "head_layer_diff_id": diff_ids[0] if diff_ids else None,
        "tail_layer_diff_id": diff_ids[-1] if diff_ids else None,
        **image_config_label_provenance(config),
    }
    if not predicate:
        return record
    source = extract_image_source_provenance(predicate)
    if source.get("source_uri"):
        # The attestation records the build itself, while a base image may have
        # set the labels, so label values aren't mixed in. A label's folder
        # still applies when it is inside the attested repository.
        path_uri = record.get("source_path_uri")
        record.update(
            {
                "source_revision": None,
                "source_file": None,
                "source_path_uri": (
                    path_uri
                    if path_uri and path_uri.startswith(f"{source['source_uri']}/")
                    else None
                ),
                **source,
            }
        )
    record.update(extract_image_invocation_provenance(predicate))
    parent = extract_container_parent_image(predicate)
    if parent:
        record.update(parent, from_attestation=True)
    return record


def _add_layer_records(
    diff_ids: list[str],
    commands: list[str | None],
    layers_by_diff_id: dict[str, dict[str, Any]],
) -> None:
    # A layer node is shared by every image built on it, so it holds only what
    # its diff_id fixes, not the compressed digest one image's manifest gives it.
    for index, diff_id in enumerate(diff_ids):
        layer = layers_by_diff_id.setdefault(
            diff_id,
            {
                "diff_id": diff_id,
                "is_empty": diff_id == EMPTY_LAYER_DIFF_ID,
                "history": commands[index] if index < len(commands) else None,
                "next_diff_ids": [],
            },
        )
        if (
            index + 1 < len(diff_ids)
            and diff_ids[index + 1] not in layer["next_diff_ids"]
        ):
            layer["next_diff_ids"].append(diff_ids[index + 1])


def transform_image_supply_chains(
    repositories: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """
    Return the layer and provenance record of each platform image read this
    sync, the layers they share, and whether every image that needed a read
    got one.
    """
    images: dict[str, dict[str, Any]] = {}
    layers_by_diff_id: dict[str, dict[str, Any]] = {}
    complete = True
    for repository in repositories:
        for manifest in repository["manifests"]:
            complete = complete and not manifest.get("supply_chain_read_failed")
            digest = manifest["digest"]
            supply_chain = manifest.get("supply_chain")
            if supply_chain is None or digest in images:
                continue
            record = supply_chain["record"]
            images[digest] = record
            _add_layer_records(
                record["layer_diff_ids"],
                supply_chain["layer_commands"],
                layers_by_diff_id,
            )
    return list(images.values()), list(layers_by_diff_id.values()), complete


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
    load(
        neo4j_session,
        AzureContainerRegistryImageSchema(),
        sorted(images, key=lambda image: _LOAD_ORDER.get(image["type"], 0)),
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
def load_image_supply_chains(
    neo4j_session: neo4j.Session,
    images: list[dict[str, Any]],
    layers: list[dict[str, Any]],
    subscription_id: str,
    update_tag: int,
) -> None:
    # Layers load first so the images' HAS_LAYER, HEAD and TAIL edges resolve.
    load(
        neo4j_session,
        AzureContainerRegistryImageLayerNodeSchema(),
        layers,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )
    load(
        neo4j_session,
        AzureContainerRegistryImageLayerNextRelSchema(),
        build_next_layer_rows(layers),
        lastupdated=update_tag,
    )
    load(
        neo4j_session,
        AzureContainerRegistryImageEnrichmentSchema(),
        images,
        lastupdated=update_tag,
        AZURE_SUBSCRIPTION_ID=subscription_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict,
    contents_complete: bool,
    supply_chains_complete: bool,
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
        # An image whose config read failed keeps the layers an earlier sync
        # loaded until it is read again.
        if supply_chains_complete:
            schemas = (
                AzureContainerRegistryImageEnrichmentSchema(),
                AzureContainerRegistryImageLayerSchema(),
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

    # An image whose layers and provenance an earlier sync loaded is not read
    # again: its digest fixes its config and attestations.
    read_digests = get_complete_layer_digests(
        neo4j_session,
        ACR_LAYER_GRAPH,
        None,
        {"id": subscription_id},
        min_label_provenance_version=LABEL_PROVENANCE_VERSION,
    )
    all_repositories: list[dict] = []
    all_images: list[dict] = []
    all_tags: list[dict] = []
    all_supply_chains: list[dict] = []
    all_layers: list[dict] = []
    contents_complete = True
    supply_chains_complete = True
    for registry in registries:
        if not registry["login_server"]:
            continue
        audience = (
            REGISTRY_TOKEN_AUDIENCE
            if registry["arm_token_auth_status"] == "disabled"
            else ARM_TOKEN_AUDIENCE
        )
        contents = get_repositories(
            credentials, registry["login_server"], audience, read_digests
        )
        if contents is None:
            contents_complete = False
            continue
        repositories, complete = contents
        contents_complete = contents_complete and complete
        repository_records, image_records, tag_records = transform_repositories(
            registry, repositories
        )
        supply_chains, layers, complete = transform_image_supply_chains(repositories)
        supply_chains_complete = supply_chains_complete and complete
        all_repositories.extend(repository_records)
        all_images.extend(image_records)
        all_tags.extend(tag_records)
        all_supply_chains.extend(supply_chains)
        all_layers.extend(layers)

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
    logger.info(
        "Loading layers and provenance of %d images read for subscription %s.",
        len(all_supply_chains),
        subscription_id,
    )
    load_image_supply_chains(
        neo4j_session, all_supply_chains, all_layers, subscription_id, update_tag
    )
    # Only the images still in a registry are refreshed, so cleanup removes the
    # layers of deleted ones.
    refresh_layer_closures(
        neo4j_session,
        ACR_LAYER_GRAPH,
        read_digests & {image["digest"] for image in all_images},
        {"id": subscription_id},
        update_tag,
    )
    cleanup(
        neo4j_session,
        common_job_parameters,
        contents_complete,
        supply_chains_complete,
    )
