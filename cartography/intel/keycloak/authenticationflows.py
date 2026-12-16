import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.util import realm_scoped_id
from cartography.models.keycloak.authenticationflow import (
    KeycloakAuthenticationFlowSchema,
)
from cartography.util import timeit

logger = logging.getLogger(__name__)
# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> list[dict[str, Any]]:
    authenticationflows = get(
        api_session,
        base_url,
        common_job_parameters["REALM"],
    )
    load_authenticationflows(
        neo4j_session,
        transform(authenticationflows, common_job_parameters["REALM_ID"]),
        common_job_parameters["REALM"],
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)
    return authenticationflows


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    realm: str,
) -> list[dict[str, Any]]:
    url = f"{base_url}/admin/realms/{realm}/authentication/flows"
    req = api_session.get(url, timeout=_TIMEOUT)
    req.raise_for_status()
    return req.json()


def transform(flows: list[dict[str, Any]], realm_id: str) -> list[dict[str, Any]]:
    return [
        {**flow, "id": realm_scoped_id(realm_id, flow["id"]), "keycloak_id": flow["id"]}
        for flow in flows
    ]


@timeit
def load_authenticationflows(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm: str,
    realm_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d Keycloak AuthenticationFlows (%s) into Neo4j.", len(data), realm_id
    )
    load(
        neo4j_session,
        KeycloakAuthenticationFlowSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM=realm,
        REALM_ID=realm_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(
        KeycloakAuthenticationFlowSchema(), common_job_parameters
    ).run(neo4j_session)
