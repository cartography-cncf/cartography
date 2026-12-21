import logging
from functools import wraps
from typing import Any
from typing import cast
from typing import Dict
from typing import List

import boto3
import neo4j
from botocore.exceptions import ClientError
from botocore.exceptions import ConnectTimeoutError
from botocore.exceptions import EndpointConnectionError
from botocore.exceptions import ReadTimeoutError

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.container_arch import ARCH_SOURCE_RUNTIME_API_EXACT
from cartography.intel.container_arch import ARCH_SOURCE_TASK_DEFINITION_HINT
from cartography.intel.container_arch import normalize_architecture
from cartography.intel.container_arch import normalize_os
from cartography.models.aws.ec2.loadbalancerv2 import (
    ELBV2TargetGroupToECSServiceMatchLink,
)
from cartography.models.aws.ecs.clusters import ECSClusterSchema
from cartography.models.aws.ecs.container_definitions import (
    ECSContainerDefinitionSchema,
)
from cartography.models.aws.ecs.container_instances import ECSContainerInstanceSchema
from cartography.models.aws.ecs.containers import ECSContainerSchema
from cartography.models.aws.ecs.services import ECSServiceSchema
from cartography.models.aws.ecs.task_definitions import ECSTaskDefinitionSchema
from cartography.models.aws.ecs.tasks import ECSTaskSchema
from cartography.util import aws_handle_regions
from cartography.util import AWSGetFunc
from cartography.util import timeit

logger = logging.getLogger(__name__)


class ECSTransientRegionFailure(Exception):
    """ECS collection failure that must not be interpreted as empty inventory."""


def _raise_on_transient_failure(func: AWSGetFunc) -> AWSGetFunc:
    # Keep this below aws_handle_regions: that decorator still owns API retries,
    # access-denial handling, and InvalidToken guidance. Preserve failures that
    # it would otherwise swallow as empty inventories.
    @wraps(func)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except ClientError as error:
            # The shared decorator treats this server error as a regional skip.
            if (
                error.response.get("Error", {}).get("Code")
                == "InternalServerErrorException"
            ):
                raise ECSTransientRegionFailure(func.__name__) from error
            raise
        except (
            EndpointConnectionError,
            ConnectTimeoutError,
            ReadTimeoutError,
        ) as error:
            raise ECSTransientRegionFailure(func.__name__) from error

    return cast(AWSGetFunc, wrapped)


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_cluster_arns(
    boto3_session: boto3.session.Session,
    region: str,
) -> List[str]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    paginator = client.get_paginator("list_clusters")
    cluster_arns: List[str] = []
    for page in paginator.paginate():
        cluster_arns.extend(page.get("clusterArns", []))
    return cluster_arns


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_clusters(
    boto3_session: boto3.session.Session,
    region: str,
    cluster_arns: List[str],
) -> List[Dict[str, Any]]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    # TODO: also include attachment info, and make relationships between the attachements
    # and the cluster.
    includes = ["SETTINGS", "CONFIGURATIONS"]
    clusters: List[Dict[str, Any]] = []
    for i in range(0, len(cluster_arns), 100):
        cluster_arn_chunk = cluster_arns[i : i + 100]
        cluster_chunk = client.describe_clusters(
            clusters=cluster_arn_chunk,
            include=includes,
        )
        clusters.extend(cluster_chunk.get("clusters", []))
    return clusters


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_container_instances(
    cluster_arn: str,
    boto3_session: boto3.session.Session,
    region: str,
) -> List[Dict[str, Any]]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    paginator = client.get_paginator("list_container_instances")
    container_instances: List[Dict[str, Any]] = []
    container_instance_arns: List[str] = []
    for page in paginator.paginate(cluster=cluster_arn):
        container_instance_arns.extend(page.get("containerInstanceArns", []))
    includes = ["CONTAINER_INSTANCE_HEALTH"]
    for i in range(0, len(container_instance_arns), 100):
        container_instance_arn_chunk = container_instance_arns[i : i + 100]
        container_instance_chunk = client.describe_container_instances(
            cluster=cluster_arn,
            containerInstances=container_instance_arn_chunk,
            include=includes,
        )
        container_instances.extend(
            container_instance_chunk.get("containerInstances", []),
        )
    return container_instances


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_services(
    cluster_arn: str,
    boto3_session: boto3.session.Session,
    region: str,
) -> List[Dict[str, Any]]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    paginator = client.get_paginator("list_services")
    services: List[Dict[str, Any]] = []
    service_arns: List[str] = []
    for page in paginator.paginate(cluster=cluster_arn):
        service_arns.extend(page.get("serviceArns", []))
    for i in range(0, len(service_arns), 10):
        service_arn_chunk = service_arns[i : i + 10]
        service_chunk = client.describe_services(
            cluster=cluster_arn,
            services=service_arn_chunk,
        )
        services.extend(service_chunk.get("services", []))
    return services


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_task_definitions(
    boto3_session: boto3.session.Session,
    region: str,
    tasks: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    task_definitions: List[Dict[str, Any]] = []
    for task in tasks:
        task_definition = client.describe_task_definition(
            taskDefinition=task["taskDefinitionArn"],
        )
        task_definitions.append(task_definition["taskDefinition"])
    return task_definitions


def _get_container_defs_from_task_definitions(
    definitions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    container_defs: list[dict[str, Any]] = []
    for td in definitions:
        for container in td.get("containerDefinitions", []):
            c = container.copy()
            c["_taskDefinitionArn"] = td["taskDefinitionArn"]
            c["id"] = f"{td['taskDefinitionArn']}-{c['name']}"
            container_defs.append(c)
    return container_defs


@timeit
@aws_handle_regions
@_raise_on_transient_failure
def get_ecs_tasks(
    cluster_arn: str,
    boto3_session: boto3.session.Session,
    region: str,
) -> List[Dict[str, Any]]:
    client = create_boto3_client(boto3_session, "ecs", region_name=region)
    paginator = client.get_paginator("list_tasks")
    tasks: List[Dict[str, Any]] = []
    task_arns: List[str] = []
    for page in paginator.paginate(cluster=cluster_arn):
        task_arns.extend(page.get("taskArns", []))
    for i in range(0, len(task_arns), 100):
        task_arn_chunk = task_arns[i : i + 100]
        task_chunk = client.describe_tasks(
            cluster=cluster_arn,
            tasks=task_arn_chunk,
        )
        tasks.extend(task_chunk.get("tasks", []))
    return tasks


def _get_task_definition_architecture(
    task_definitions: list[dict[str, Any]],
) -> dict[str, tuple[str, str]]:
    task_definition_architecture: dict[str, tuple[str, str]] = {}
    for task_definition in task_definitions:
        task_definition_arn = task_definition.get("taskDefinitionArn")
        runtime_platform = task_definition.get("runtimePlatform") or {}
        raw_architecture = runtime_platform.get("cpuArchitecture")
        normalized_architecture = normalize_architecture(raw_architecture)
        if (
            task_definition_arn
            and raw_architecture is not None
            and normalized_architecture != "unknown"
        ):
            task_definition_architecture[task_definition_arn] = (
                raw_architecture,
                normalized_architecture,
            )
    return task_definition_architecture


def _get_task_definition_os(
    task_definitions: list[dict[str, Any]],
) -> dict[str, str]:
    task_definition_os: dict[str, str] = {}
    for task_definition in task_definitions:
        task_definition_arn = task_definition.get("taskDefinitionArn")
        runtime_platform = task_definition.get("runtimePlatform") or {}
        os_normalized = normalize_os(runtime_platform.get("operatingSystemFamily"))
        if task_definition_arn and os_normalized:
            task_definition_os[task_definition_arn] = os_normalized
    return task_definition_os


def _get_container_instance_os(
    container_instances: list[dict[str, Any]],
) -> dict[str, str]:
    container_instance_os: dict[str, str] = {}
    for container_instance in container_instances:
        container_instance_arn = container_instance.get("containerInstanceArn")
        for attribute in container_instance.get("attributes", []):
            if attribute.get("name") == "ecs.os-type":
                os_normalized = normalize_os(attribute.get("value"))
                if container_instance_arn and os_normalized:
                    container_instance_os[container_instance_arn] = os_normalized
                break
    return container_instance_os


def _get_containers_from_tasks(
    tasks: list[dict[str, Any]],
    task_definition_architecture: dict[str, tuple[str, str]] | None = None,
    task_definition_os: dict[str, str] | None = None,
    container_instance_os: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    task_definition_architecture = task_definition_architecture or {}
    task_definition_os = task_definition_os or {}
    container_instance_os = container_instance_os or {}
    containers: list[dict[str, Any]] = []
    for task in tasks:
        task_architecture = task.get("_normalized_architecture")
        task_architecture_raw = task.get("_architecture_raw")
        # DescribeTasks reports platformFamily only for Fargate. An EC2 task runs
        # on its container instance's OS. The task definition's runtimePlatform is
        # optional on EC2, so it comes last.
        task_os = (
            normalize_os(task.get("platformFamily"))
            or container_instance_os.get(task.get("containerInstanceArn", ""))
            or task_definition_os.get(task.get("taskDefinitionArn", ""))
        )
        for container in task.get("containers", []):
            c = container.copy()
            c["os_normalized"] = task_os
            if task_architecture_raw is not None:
                c["architecture"] = task_architecture_raw
                c["architecture_normalized"] = task_architecture
                c["architecture_source"] = ARCH_SOURCE_RUNTIME_API_EXACT
            else:
                task_definition_arn = task.get("taskDefinitionArn")
                task_definition_arch = None
                if isinstance(task_definition_arn, str):
                    task_definition_arch = task_definition_architecture.get(
                        task_definition_arn,
                    )
                if task_definition_arch:
                    c["architecture"] = task_definition_arch[0]
                    c["architecture_normalized"] = task_definition_arch[1]
                    c["architecture_source"] = ARCH_SOURCE_TASK_DEFINITION_HINT
            containers.append(c)
    return containers


def transform_ecs_tasks(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Extract network interface ID from task attachments and service name from group.
    """
    for task in tasks:
        # Extract serviceName from group field
        group = task.get("group")
        if group and group.startswith("service:"):
            task["serviceName"] = group.split("service:", 1)[1]

        # Standalone tasks (no service) attach WORKLOAD_PARENT directly to the
        # cluster; service-attached tasks chain through the service instead so
        # the matcher stays null and only one parent edge fires.
        if not task.get("serviceName"):
            task["_workload_parent_cluster_arn"] = task.get("clusterArn")

        # Extract network interface ID from task attachments
        for attachment in task.get("attachments", []):
            if attachment.get("type") == "ElasticNetworkInterface":
                details = attachment.get("details", [])
                for detail in details:
                    if detail.get("name") == "networkInterfaceId":
                        task["networkInterfaceId"] = detail.get("value")
                        break
                break

        # ECS task attributes can contain the runtime cpu architecture.
        task_arch_raw = None
        for attribute in task.get("attributes", []):
            if attribute.get("name") == "ecs.cpu-architecture":
                task_arch_raw = attribute.get("value")
                break
        normalized_architecture = normalize_architecture(task_arch_raw)
        task["_normalized_architecture"] = normalized_architecture
        task["_architecture_raw"] = task_arch_raw
    return tasks


@timeit
def load_ecs_clusters(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSClusterSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecs_container_instances(
    neo4j_session: neo4j.Session,
    cluster_arn: str,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSContainerInstanceSchema(),
        data,
        ClusterArn=cluster_arn,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecs_services(
    neo4j_session: neo4j.Session,
    cluster_arn: str,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSServiceSchema(),
        data,
        ClusterArn=cluster_arn,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )
    _load_ecs_service_target_group_registrations(
        neo4j_session,
        data,
        current_aws_account_id,
        aws_update_tag,
    )


def _load_ecs_service_target_group_registrations(
    neo4j_session: neo4j.Session,
    services: List[Dict[str, Any]],
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    rows = []
    for svc in services:
        svc_arn = svc.get("serviceArn")
        for lb_entry in svc.get("loadBalancers", []):
            tg_arn = lb_entry.get("targetGroupArn")
            if not tg_arn:
                continue
            rows.append(
                {
                    "TargetGroupArn": tg_arn,
                    "ServiceArn": svc_arn,
                    "ContainerName": lb_entry.get("containerName"),
                    "ContainerPort": lb_entry.get("containerPort"),
                }
            )
    if rows:
        load_matchlinks(
            neo4j_session,
            ELBV2TargetGroupToECSServiceMatchLink(),
            rows,
            lastupdated=update_tag,
            _sub_resource_label="AWSAccount",
            _sub_resource_id=current_aws_account_id,
        )


@timeit
def load_ecs_task_definitions(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSTaskDefinitionSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecs_tasks(
    neo4j_session: neo4j.Session,
    cluster_arn: str,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSTaskSchema(),
        data,
        ClusterArn=cluster_arn,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecs_container_definitions(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSContainerDefinitionSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def load_ecs_containers(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    region: str,
    current_aws_account_id: str,
    aws_update_tag: int,
) -> None:
    load(
        neo4j_session,
        ECSContainerSchema(),
        data,
        Region=region,
        AWS_ID=current_aws_account_id,
        lastupdated=aws_update_tag,
    )


@timeit
def cleanup_ecs(neo4j_session: neo4j.Session, common_job_parameters: Dict) -> None:
    GraphJob.from_node_schema(ECSContainerSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_node_schema(ECSTaskSchema(), common_job_parameters).run(neo4j_session)
    GraphJob.from_node_schema(ECSContainerInstanceSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_matchlink(
        ELBV2TargetGroupToECSServiceMatchLink(),
        "AWSAccount",
        common_job_parameters["AWS_ID"],
        common_job_parameters["UPDATE_TAG"],
    ).run(neo4j_session)
    GraphJob.from_node_schema(ECSServiceSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_node_schema(
        ECSContainerDefinitionSchema(), common_job_parameters
    ).run(neo4j_session)
    GraphJob.from_node_schema(ECSTaskDefinitionSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_node_schema(ECSClusterSchema(), common_job_parameters).run(
        neo4j_session
    )


@timeit
def _sync_ecs_cluster_arns(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    cluster_arns: List[str],
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    clusters = get_ecs_clusters(boto3_session, region, cluster_arns)
    if len(clusters) == 0:
        return
    load_ecs_clusters(
        neo4j_session,
        clusters,
        region,
        current_aws_account_id,
        update_tag,
    )


@timeit
def _sync_ecs_container_instances(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    cluster_arn: str,
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> list[dict[str, Any]]:
    cluster_instances = get_ecs_container_instances(
        cluster_arn,
        boto3_session,
        region,
    )
    load_ecs_container_instances(
        neo4j_session,
        cluster_arn,
        cluster_instances,
        region,
        current_aws_account_id,
        update_tag,
    )
    return cluster_instances


@timeit
def _sync_ecs_services(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    cluster_arn: str,
    region: str,
    current_aws_account_id: str,
    update_tag: int,
) -> None:
    services = get_ecs_services(
        cluster_arn,
        boto3_session,
        region,
    )
    load_ecs_services(
        neo4j_session,
        cluster_arn,
        services,
        region,
        current_aws_account_id,
        update_tag,
    )


@timeit
def _sync_ecs_task_and_container_defns(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    cluster_arn: str,
    region: str,
    current_aws_account_id: str,
    update_tag: int,
    container_instances: list[dict[str, Any]],
) -> None:
    tasks = get_ecs_tasks(
        cluster_arn,
        boto3_session,
        region,
    )
    tasks = transform_ecs_tasks(tasks)
    task_definitions = get_ecs_task_definitions(
        boto3_session,
        region,
        tasks,
    )
    containers = _get_containers_from_tasks(
        tasks,
        _get_task_definition_architecture(task_definitions),
        _get_task_definition_os(task_definitions),
        _get_container_instance_os(container_instances),
    )
    load_ecs_tasks(
        neo4j_session,
        cluster_arn,
        tasks,
        region,
        current_aws_account_id,
        update_tag,
    )
    load_ecs_containers(
        neo4j_session,
        containers,
        region,
        current_aws_account_id,
        update_tag,
    )

    container_defs = _get_container_defs_from_task_definitions(task_definitions)
    load_ecs_task_definitions(
        neo4j_session,
        task_definitions,
        region,
        current_aws_account_id,
        update_tag,
    )
    load_ecs_container_definitions(
        neo4j_session,
        container_defs,
        region,
        current_aws_account_id,
        update_tag,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict,
) -> None:
    cleanup_safe = True
    for region in regions:
        logger.info(
            f"Syncing ECS for region '{region}' in account '{current_aws_account_id}'.",
        )
        try:
            cluster_arns = get_ecs_cluster_arns(boto3_session, region)
            _sync_ecs_cluster_arns(
                neo4j_session,
                boto3_session,
                cluster_arns,
                region,
                current_aws_account_id,
                update_tag,
            )
            for cluster_arn in cluster_arns:
                container_instances = _sync_ecs_container_instances(
                    neo4j_session,
                    boto3_session,
                    cluster_arn,
                    region,
                    current_aws_account_id,
                    update_tag,
                )
                _sync_ecs_task_and_container_defns(
                    neo4j_session,
                    boto3_session,
                    cluster_arn,
                    region,
                    current_aws_account_id,
                    update_tag,
                    container_instances,
                )
                _sync_ecs_services(
                    neo4j_session,
                    boto3_session,
                    cluster_arn,
                    region,
                    current_aws_account_id,
                    update_tag,
                )
        except ECSTransientRegionFailure as error:
            cleanup_safe = False
            logger.warning(
                "Skipping ECS region %s after a transient failure in %s.", region, error
            )
    if cleanup_safe:
        cleanup_ecs(neo4j_session, common_job_parameters)
    else:
        logger.warning("Skipping ECS cleanup because a region had a transient failure.")
