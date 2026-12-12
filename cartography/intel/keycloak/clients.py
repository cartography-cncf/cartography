from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.users import transform as transform_users
from cartography.intel.keycloak.util import get_paginated
from cartography.intel.keycloak.util import realm_scoped_id
from cartography.models.keycloak.client import KeycloakClientSchema
from cartography.models.keycloak.client import KeycloakClientToFlowMatchLink
from cartography.models.keycloak.user import KeycloakUserSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
    realm_default_flows: dict[str, Any],
) -> list[dict]:
    clients = get(
        api_session,
        base_url,
        common_job_parameters["REALM"],
    )
    transformed_clients, service_accounts, flows_binding = transform(
        clients, realm_default_flows, common_job_parameters["REALM_ID"]
    )
    load_service_accounts(
        neo4j_session,
        service_accounts,
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    load_clients(
        neo4j_session,
        transformed_clients,
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    load_flow_bindings(
        neo4j_session,
        flows_binding,
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)
    return clients


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    realm: str,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    url = f"{base_url}/admin/realms/{realm}/clients"
    for client in get_paginated(
        api_session, url, params={"briefRepresentation": False}
    ):
        # Check if the client has a service account user
        if "service_account" in client.get("defaultClientScopes", []):
            # Get service account user for each client
            service_account_url = f"{base_url}/admin/realms/{realm}/clients/{client['id']}/service-account-user"
            sa_req = api_session.get(
                service_account_url,
                timeout=_TIMEOUT,
                params={"briefRepresentation": False},
            )
            sa_req.raise_for_status()
            client["service_account_user"] = sa_req.json()
        result.append(client)
    return result


def transform(
    clients: list[dict[str, Any]], default_flows: dict[str, Any], realm_id: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    transformed_clients = []
    service_accounts = []
    flow_bindings = []
    for client in clients:
        transformed_client = {
            **client,
            "id": realm_scoped_id(realm_id, client["id"]),
            "keycloak_id": client["id"],
        }
        sa = transformed_client.pop("service_account_user", None)
        if sa:
            service_accounts.append(sa)
            transformed_client["_service_account_user_id"] = realm_scoped_id(
                realm_id, sa["id"]
            )

        for flow_name, default_flow_id in default_flows.items():
            flow_id = default_flow_id
            default_flow = True
            if client.get("authenticationFlowBindingOverrides", {}).get(flow_name):
                flow_id = client["authenticationFlowBindingOverrides"][flow_name]
                default_flow = False
            flow_bindings.append(
                {
                    "client_id": transformed_client["id"],
                    "flow_name": flow_name,
                    "flow_id": realm_scoped_id(realm_id, flow_id) if flow_id else None,
                    "default_flow": default_flow,
                }
            )

        transformed_clients.append(transformed_client)
    return (
        transformed_clients,
        transform_users(service_accounts, realm_id),
        flow_bindings,
    )


@timeit
def load_clients(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakClientSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM_ID=realm_id,
    )


@timeit
def load_service_accounts(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakUserSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM_ID=realm_id,
    )


@timeit
def load_flow_bindings(
    neo4j_session: neo4j.Session,
    biddings: list[dict[str, Any]],
    realm_id: str,
    update_tag: int,
) -> None:
    load_matchlinks(
        neo4j_session,
        KeycloakClientToFlowMatchLink(),
        biddings,
        LASTUPDATED=update_tag,
        _sub_resource_label="KeycloakRealm",
        _sub_resource_id=realm_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(KeycloakClientSchema(), common_job_parameters).run(
        neo4j_session
    )
    # It's OK to cleanup users here as it will not clean the regular users (which have the same UPDATE_TAG)
    GraphJob.from_node_schema(KeycloakUserSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_matchlink(
        KeycloakClientToFlowMatchLink(),
        sub_resource_label="KeycloakRealm",
        sub_resource_id=common_job_parameters["REALM_ID"],
        update_tag=common_job_parameters["UPDATE_TAG"],
    ).run(
        neo4j_session,
    )
