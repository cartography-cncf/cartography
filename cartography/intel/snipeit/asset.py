import logging
from typing import Any
from typing import Dict
from typing import List

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.models.snipeit.asset import SnipeitAssetSchema
from cartography.models.snipeit.tenant import SnipeitTenantSchema
from cartography.util import timeit

from .util import call_snipeit_api
from .util import snipeit_scoped_id

logger = logging.getLogger(__name__)


@timeit
def get(base_uri: str, token: str) -> List[Dict]:
    api_endpoint = "/api/v1/hardware"
    results: List[Dict[str, Any]] = []
    while True:
        offset = len(results)
        api_endpoint = f"{api_endpoint}?order='asc'&offset={offset}"
        response = call_snipeit_api(api_endpoint, base_uri, token)
        results.extend(response["rows"])

        total = response["total"]
        results_count = len(results)
        if results_count >= total:
            break

    return results


def transform(assets: List[Dict[str, Any]], base_uri: str) -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for asset in assets:
        assigned_to = asset.get("assigned_to") or {}
        result.append(
            {
                **asset,
                "id": snipeit_scoped_id(base_uri, "hardware", asset["id"]),
                "asset_id": asset["id"],
                # An asset can also be checked out to a location or to another asset.
                "assigned_user_id": (
                    snipeit_scoped_id(base_uri, "users", assigned_to["id"])
                    if assigned_to.get("type") == "user"
                    else None
                ),
            }
        )
    return result


@timeit
def load_assets(
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict,
    data: List[Dict[str, Any]],
) -> None:
    # Create the SnipeIT Tenant
    load(
        neo4j_session,
        SnipeitTenantSchema(),
        [{"id": common_job_parameters["TENANT_ID"]}],
        lastupdated=common_job_parameters["UPDATE_TAG"],
    )

    load(
        neo4j_session,
        SnipeitAssetSchema(),
        data,
        lastupdated=common_job_parameters["UPDATE_TAG"],
        TENANT_ID=common_job_parameters["TENANT_ID"],
    )


@timeit
def cleanup(neo4j_session: neo4j.Session, common_job_parameters: Dict) -> None:
    GraphJob.from_node_schema(SnipeitAssetSchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict,
    base_uri: str,
    token: str,
) -> None:
    assets = transform(get(base_uri=base_uri, token=token), base_uri)
    load_assets(
        neo4j_session=neo4j_session,
        common_job_parameters=common_job_parameters,
        data=assets,
    )
    cleanup(neo4j_session, common_job_parameters)
