import logging
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.util import optional_time
from cartography.models.harbor.project import HarborProjectSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get(client: HarborClient) -> list[dict[str, Any]]:
    return [project for page in client.list_projects() for project in page]


def _to_bool(value: str | None) -> bool | None:
    # Harbor sends project metadata booleans as strings and omits unset ones.
    return None if value is None else value.lower() == "true"


def transform(
    registry_id: str,
    projects: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for project in projects:
        metadata = project.get("metadata") or {}
        allowlist = (project.get("cve_allowlist") or {}).get("items") or []
        result.append(
            {
                "id": f"{registry_id}/{project['name']}",
                "name": project["name"],
                "project_id": project["project_id"],
                "owner_name": project.get("owner_name"),
                "public": _to_bool(metadata.get("public")),
                "is_proxy_cache": bool(project.get("registry_id")),
                "auto_scan": _to_bool(metadata.get("auto_scan")),
                "prevent_vulnerable_images": _to_bool(metadata.get("prevent_vul")),
                "severity_threshold": metadata.get("severity"),
                "content_trust_enabled": _to_bool(
                    metadata.get("enable_content_trust"),
                ),
                "cosign_content_trust_enabled": _to_bool(
                    metadata.get("enable_content_trust_cosign"),
                ),
                "reuse_system_cve_allowlist": _to_bool(
                    metadata.get("reuse_sys_cve_allowlist"),
                ),
                "cve_allowlist": [item["cve_id"] for item in allowlist],
                "repo_count": project.get("repo_count"),
                "creation_time": optional_time(project.get("creation_time")),
                "update_time": optional_time(project.get("update_time")),
            },
        )
    return result


@timeit
def load_projects(
    neo4j_session: neo4j.Session,
    projects: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        HarborProjectSchema(),
        projects,
        lastupdated=update_tag,
        REGISTRY_ID=registry_id,
    )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(HarborProjectSchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: HarborClient,
    update_tag: int,
) -> list[str]:
    """Load every project the account can see, and return their names."""
    projects = transform(client.registry_id, get(client))
    load_projects(neo4j_session, projects, client.registry_id, update_tag)
    return [project["name"] for project in projects]
