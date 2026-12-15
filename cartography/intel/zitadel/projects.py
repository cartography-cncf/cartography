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
from cartography.models.zitadel.project import ZitadelProjectRoleSchema
from cartography.models.zitadel.project import ZitadelProjectSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

_PROJECT_SERVICE = "/zitadel.project.v2.ProjectService"


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> list[str]:
    instance_id = common_job_parameters["INSTANCE_ID"]
    update_tag = common_job_parameters["UPDATE_TAG"]
    projects = [
        project
        for page in get(api_session, base_url)
        for project in transform(page, instance_id)
    ]
    load_projects(neo4j_session, projects, instance_id, update_tag)
    load_project_roles(
        neo4j_session,
        (
            role
            for project in projects
            for page in get_roles(api_session, base_url, project["project_id"])
            for role in transform_roles(page, instance_id)
        ),
        instance_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)
    return [project["project_id"] for project in projects]


@timeit
def get(api_session: requests.Session, base_url: str) -> Iterator[list[dict[str, Any]]]:
    return search(api_session, base_url, f"{_PROJECT_SERVICE}/ListProjects", "projects")


@timeit
def get_roles(
    api_session: requests.Session, base_url: str, project_id: str
) -> Iterator[list[dict[str, Any]]]:
    return search(
        api_session,
        base_url,
        f"{_PROJECT_SERVICE}/ListProjectRoles",
        "projectRoles",
        body={"projectId": project_id},
    )


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    result = []
    for project in page:
        # ListProjects also returns a copy of each project for every organization
        # it is granted to. The grants load as ZitadelProjectGrant nodes.
        if project.get("grantedOrganizationId"):
            continue
        result.append(
            {
                "id": scoped_id(instance_id, project["projectId"]),
                "project_id": project["projectId"],
                "organization_id": project["organizationId"],
                "organization_node_id": scoped_id(
                    instance_id, project["organizationId"]
                ),
                "name": project.get("name"),
                "state": project.get("state"),
                "project_role_assertion": project.get("projectRoleAssertion", False),
                "authorization_required": project.get("authorizationRequired", False),
                "project_access_required": project.get("projectAccessRequired", False),
                "private_labeling_setting": project.get("privateLabelingSetting"),
                "creation_date": project.get("creationDate"),
                "change_date": project.get("changeDate"),
            }
        )
    return result


def transform_roles(
    page: list[dict[str, Any]], instance_id: str
) -> list[dict[str, Any]]:
    return [
        {
            "id": scoped_id(instance_id, role["projectId"], role["key"]),
            "key": role["key"],
            "name": role.get("displayName") or role["key"],
            "group": role.get("group"),
            "project_id": role["projectId"],
            "project_node_id": scoped_id(instance_id, role["projectId"]),
            "creation_date": role.get("creationDate"),
            "change_date": role.get("changeDate"),
        }
        for role in page
    ]


@timeit
def load_projects(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelProjectSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def load_project_roles(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelProjectRoleSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelProjectRoleSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_node_schema(ZitadelProjectSchema(), common_job_parameters).run(
        neo4j_session
    )
