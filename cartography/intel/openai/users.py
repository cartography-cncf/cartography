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
from cartography.models.openai.organization import OpenAIOrganizationDataRetentionSchema
from cartography.models.openai.organization import OpenAIOrganizationSchema
from cartography.models.openai.user import OpenAIUserSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: Dict[str, Any],
    ORG_ID: str,
) -> None:
    users = transform(
        get(
            api_session,
            common_job_parameters["BASE_URL"],
        ),
        ORG_ID,
    )
    data_retention = get_organization_data_retention(
        api_session,
        common_job_parameters["BASE_URL"],
    )
    load_users(
        neo4j_session,
        users,
        ORG_ID,
        common_job_parameters["UPDATE_TAG"],
        data_retention=data_retention,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> List[Dict[str, Any]]:
    return list(
        paginated_get(api_session, f"{base_url}/organization/users", timeout=_TIMEOUT)
    )


def transform(users: List[Dict[str, Any]], org_id: str) -> List[Dict[str, Any]]:
    return [
        {**user, "id": org_scoped_user_id(org_id, user["id"]), "user_id": user["id"]}
        for user in users
    ]


@timeit
def get_organization_data_retention(
    api_session: requests.Session,
    base_url: str,
) -> str | None:
    return get_data_retention(
        api_session,
        f"{base_url}/organization/data_retention",
        timeout=_TIMEOUT,
    )


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    ORG_ID: str,
    update_tag: int,
    data_retention: str | None = None,
) -> None:
    load(
        neo4j_session,
        OpenAIOrganizationSchema(),
        [{"id": ORG_ID}],
        lastupdated=update_tag,
    )
    if data_retention is not None:
        load(
            neo4j_session,
            OpenAIOrganizationDataRetentionSchema(),
            [{"id": ORG_ID, "data_retention": data_retention}],
            lastupdated=update_tag,
        )
    load(
        neo4j_session,
        OpenAIUserSchema(),
        data,
        lastupdated=update_tag,
        ORG_ID=ORG_ID,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: Dict[str, Any]
) -> None:
    GraphJob.from_node_schema(OpenAIUserSchema(), common_job_parameters).run(
        neo4j_session
    )
