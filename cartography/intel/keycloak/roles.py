from typing import Any
from urllib.parse import quote

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.util import get_paginated
from cartography.intel.keycloak.util import realm_scoped_id
from cartography.models.keycloak.role import KeycloakRoleSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
    client_ids: list[str],
    scope_ids: list[str],
) -> None:
    roles = get(api_session, base_url, common_job_parameters["REALM"], client_ids)
    scope_role_mapping = get_mapping(
        api_session,
        base_url,
        common_job_parameters["REALM"],
        scope_ids,
    )
    transformed_roles = transform(
        roles, scope_role_mapping, common_job_parameters["REALM_ID"]
    )
    load_roles(
        neo4j_session,
        transformed_roles,
        common_job_parameters["REALM"],
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session, base_url: str, realm: str, client_ids: list[str]
) -> list[dict[str, Any]]:
    roles_by_id: dict[str, dict[str, Any]] = {}

    # Get roles at the REALM level
    url = f"{base_url}/admin/realms/{realm}/roles"
    for role in get_paginated(api_session, url, params={"briefRepresentation": False}):
        if role.get("composite", False):
            # If the role is composite, we need to get its composites
            composite_roles = get_paginated(
                api_session,
                f"{base_url}/admin/realms/{realm}/roles-by-id/{role['id']}/composites",
            )
            role["_composite_roles"] = [
                composite_role["id"] for composite_role in composite_roles
            ]
        # Get the direct members
        direct_members = get_paginated(
            api_session,
            f"{base_url}/admin/realms/{realm}/roles/{quote(role['name'])}/users",
        )
        role["_direct_members"] = [member["id"] for member in direct_members]
        roles_by_id[role["id"]] = role

    # Get roles for each client
    for client_id in client_ids:
        url = f"{base_url}/admin/realms/{realm}/clients/{client_id}/roles"
        for role in get_paginated(
            api_session, url, params={"briefRepresentation": False}
        ):
            # If the role is composite, we need to get its composites
            if role.get("composite", False):
                composite_roles = get_paginated(
                    api_session,
                    f"{base_url}/admin/realms/{realm}/roles-by-id/{role['id']}/composites",
                )
                role["_composite_roles"] = [
                    composite_role["id"] for composite_role in composite_roles
                ]
            # Get the direct members
            direct_members = get_paginated(
                api_session,
                f"{base_url}/admin/realms/{realm}/clients/{client_id}/roles/{quote(role['name'])}/users",
            )
            role["_direct_members"] = [member["id"] for member in direct_members]
            roles_by_id[role["id"]] = role
    return list(roles_by_id.values())


@timeit
def get_mapping(
    api_session: requests.Session,
    base_url: str,
    realm: str,
    scope_ids: list[str],
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for scope_id in scope_ids:
        mappings_url = (
            f"{base_url}/admin/realms/{realm}/client-scopes/{scope_id}/scope-mappings"
        )
        req = api_session.get(
            mappings_url,
            timeout=_TIMEOUT,
        )
        req.raise_for_status()
        result[scope_id] = req.json()
    return result


def transform(
    roles: list[dict[str, Any]], scope_role_mapping: dict[str, Any], realm_id: str
) -> list[dict[str, Any]]:
    # Transform the mapping of scopes to roles
    scopes_by_roles: dict[str, list[str]] = {}
    for scope_id, mapping in scope_role_mapping.items():
        for client_details in mapping.get("clientMappings", {}).values():
            for client_mapping in client_details.get("mappings", []):
                scopes_by_roles.setdefault(client_mapping["id"], []).append(scope_id)
        for realm_mapping in mapping.get("realmMappings", []):
            scopes_by_roles.setdefault(realm_mapping["id"], []).append(scope_id)

    ordered_roles = _order_dicts_dfs(
        roles, children_key="_composite_roles", ignore_unknown_children=True
    )
    return [
        {
            **role,
            "id": realm_scoped_id(realm_id, role["id"]),
            "keycloak_id": role["id"],
            # A realm role's container is the realm, so only a client role links to a client.
            "_client_id": (
                realm_scoped_id(realm_id, role["containerId"])
                if role.get("clientRole")
                else None
            ),
            "_composite_roles": [
                realm_scoped_id(realm_id, composite_id)
                for composite_id in role.get("_composite_roles", [])
            ],
            "_direct_members": [
                realm_scoped_id(realm_id, member_id)
                for member_id in role.get("_direct_members", [])
            ],
            "_scope_ids": [
                realm_scoped_id(realm_id, scope_id)
                for scope_id in scopes_by_roles.get(role["id"], [])
            ],
        }
        for role in ordered_roles
    ]


@timeit
def load_roles(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm: str,
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakRoleSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM=realm,
        REALM_ID=realm_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(KeycloakRoleSchema(), common_job_parameters).run(
        neo4j_session
    )


def _order_dicts_dfs(
    nodes: list[dict[str, Any]],
    children_key: str = "children",
    ignore_unknown_children: bool = False,
) -> list[dict[str, Any]]:
    by_id = {n["id"]: n for n in nodes}

    WHITE, GRAY, BLACK = 0, 1, 2  # unvisited, in stack, done
    state: dict[str, int] = {}
    ordered: list[dict[str, Any]] = []

    def visit(node_id: str, path: list[str]) -> None:
        s = state.get(node_id, WHITE)
        if s == GRAY:
            cycle = " -> ".join(path + [node_id])
            raise ValueError(f"Cycle detected: {cycle}")
        if s == BLACK:
            return

        state[node_id] = GRAY
        node = by_id[node_id]

        for child_id in node.get(children_key, []):
            if child_id not in by_id:
                if ignore_unknown_children:
                    continue
                raise KeyError(f"Unknown child id: {child_id}")
            visit(child_id, path + [node_id])

        state[node_id] = BLACK
        ordered.append(node)  # post-order: children before parent

    for nid in by_id:
        if state.get(nid, WHITE) == WHITE:
            visit(nid, [])

    return ordered
