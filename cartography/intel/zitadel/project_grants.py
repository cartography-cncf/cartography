import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.zitadel.project_grant import ZitadelProjectGrantSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    load_project_grants(
        neo4j_session,
        (
            grant
            for page in get(api_session, base_url)
            for grant in transform(page, instance_id)
        ),
        instance_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(api_session: requests.Session, base_url: str) -> Iterator[list[dict[str, Any]]]:
    return search(
        api_session,
        base_url,
        "/zitadel.project.v2.ProjectService/ListProjectGrants",
        "projectGrants",
    )


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    result = []
    for grant in page:
        project_id = grant["projectId"]
        granted_org_id = grant["grantedOrganizationId"]
        role_keys = grant.get("grantedRoleKeys", [])
        result.append(
            {
                "id": scoped_id(instance_id, project_id, granted_org_id),
                "project_id": project_id,
                "project_node_id": scoped_id(instance_id, project_id),
                "project_name": grant.get("projectName"),
                "organization_id": grant.get("organizationId"),
                "granted_organization_id": granted_org_id,
                "granted_organization_node_id": scoped_id(instance_id, granted_org_id),
                "granted_organization_name": grant.get("grantedOrganizationName"),
                "granted_role_keys": role_keys,
                "role_node_ids": [
                    scoped_id(instance_id, project_id, key) for key in role_keys
                ],
                "state": grant.get("state"),
                "creation_date": grant.get("creationDate"),
                "change_date": grant.get("changeDate"),
            }
        )
    return result


@timeit
def load_project_grants(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelProjectGrantSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelProjectGrantSchema(), common_job_parameters).run(
        neo4j_session
    )
