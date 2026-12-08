from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.util import keycloak_realm_id
from cartography.models.keycloak.realm import KeycloakRealmSchema
from cartography.util import run_analysis_job
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> list[dict]:
    realms = transform(get(api_session, base_url), base_url)
    load_realms(neo4j_session, realms, common_job_parameters["UPDATE_TAG"])
    # DEPRECATED: removes the realm nodes that earlier versions keyed on the realm UUID,
    # which no scoped cleanup can reach. Remove in v1.0.0.
    for realm in realms:
        run_analysis_job(
            "keycloak_realm_id_migration.json",
            neo4j_session,
            {**common_job_parameters, "LEGACY_REALM_ID": realm["keycloak_id"]},
        )
    cleanup(neo4j_session, common_job_parameters)
    return realms


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    req = api_session.get(f"{base_url}/admin/realms", timeout=_TIMEOUT)
    req.raise_for_status()
    return req.json()


def transform(realms: list[dict[str, Any]], base_url: str) -> list[dict[str, Any]]:
    return [
        {
            **realm,
            "id": keycloak_realm_id(base_url, realm["realm"]),
            "keycloak_id": realm["id"],
        }
        for realm in realms
    ]


@timeit
def load_realms(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakRealmSchema(),
        data,
        LASTUPDATED=update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(KeycloakRealmSchema(), common_job_parameters).run(
        neo4j_session
    )
