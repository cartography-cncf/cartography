import json
import logging
from collections import defaultdict
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
from kubernetes.client.models import V1Container
from kubernetes.client.models import V1Pod

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.kubernetes.nodes import NodePlatform
from cartography.intel.kubernetes.util import format_resource_quantities
from cartography.intel.kubernetes.util import get_controller_owner_reference
from cartography.intel.kubernetes.util import get_epoch
from cartography.intel.kubernetes.util import get_gpu_quantity
from cartography.intel.kubernetes.util import k8s_paginate
from cartography.intel.kubernetes.util import K8sClient
from cartography.models.kubernetes.containers import KubernetesContainerSchema
from cartography.models.kubernetes.pods import KubernetesPodSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


def _claim_id(cluster_name: str, namespace: str, claim_name: str) -> str:
    return f"{cluster_name}/{namespace}/{claim_name}"


def _get_claim_name_by_volume_name(pod: V1Pod) -> dict[str, str]:
    claims = {}
    for volume in pod.spec.volumes or []:
        if volume.persistent_volume_claim and volume.persistent_volume_claim.claim_name:
            claims[volume.name] = volume.persistent_volume_claim.claim_name
        elif volume.ephemeral:
            claims[volume.name] = f"{pod.metadata.name}-{volume.name}"
    return claims


def _container_type(container: Any, declared_as: str) -> str:
    # A native sidecar is an init container with restartPolicy Always: it
    # starts before the app containers and runs for the life of the pod.
    if declared_as == "init" and container.restart_policy == "Always":
        return "sidecar"
    return declared_as


def _pod_spec_containers(pod: V1Pod) -> Iterator[tuple[Any, str]]:
    # Container names are unique across all three lists in a pod, so the
    # container id stays `<pod uid>-<container name>` for every type.
    for container in pod.spec.containers or []:
        yield container, "app"
    for container in getattr(pod.spec, "init_containers", None) or []:
        yield container, _container_type(container, "init")
    for container in getattr(pod.spec, "ephemeral_containers", None) or []:
        yield container, "ephemeral"


def _pod_container_statuses(pod: V1Pod) -> Iterator[Any]:
    if not pod.status:
        return
    for field in (
        "container_statuses",
        "init_container_statuses",
        "ephemeral_container_statuses",
    ):
        yield from getattr(pod.status, field, None) or []


def _extract_pod_containers(
    pod: V1Pod,
    cluster_name: str,
    claim_by_volume_name: dict[str, str],
    node_platform: NodePlatform | None = None,
) -> dict[str, Any]:
    # A PVC volume marked readOnly at the pod level forces every mount of it to
    # read-only, regardless of the container's own volumeMounts[].readOnly.
    read_only_claim_volumes = {
        volume.name
        for volume in pod.spec.volumes or []
        if volume.persistent_volume_claim and volume.persistent_volume_claim.read_only
    }
    containers = dict()
    container: V1Container
    for container, container_type in _pod_spec_containers(pod):
        containers[container.name] = {
            "uid": f"{pod.metadata.uid}-{container.name}",
            "name": container.name,
            "container_type": container_type,
            "image": container.image,
            "namespace": pod.metadata.namespace,
            "pod_id": pod.metadata.uid,
            "image_pull_policy": container.image_pull_policy,
            "architecture_normalized": (
                node_platform.architecture_normalized if node_platform else None
            ),
            "os_normalized": node_platform.os_normalized if node_platform else None,
            "allow_privilege_escalation": None,
            "run_as_non_root": None,
            "run_as_user": None,
            "seccomp_profile_type": None,
            "added_capabilities": [],
            "dropped_capabilities": [],
            "host_ports": [],
            "container_ports": json.dumps([]),
            "container_port_numbers": [],
            "persistent_volume_claim_ids": [],
            "persistent_volume_claim_read_write_ids": [],
            "persistent_volume_claim_mounts": "[]",
            "persistent_volume_claim_device_ids": [],
            "persistent_volume_claim_devices": "[]",
        }

        claim_ids = set()
        read_write_claim_ids = set()
        mount_details = []
        for mount in container.volume_mounts or []:
            claim_name = claim_by_volume_name.get(mount.name)
            if not claim_name:
                continue
            claim_id = _claim_id(cluster_name, pod.metadata.namespace, claim_name)
            claim_ids.add(claim_id)
            read_only = bool(mount.read_only) or mount.name in read_only_claim_volumes
            if not read_only:
                read_write_claim_ids.add(claim_id)
            mount_details.append(
                {
                    "claim_id": claim_id,
                    "claim_name": claim_name,
                    "volume_name": mount.name,
                    "mount_path": mount.mount_path,
                    "read_only": read_only,
                    "sub_path": mount.sub_path,
                    "sub_path_expr": mount.sub_path_expr,
                    "mount_propagation": mount.mount_propagation,
                    "recursive_read_only": getattr(mount, "recursive_read_only", None),
                }
            )
        mount_details.sort(
            key=lambda detail: (
                detail["claim_id"],
                detail["mount_path"],
                detail["volume_name"],
                detail["sub_path"] or "",
                detail["sub_path_expr"] or "",
            )
        )
        containers[container.name]["persistent_volume_claim_ids"] = sorted(claim_ids)
        containers[container.name]["persistent_volume_claim_read_write_ids"] = sorted(
            read_write_claim_ids
        )
        containers[container.name]["persistent_volume_claim_mounts"] = json.dumps(
            mount_details,
            sort_keys=True,
        )

        device_claim_ids = set()
        device_details = []
        for device in getattr(container, "volume_devices", None) or []:
            claim_name = claim_by_volume_name.get(device.name)
            if not claim_name:
                continue
            claim_id = _claim_id(cluster_name, pod.metadata.namespace, claim_name)
            device_claim_ids.add(claim_id)
            device_details.append(
                {
                    "claim_id": claim_id,
                    "claim_name": claim_name,
                    "volume_name": device.name,
                    "device_path": device.device_path,
                }
            )
        device_details.sort(
            key=lambda detail: (
                detail["claim_id"],
                detail["device_path"],
                detail["volume_name"],
            )
        )
        containers[container.name]["persistent_volume_claim_device_ids"] = sorted(
            device_claim_ids
        )
        containers[container.name]["persistent_volume_claim_devices"] = json.dumps(
            device_details,
            sort_keys=True,
        )

        security_context = getattr(container, "security_context", None)
        if security_context:
            containers[container.name]["allow_privilege_escalation"] = getattr(
                security_context, "allow_privilege_escalation", None
            )
            containers[container.name]["run_as_non_root"] = getattr(
                security_context, "run_as_non_root", None
            )
            containers[container.name]["run_as_user"] = getattr(
                security_context, "run_as_user", None
            )

            if getattr(security_context, "seccomp_profile", None):
                containers[container.name]["seccomp_profile_type"] = getattr(
                    security_context.seccomp_profile, "type", None
                )

            if getattr(security_context, "capabilities", None):
                containers[container.name]["added_capabilities"] = sorted(
                    security_context.capabilities.add or []
                )
                containers[container.name]["dropped_capabilities"] = sorted(
                    security_context.capabilities.drop or []
                )

        ports = getattr(container, "ports", None)
        if ports:
            containers[container.name]["host_ports"] = sorted(
                [port.host_port for port in ports if port.host_port is not None]
            )

            # The containerPorts a container *declares* (as opposed to the
            # rarely-used host_ports). containerPort is optional in the pod spec,
            # so an empty list means "declares no ports", NOT a guarantee that the
            # container listens on nothing; a process can bind ports it never
            # declared. Consumers should treat these as declared ports, not proof
            # of the full listening set. Retain the full structured spec as JSON,
            # plus a flat list of TCP/UDP port numbers for querying without parsing
            # JSON. A protocol of None defaults to TCP per the Kubernetes API.
            containers[container.name]["container_ports"] = json.dumps(
                [
                    {
                        "container_port": port.container_port,
                        "protocol": port.protocol,
                        "name": port.name,
                    }
                    for port in ports
                    if port.container_port is not None
                ]
            )
            containers[container.name]["container_port_numbers"] = sorted(
                {
                    port.container_port
                    for port in ports
                    if port.container_port is not None
                    and (port.protocol or "TCP") in ("TCP", "UDP")
                }
            )

        # Extract resource requests and limits
        if container.resources:
            requests = container.resources.requests or {}
            limits = container.resources.limits or {}
            containers[container.name]["resource_requests"] = (
                format_resource_quantities(requests)
            )
            containers[container.name]["resource_limits"] = format_resource_quantities(
                limits
            )
            containers[container.name]["gpu_request"] = get_gpu_quantity(requests)
            containers[container.name]["gpu_limit"] = get_gpu_quantity(limits)
            containers[container.name]["memory_request"] = requests.get("memory")
            containers[container.name]["cpu_request"] = requests.get("cpu")
            containers[container.name]["memory_limit"] = limits.get("memory")
            containers[container.name]["cpu_limit"] = limits.get("cpu")
        else:
            containers[container.name]["resource_requests"] = "{}"
            containers[container.name]["resource_limits"] = "{}"
            containers[container.name]["gpu_request"] = None
            containers[container.name]["gpu_limit"] = None
            containers[container.name]["memory_request"] = None
            containers[container.name]["cpu_request"] = None
            containers[container.name]["memory_limit"] = None
            containers[container.name]["cpu_limit"] = None

    for status in _pod_container_statuses(pod):
        if status.name not in containers:
            continue
        _state = "waiting"
        if status.state.running:
            _state = "running"
        elif status.state.terminated:
            _state = "terminated"
        try:
            image_sha = status.image_id.split("@")[1]
        except IndexError:
            image_sha = None

        containers[status.name]["status_image_id"] = status.image_id
        containers[status.name]["status_image_sha"] = image_sha
        containers[status.name]["status_ready"] = status.ready
        containers[status.name]["status_started"] = status.started
        containers[status.name]["status_state"] = _state
    return containers


def _extract_pod_secrets(pod: V1Pod, cluster_name: str) -> tuple[list[str], list[str]]:
    """
    Extract all secret names referenced by a pod.
    Returns a tuple of (volume_secret_ids, env_secret_ids).
    Each list contains unique secret IDs in the format: {namespace}/{secret_name}
    """
    volume_secrets = set()
    env_secrets = set()
    namespace = pod.metadata.namespace

    # 1. Secrets mounted as volumes
    if pod.spec.volumes:
        for volume in pod.spec.volumes:
            if volume.secret and volume.secret.secret_name:
                volume_secrets.add(
                    f"{cluster_name}/{namespace}/{volume.secret.secret_name}"
                )

    # 2. Secrets from env / envFrom
    containers_to_scan = []
    if pod.spec.containers:
        containers_to_scan.extend(pod.spec.containers)
    if getattr(pod.spec, "init_containers", None):
        containers_to_scan.extend(pod.spec.init_containers)
    if getattr(pod.spec, "ephemeral_containers", None):
        containers_to_scan.extend(pod.spec.ephemeral_containers)

    for container in containers_to_scan:
        # env[].valueFrom.secretKeyRef
        if container.env:
            for env in container.env:
                if (
                    env.value_from
                    and env.value_from.secret_key_ref
                    and env.value_from.secret_key_ref.name
                ):
                    env_secrets.add(
                        f"{cluster_name}/{namespace}/{env.value_from.secret_key_ref.name}"
                    )

        # envFrom[].secretRef
        if container.env_from:
            for env_from in container.env_from:
                if env_from.secret_ref and env_from.secret_ref.name:
                    env_secrets.add(
                        f"{cluster_name}/{namespace}/{env_from.secret_ref.name}"
                    )

    # Return unique secret IDs for each type
    return list(volume_secrets), list(env_secrets)


def get_pods(client: K8sClient) -> Iterator[V1Pod]:
    return k8s_paginate(client.core.list_pod_for_all_namespaces)


def _format_pod_labels(labels: dict[str, str]) -> str:
    return json.dumps(labels)


def _resolve_pod_workload_parent(
    pod: V1Pod,
    replicaset_owner_map: dict[str, str],
    workloads_available: bool = True,
) -> dict[str, str | None]:
    """Resolve a pod's single surfaced WORKLOAD_PARENT and its raw ReplicaSet owner.

    Exactly one of the ``_workload_parent_*`` fields is set so the pod gets one
    WORKLOAD_PARENT edge (mirrors the ECS task -> service/cluster gating). A pod
    owned by a ReplicaSet collapses straight to the ReplicaSet's Deployment; the
    raw ``_owner_replicaset_id`` is kept for the OWNED_BY edge. Pods with no
    controller (or an unrecognised / bare-ReplicaSet controller) fall back to the
    namespace.

    When ``workloads_available`` is False the workload sync was skipped (e.g. the
    apps/batch list verbs are not granted), so no controller node exists to point
    at. Every controller-owned pod then falls back to a namespace WORKLOAD_PARENT
    instead of pointing at a controller id that cannot match.
    """
    parent: dict[str, str | None] = {
        "_workload_parent_deployment_id": None,
        "_workload_parent_statefulset_id": None,
        "_workload_parent_daemonset_id": None,
        "_workload_parent_job_id": None,
        "_owner_replicaset_id": None,
        "_workload_parent_namespace_name": None,
    }
    owner = get_controller_owner_reference(pod.metadata)
    if owner is None or not workloads_available:
        parent["_workload_parent_namespace_name"] = pod.metadata.namespace
        return parent

    kind, uid = owner
    if kind == "ReplicaSet":
        parent["_owner_replicaset_id"] = uid
        deployment_id = replicaset_owner_map.get(uid)
        if deployment_id:
            parent["_workload_parent_deployment_id"] = deployment_id
        else:
            # Bare ReplicaSet (no Deployment owner): the ReplicaSet is not
            # surfaced, so anchor the pod to its namespace.
            parent["_workload_parent_namespace_name"] = pod.metadata.namespace
    elif kind == "StatefulSet":
        parent["_workload_parent_statefulset_id"] = uid
    elif kind == "DaemonSet":
        parent["_workload_parent_daemonset_id"] = uid
    elif kind == "Job":
        parent["_workload_parent_job_id"] = uid
    else:
        # Unrecognised controller kind (e.g. a CRD-managed pod): anchor to the
        # namespace so the pod still reaches the chain.
        parent["_workload_parent_namespace_name"] = pod.metadata.namespace
    return parent


def transform_pods(
    pods: Iterable[V1Pod],
    cluster_name: str,
    node_platforms: dict[str, NodePlatform] | None = None,
    replicaset_owner_map: dict[str, str] | None = None,
    workloads_available: bool = True,
) -> list[dict[str, Any]]:
    transformed_pods = []
    platforms = node_platforms or {}
    rs_owner_map = replicaset_owner_map or {}

    for pod in pods:
        node_platform = platforms.get(pod.spec.node_name or "")
        claim_by_volume_name = _get_claim_name_by_volume_name(pod)
        containers = _extract_pod_containers(
            pod,
            cluster_name,
            claim_by_volume_name,
            node_platform=node_platform,
        )
        volume_secrets, env_secrets = _extract_pod_secrets(pod, cluster_name)
        service_account_name = pod.spec.service_account_name or "default"
        workload_parent = _resolve_pod_workload_parent(
            pod, rs_owner_map, workloads_available=workloads_available
        )
        persistent_volume_claim_names = sorted(set(claim_by_volume_name.values()))
        transformed_pods.append(
            {
                **workload_parent,
                "uid": pod.metadata.uid,
                "name": pod.metadata.name,
                "status_phase": pod.status.phase,
                "creation_timestamp": get_epoch(pod.metadata.creation_timestamp),
                "deletion_timestamp": get_epoch(pod.metadata.deletion_timestamp),
                "namespace": pod.metadata.namespace,
                "service_account_name": service_account_name,
                "automount_service_account_token": getattr(
                    pod.spec, "automount_service_account_token", None
                ),
                "host_pid": getattr(pod.spec, "host_pid", None),
                "host_ipc": getattr(pod.spec, "host_ipc", None),
                "host_network": getattr(pod.spec, "host_network", None),
                "seccomp_profile_type": (
                    getattr(pod.spec.security_context.seccomp_profile, "type", None)
                    if getattr(pod.spec, "security_context", None)
                    and getattr(pod.spec.security_context, "seccomp_profile", None)
                    else None
                ),
                "host_path_volume_paths": sorted(
                    [
                        volume.host_path.path
                        for volume in (pod.spec.volumes or [])
                        if getattr(volume, "host_path", None)
                        and getattr(volume.host_path, "path", None)
                    ]
                ),
                "persistent_volume_claim_names": persistent_volume_claim_names,
                "persistent_volume_claim_ids": [
                    _claim_id(cluster_name, pod.metadata.namespace, claim_name)
                    for claim_name in persistent_volume_claim_names
                ],
                "service_account_id": (
                    f"{cluster_name}/{pod.metadata.namespace}/{service_account_name}"
                ),
                "node": pod.spec.node_name,
                "node_id": (
                    f"{cluster_name}/{pod.spec.node_name}"
                    if pod.spec.node_name
                    else None
                ),
                "architecture_normalized": (
                    node_platform.architecture_normalized if node_platform else None
                ),
                "labels": _format_pod_labels(pod.metadata.labels),
                "containers": list(containers.values()),
                "secret_volume_ids": volume_secrets,
                "secret_env_ids": env_secrets,
            },
        )
    return transformed_pods


@timeit
def load_pods(
    session: neo4j.Session,
    pods: list[dict[str, Any]],
    update_tag: int,
    cluster_id: str,
    cluster_name: str,
) -> None:
    normalized_pods = []
    for pod in pods:
        service_account_name = pod.get("service_account_name") or "default"
        # Partition the secret ids into disjoint sets so the canonical USES_SECRET
        # edge carries the correct mount_method even when the same secret is used
        # both as a volume and via env (otherwise one method would overwrite the
        # other on the single MERGEd edge). Derived here so the data is correct
        # regardless of how the pod dict was produced.
        volume_set = set(pod.get("secret_volume_ids") or [])
        env_set = set(pod.get("secret_env_ids") or [])
        normalized_pods.append(
            {
                **pod,
                "service_account_name": service_account_name,
                "service_account_id": pod.get("service_account_id")
                or f"{cluster_name}/{pod['namespace']}/{service_account_name}",
                "secret_uses_volume_only_ids": sorted(volume_set - env_set),
                "secret_uses_env_only_ids": sorted(env_set - volume_set),
                "secret_uses_both_ids": sorted(volume_set & env_set),
            },
        )

    load(
        session,
        KubernetesPodSchema(),
        normalized_pods,
        lastupdated=update_tag,
        CLUSTER_ID=cluster_id,
        CLUSTER_NAME=cluster_name,
        # Mount method carried by the canonical USES_SECRET edges. The three
        # source id lists are disjoint, so each (pod, secret) edge is written by
        # exactly one loader and mount_method is never overwritten.
        secret_mount_volume="volume",
        secret_mount_env="env",
        secret_mount_both="volume,env",
    )


def transform_containers(pods: list[dict[str, Any]]) -> list[dict[str, Any]]:
    containers = []
    for pod in pods:
        containers.extend(pod.get("containers", []))
    return containers


def _pull_registry(image_ref: str | None) -> str | None:
    """Extract an explicit registry from a runtime or pod image reference."""
    host, _, repository = (image_ref or "").split("://", 1)[-1].partition("/")
    host = host.lower()
    # An unqualified image can start with a repository namespace instead.
    if repository and (host == "localhost" or "." in host or ":" in host):
        return host
    return None


def _with_harbor_image_ids(
    session: neo4j.Session,
    containers: list[dict[str, Any]],
) -> Iterator[dict[str, Any]]:
    if not any(container.get("status_image_sha") for container in containers):
        yield from containers
        return

    registry_ids = [
        row["id"] for row in session.run("MATCH (r:HarborRegistry) RETURN r.id AS id")
    ]
    registry_ids_by_host: dict[str, list[str]] = defaultdict(list)
    for registry_id in registry_ids:
        registry_ids_by_host[registry_id.lower()].append(registry_id)

    for container in containers:
        digest = container.get("status_image_sha")
        host = _pull_registry(container.get("status_image_id")) or _pull_registry(
            container.get("image"),
        )
        # A missing host, or one that isn't a synced registry, such as a mirror or
        # an alias, leaves the digest as the only match key.
        candidates = registry_ids_by_host.get(host or "") or registry_ids
        yield {
            **container,
            "harbor_image_ids": (
                [f"{registry_id}@{digest}" for registry_id in candidates]
                if digest
                else []
            ),
        }


@timeit
def load_containers(
    session: neo4j.Session,
    containers: list[dict[str, Any]],
    update_tag: int,
    cluster_id: str,
    cluster_name: str,
    region: str | None = None,
) -> None:
    load(
        session,
        KubernetesContainerSchema(),
        _with_harbor_image_ids(session, containers),
        lastupdated=update_tag,
        CLUSTER_ID=cluster_id,
        CLUSTER_NAME=cluster_name,
        REGION=region,
    )


@timeit
def cleanup(session: neo4j.Session, common_job_parameters: dict[str, Any]) -> None:
    logger.debug("Running cleanup job for KubernetesContainer")
    cleanup_job = GraphJob.from_node_schema(
        KubernetesContainerSchema(), common_job_parameters
    )
    cleanup_job.run(session)

    logger.debug("Running cleanup job for KubernetesPod")
    cleanup_job = GraphJob.from_node_schema(
        KubernetesPodSchema(), common_job_parameters
    )
    cleanup_job.run(session)


@timeit
def sync_pods(
    session: neo4j.Session,
    client: K8sClient,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    region: str | None = None,
    node_platforms: dict[str, NodePlatform] | None = None,
    replicaset_owner_map: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    pods = get_pods(client)

    # replicaset_owner_map is None when the workload sync was skipped (e.g. the
    # apps/batch list verbs are not granted): no controller nodes were ingested,
    # so controller-owned pods must fall back to a namespace WORKLOAD_PARENT
    # rather than pointing at a controller id that cannot match.
    workloads_available = replicaset_owner_map is not None

    transformed_pods = transform_pods(
        pods,
        client.name,
        node_platforms=node_platforms,
        replicaset_owner_map=replicaset_owner_map,
        workloads_available=workloads_available,
    )
    load_pods(
        session=session,
        pods=transformed_pods,
        update_tag=update_tag,
        cluster_id=common_job_parameters["CLUSTER_ID"],
        cluster_name=client.name,
    )

    transformed_containers = transform_containers(transformed_pods)
    load_containers(
        session=session,
        containers=transformed_containers,
        update_tag=update_tag,
        cluster_id=common_job_parameters["CLUSTER_ID"],
        cluster_name=client.name,
        region=region,
    )

    cleanup(session, common_job_parameters)
    return transformed_pods
