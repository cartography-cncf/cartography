from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.devin.util import get_items
from cartography.intel.devin.util import identifier
from cartography.intel.devin.util import scope_id
from cartography.intel.devin.util import scoped_id
from cartography.models.devin.git import DevinGitConnectionSchema
from cartography.models.devin.git import DevinRepositoryGrantSchema
from cartography.models.devin.git import DevinRepositorySchema
from cartography.util import timeit


@timeit
def get_connections(api: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_items(api, f"{base_url}/git-providers/connections")


@timeit
def get_repositories(
    api: requests.Session, base_url: str, connection_id: str
) -> list[dict[str, Any]]:
    return get_items(
        api,
        f"{base_url}/git-providers/connections/{scoped_id(connection_id)}/repositories",
    )


@timeit
def get_grants(api: requests.Session, org_url: str) -> list[dict[str, Any]]:
    return get_items(api, f"{org_url}/git-providers/permissions")


def transform_connections(
    connections: list[dict[str, Any]], enterprise_id: str
) -> list[dict[str, Any]]:
    return [
        {
            "id": scoped_id(enterprise_id, identifier(connection["git_connection_id"])),
            "git_connection_id": connection["git_connection_id"],
            "host": connection["host"],
            "git_provider_type": connection["git_provider_type"],
            "name": connection["name"],
        }
        for connection in connections
    ]


def transform_repositories(
    repositories: list[dict[str, Any]], enterprise_id: str, connection_id: str
) -> list[dict[str, Any]]:
    result = []
    for repository in repositories:
        if repository["git_connection_id"] != connection_id:
            raise ValueError("Devin repository belongs to an unexpected Git connection")
        repo_id = identifier(repository["provider_repository_id"])
        result.append(
            {
                "id": scoped_id(enterprise_id, connection_id, repo_id),
                "provider_repository_id": repo_id,
                "connection_key": scoped_id(enterprise_id, connection_id),
                "repo_path": identifier(repository["repo_path"]),
                "repo_full_name": repository["repo_full_name"],
            }
        )
    return result


def transform_grants(
    grants: list[dict[str, Any]], enterprise_id: str, org_id: str
) -> list[dict[str, Any]]:
    scope = scope_id(enterprise_id, org_id)
    result = []
    for grant in grants:
        permission_id = identifier(grant["git_permission_id"])
        connection_id = identifier(grant["git_connection_id"])
        # Devin omits read_only on some grants; leave it unset rather than assume write.
        read_only = grant.get("read_only")
        if read_only is not None and not isinstance(read_only, bool):
            raise ValueError("Invalid Devin Git permission read_only flag")
        result.append(
            {
                "id": f"{scope}/{scoped_id(permission_id)}",
                "git_permission_id": permission_id,
                "org_id": org_id,
                "git_connection_id": connection_id,
                "organization_key": scope,
                "connection_key": scoped_id(enterprise_id, connection_id),
                "repo_path": grant.get("repo_path"),
                "group_prefix": grant.get("group_prefix"),
                "prefix_path": grant.get("prefix_path"),
                "depot_path": grant.get("depot_path"),
                "read_only": read_only,
            }
        )
    return result


@timeit
def load_connections(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        DevinGitConnectionSchema(),
        data,
        lastupdated=update_tag,
        ENTERPRISE_ID=enterprise_id,
    )


@timeit
def load_repositories(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        DevinRepositorySchema(),
        data,
        lastupdated=update_tag,
        ENTERPRISE_ID=enterprise_id,
    )


@timeit
def load_grants(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        DevinRepositoryGrantSchema(),
        data,
        lastupdated=update_tag,
        ENTERPRISE_ID=enterprise_id,
    )


@timeit
def sync_connections(
    neo4j_session: neo4j.Session,
    api: requests.Session,
    base_url: str,
    enterprise_id: str,
    update_tag: int,
) -> None:
    connections = transform_connections(get_connections(api, base_url), enterprise_id)
    load_connections(neo4j_session, connections, enterprise_id, update_tag)
    for connection in connections:
        connection_id = connection["git_connection_id"]
        repositories = get_repositories(api, base_url, connection_id)
        load_repositories(
            neo4j_session,
            transform_repositories(repositories, enterprise_id, connection_id),
            enterprise_id,
            update_tag,
        )


@timeit
def sync_grants(
    neo4j_session: neo4j.Session,
    api: requests.Session,
    org_url: str,
    enterprise_id: str,
    org_id: str,
    update_tag: int,
) -> None:
    grants = get_grants(api, org_url)
    load_grants(
        neo4j_session,
        transform_grants(grants, enterprise_id, org_id),
        enterprise_id,
        update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    for schema in (
        DevinRepositoryGrantSchema(),
        DevinRepositorySchema(),
        DevinGitConnectionSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
