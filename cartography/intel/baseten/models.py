from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.baseten.util import get_json
from cartography.intel.baseten.util import team_id_for_name
from cartography.models.baseten.model import BasetenModelSchema
from cartography.util import timeit


@timeit
def sync(
    neo4j_session: neo4j.Session,
    models: list[dict[str, Any]],
    common_job_parameters: dict[str, Any],
    team_ids_by_name: dict[str, str],
) -> None:
    load_models(
        neo4j_session,
        transform(models, team_ids_by_name),
        common_job_parameters["ORG_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return get_json(api_session, f"{base_url}/v1/models")["models"]


def transform(
    models: list[dict[str, Any]],
    team_ids_by_name: dict[str, str],
) -> list[dict[str, Any]]:
    return [
        {
            **model,
            "team_id": team_id_for_name(team_ids_by_name, model.get("team_name")),
        }
        for model in models
    ]


@timeit
def load_models(
    neo4j_session: neo4j.Session,
    models: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        BasetenModelSchema(),
        models,
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(BasetenModelSchema(), common_job_parameters).run(
        neo4j_session,
    )
