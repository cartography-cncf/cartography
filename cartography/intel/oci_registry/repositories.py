import logging
import re
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.models.oci_registry.repository import OCIRegistryRepositorySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

_NAME_COMPONENT = r"[a-z0-9]+(?:(?:\.|_|__|-+)[a-z0-9]+)*"
_REPOSITORY_NAME = re.compile(rf"{_NAME_COMPONENT}(?:/{_NAME_COMPONENT})*")


def is_valid_name(name: str) -> bool:
    return isinstance(name, str) and _REPOSITORY_NAME.fullmatch(name) is not None


def get(
    client: OCIRegistryClient,
    configured_repositories: list[str] | None,
) -> Iterator[list[str]]:
    if configured_repositories:
        yield configured_repositories
        return
    yield from client.list_repositories()


def transform(registry_id: str, names: Iterable[str]) -> list[dict[str, Any]]:
    return [{"name": name, "uri": f"{registry_id}/{name}"} for name in names]


def load_repositories(
    neo4j_session: neo4j.Session,
    repositories: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        OCIRegistryRepositorySchema(),
        repositories,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        OCIRegistryRepositorySchema(),
        common_job_parameters,
    ).run(neo4j_session)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: OCIRegistryClient,
    configured_repositories: list[str] | None,
    update_tag: int,
    *,
    defer_writes: bool = False,
) -> list[str]:
    """List repositories and optionally defer recording them until after inventory."""
    names: list[str] = []
    for page in get(client, configured_repositories):
        if not defer_writes:
            load_repositories(
                neo4j_session,
                transform(client.registry_id, page),
                client.registry_id,
                update_tag,
            )
        names.extend(page)
    logger.info(
        "Found %d repositories in OCI registry %s",
        len(names),
        client.registry_id,
    )
    return names
