import logging
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.util import optional_time
from cartography.models.harbor.repository import HarborRepositorySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get(client: HarborClient, project_name: str) -> list[dict[str, Any]]:
    return [repo for page in client.list_repositories(project_name) for repo in page]


def transform(
    registry_id: str,
    project_name: str,
    repositories: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "uri": f"{registry_id}/{repo['name']}",
            "name": repo["name"],
            "description": repo.get("description") or None,
            "project_name": project_name,
            "project_uri": f"{registry_id}/{project_name}",
            "artifact_count": repo.get("artifact_count"),
            "pull_count": repo.get("pull_count"),
            "creation_time": optional_time(repo.get("creation_time")),
            "update_time": optional_time(repo.get("update_time")),
        }
        for repo in repositories
    ]


@timeit
def load_repositories(
    neo4j_session: neo4j.Session,
    repositories: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        HarborRepositorySchema(),
        repositories,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(HarborRepositorySchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: HarborClient,
    project_names: list[str],
    update_tag: int,
) -> list[tuple[str, str]]:
    """
    Load the repositories of every project, and return the project name and the
    repository's name within that project for each.
    """
    found: list[tuple[str, str]] = []
    for project_name in project_names:
        repositories = transform(
            client.registry_id,
            project_name,
            get(client, project_name),
        )
        load_repositories(neo4j_session, repositories, client.registry_id, update_tag)
        found.extend(
            (project_name, repo["name"].removeprefix(f"{project_name}/"))
            for repo in repositories
        )
    return found
