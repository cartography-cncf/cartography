from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.util import realm_scoped_id
from cartography.models.keycloak.scope import KeycloakScopeSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> list[dict[str, Any]]:
    scopes = get(
        api_session,
        base_url,
        common_job_parameters["REALM"],
    )
    load_scopes(
        neo4j_session,
        transform(scopes, common_job_parameters["REALM_ID"]),
        common_job_parameters["REALM"],
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)
    return scopes


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    realm: str,
) -> list[dict[str, Any]]:
    url = f"{base_url}/admin/realms/{realm}/client-scopes"
    req = api_session.get(url, timeout=_TIMEOUT)
    req.raise_for_status()
    return req.json()


def transform(scopes: list[dict[str, Any]], realm_id: str) -> list[dict[str, Any]]:
    return [
        {
            **scope,
            "id": realm_scoped_id(realm_id, scope["id"]),
            "keycloak_id": scope["id"],
        }
        for scope in scopes
    ]


@timeit
def load_scopes(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm: str,
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakScopeSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM=realm,
        REALM_ID=realm_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(KeycloakScopeSchema(), common_job_parameters).run(
        neo4j_session
    )
