import logging
import re
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.oci_registry.client import OCIRegistryClient
from cartography.models.oci_registry.tag import OCIRegistryImageTagSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Cosign stores signatures, attestations, and SBOMs under tags named after the
# image digest. They are not images, and resolving each one costs a request.
_COSIGN_TAG = re.compile(r"^sha256-[0-9a-f]{64}\.(sig|att|sbom)$")


@timeit
def get(client: OCIRegistryClient, repository: str) -> list[dict[str, Any]]:
    """Return the repository's tags, each resolved to the digest it points to."""
    tags: list[dict[str, Any]] = []
    for page in client.list_tags(repository):
        for name in page:
            if _COSIGN_TAG.match(name):
                continue
            digest = client.get_manifest_digest(repository, name)
            if digest:
                tags.append({"repository": repository, "name": name, "digest": digest})
    return tags


def transform(registry_id: str, tags: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": tag["name"],
            "digest": tag["digest"],
            "repository_uri": f"{registry_id}/{tag['repository']}",
            "uri": f"{registry_id}/{tag['repository']}:{tag['name']}",
        }
        for tag in tags
    ]


def load_tags(
    neo4j_session: neo4j.Session,
    tags: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        OCIRegistryImageTagSchema(),
        tags,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        OCIRegistryImageTagSchema(),
        common_job_parameters,
    ).run(neo4j_session)
