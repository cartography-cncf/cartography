from typing import Any
from typing import Dict
from typing import List

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.openai.util import org_scoped_user_id
from cartography.intel.openai.util import paginated_get
from cartography.models.openai.apikey import OpenAIApiKeySchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: Dict[str, Any],
    project_id: str,
) -> set[str]:
    apikeys = get(
        api_session,
        common_job_parameters["BASE_URL"],
        project_id,
    )
    transformed_apikeys = transform(apikeys, common_job_parameters["ORG_ID"])
    load_apikeys(
        neo4j_session,
        transformed_apikeys,
        project_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)
    return {key["id"] for key in transformed_apikeys}


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    project_id: str,
) -> List[Dict[str, Any]]:
    return list(
        paginated_get(
            api_session,
            "{base_url}/organization/projects/{project_id}/api_keys".format(
                base_url=base_url,
                project_id=project_id,
            ),
            timeout=_TIMEOUT,
        )
    )


def transform(
    apikeys: List[Dict[str, Any]],
    org_id: str,
) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for apikey in apikeys:
        if apikey["owner"]["type"] == "user":
            # OpenAI marks the owner's user object optional; without it the key has no owner edge.
            user_id = (apikey["owner"].get("user") or {}).get("id")
            if user_id:
                apikey["owner_user_id"] = org_scoped_user_id(org_id, user_id)
        else:
            apikey["owner_sa_id"] = apikey["owner"]["service_account"]["id"]
        result.append(apikey)
    return result


@timeit
def load_apikeys(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    project_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        OpenAIApiKeySchema(),
        data,
        lastupdated=update_tag,
        project_id=project_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: Dict[str, Any]
) -> None:
    GraphJob.from_node_schema(OpenAIApiKeySchema(), common_job_parameters).run(
        neo4j_session
    )
