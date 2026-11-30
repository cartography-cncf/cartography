from typing import Any
from typing import Dict
from typing import List

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.openai.util import get_data_retention
from cartography.intel.openai.util import org_scoped_user_id
from cartography.intel.openai.util import paginated_get
from cartography.models.openai.project import OpenAIProjectDataRetentionSchema
from cartography.models.openai.project import OpenAIProjectSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: Dict[str, Any],
    ORG_ID: str,
) -> List[Dict]:
    projects = get(
        api_session,
        common_job_parameters["BASE_URL"],
    )
    for project in projects:
        project["users"] = []
        project["admins"] = []
        for user in get_project_users(
            api_session,
            common_job_parameters["BASE_URL"],
            project["id"],
        ):
            user_id = org_scoped_user_id(ORG_ID, user["id"])
            project["users"].append(user_id)
            if user["role"] == "owner":
                project["admins"].append(user_id)
        project["data_retention"] = get_project_data_retention(
            api_session,
            common_job_parameters["BASE_URL"],
            project["id"],
        )
    load_projects(neo4j_session, projects, ORG_ID, common_job_parameters["UPDATE_TAG"])
    cleanup(neo4j_session, common_job_parameters)
    return projects


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> List[Dict[str, Any]]:
    return list(
        paginated_get(
            api_session, f"{base_url}/organization/projects", timeout=_TIMEOUT
        )
    )


@timeit
def get_project_users(
    api_session: requests.Session,
    base_url: str,
    project_id: str,
) -> List[Dict[str, Any]]:
    return list(
        paginated_get(
            api_session,
            f"{base_url}/organization/projects/{project_id}/users",
            timeout=_TIMEOUT,
        )
    )


@timeit
def get_project_data_retention(
    api_session: requests.Session,
    base_url: str,
    project_id: str,
) -> str | None:
    return get_data_retention(
        api_session,
        f"{base_url}/organization/projects/{project_id}/data_retention",
        timeout=_TIMEOUT,
    )


@timeit
def load_projects(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    ORG_ID: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        OpenAIProjectSchema(),
        data,
        lastupdated=update_tag,
        ORG_ID=ORG_ID,
    )
    load(
        neo4j_session,
        OpenAIProjectDataRetentionSchema(),
        (project for project in data if project.get("data_retention") is not None),
        lastupdated=update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: Dict[str, Any]
) -> None:
    # cascade_delete is required: API key and service account cleanups are scoped
    # to a project and only run for projects the API still returns. Without the
    # cascade, a project that leaves the organization has its node removed and
    # leaves its keys and service accounts behind where no cleanup can reach them.
    GraphJob.from_node_schema(
        OpenAIProjectSchema(),
        common_job_parameters,
        cascade_delete=True,
    ).run(neo4j_session)
