from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.devin.util import get_items
from cartography.intel.devin.util import identifier
from cartography.intel.devin.util import role_id
from cartography.intel.devin.util import scope_id
from cartography.intel.devin.util import scoped_id
from cartography.models.devin.idp_group import DevinIdpGroupSchema
from cartography.models.devin.membership import DevinMembershipSchema
from cartography.models.devin.user import DevinServiceUserSchema
from cartography.models.devin.user import DevinUserSchema
from cartography.util import timeit

ENDPOINTS = ("idp-groups", "users", "idp-users", "service-users")


def user_key(enterprise_id: str, user_id: str) -> str:
    return scoped_id(enterprise_id, "user", user_id)


def service_user_key(enterprise_id: str, service_user_id: str) -> str:
    return scoped_id(enterprise_id, "service_user", service_user_id)


def _assignments(
    row: dict[str, Any], field: str, org_id: str | None
) -> Iterator[dict[str, Any]]:
    # Devin lists a principal's assignments in every scope, so keep only this one.
    for assignment in row[field]:
        role_type = assignment["role"]["role_type"]
        if role_type not in ("enterprise", "org"):
            raise ValueError("Unrecognized Devin role scope")
        if org_id is None:
            if role_type == "enterprise" and assignment.get("org_id") is None:
                yield assignment
        elif role_type == "org" and assignment.get("org_id") in (None, org_id):
            yield assignment


@timeit
def get(api: requests.Session, scope_url: str) -> dict[str, list[dict[str, Any]]]:
    return {
        endpoint: get_items(api, f"{scope_url}/members/{endpoint}")
        for endpoint in ENDPOINTS
    }


def transform_groups(
    groups: list[dict[str, Any]], enterprise_id: str, org_id: str | None
) -> list[dict[str, Any]]:
    scope = scope_id(enterprise_id, org_id)
    result = []
    for group in groups:
        name = identifier(group["idp_group_name"])
        result.append(
            {
                "id": f"{scope}/{scoped_id(name)}",
                "idp_group_name": name,
                "org_id": org_id,
                "organization_key": scope if org_id is not None else None,
                "role_keys": [
                    role_id(enterprise_id, a["role"])
                    for a in _assignments(group, "role_assignments", org_id)
                ],
            }
        )
    return result


def transform_users(
    users: list[dict[str, Any]], enterprise_id: str
) -> list[dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for user in users:
        user_id = identifier(user["user_id"])
        result.setdefault(
            user_id,
            {
                "id": user_key(enterprise_id, user_id),
                "user_id": user_id,
                "name": user.get("name"),
                "email": user.get("email"),
            },
        )
    return list(result.values())


def transform_service_users(
    service_users: list[dict[str, Any]], enterprise_id: str
) -> list[dict[str, Any]]:
    result = []
    for service_user in service_users:
        service_user_id = identifier(service_user["service_user_id"])
        result.append(
            {
                "id": service_user_key(enterprise_id, service_user_id),
                "service_user_id": service_user_id,
                "name": service_user.get("name"),
            }
        )
    return result


def transform_memberships(
    principals: list[dict[str, Any]],
    enterprise_id: str,
    org_id: str | None,
    source: str,
) -> list[dict[str, Any]]:
    scope = scope_id(enterprise_id, org_id)
    result = []
    for principal in principals:
        is_service_user = source == "service_user"
        principal_id = identifier(
            principal["service_user_id" if is_service_user else "user_id"]
        )
        # An IdP user gets one membership per group so each role keeps its provenance.
        roles_by_group: dict[str | None, list[str]] = {}
        if source == "idp":
            for assignment in _assignments(principal, "idp_role_assignments", org_id):
                group_name = identifier(assignment["idp_group_name"])
                roles_by_group.setdefault(group_name, []).append(
                    role_id(enterprise_id, assignment["role"])
                )
        else:
            roles_by_group[None] = [
                role_id(enterprise_id, a["role"])
                for a in _assignments(principal, "role_assignments", org_id)
            ]
        for group, role_keys in roles_by_group.items():
            result.append(
                {
                    "id": f"{scope}/{scoped_id(source, principal_id, group or '')}",
                    "principal_id": principal_id,
                    "source": source,
                    "org_id": org_id,
                    "organization_key": scope if org_id is not None else None,
                    "group_name": group,
                    "group_key": (
                        f"{scope}/{scoped_id(group)}" if group is not None else None
                    ),
                    "role_keys": role_keys,
                    "user_key": (
                        None
                        if is_service_user
                        else user_key(enterprise_id, principal_id)
                    ),
                    "service_user_key": (
                        service_user_key(enterprise_id, principal_id)
                        if is_service_user
                        else None
                    ),
                }
            )
    return result


@timeit
def load_members(
    neo4j_session: neo4j.Session,
    groups: list[dict[str, Any]],
    users: list[dict[str, Any]],
    service_users: list[dict[str, Any]],
    memberships: list[dict[str, Any]],
    enterprise_id: str,
    update_tag: int,
) -> None:
    for schema, data in (
        (DevinIdpGroupSchema(), groups),
        (DevinUserSchema(), users),
        (DevinServiceUserSchema(), service_users),
        (DevinMembershipSchema(), memberships),
    ):
        load(
            neo4j_session,
            schema,
            data,
            lastupdated=update_tag,
            ENTERPRISE_ID=enterprise_id,
        )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api: requests.Session,
    scope_url: str,
    enterprise_id: str,
    org_id: str | None,
    update_tag: int,
) -> None:
    members = get(api, scope_url)
    load_members(
        neo4j_session,
        transform_groups(members["idp-groups"], enterprise_id, org_id),
        transform_users(members["users"] + members["idp-users"], enterprise_id),
        transform_service_users(members["service-users"], enterprise_id),
        [
            *transform_memberships(members["users"], enterprise_id, org_id, "direct"),
            *transform_memberships(members["idp-users"], enterprise_id, org_id, "idp"),
            *transform_memberships(
                members["service-users"], enterprise_id, org_id, "service_user"
            ),
        ],
        enterprise_id,
        update_tag,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    for schema in (
        DevinMembershipSchema(),
        DevinIdpGroupSchema(),
        DevinServiceUserSchema(),
        DevinUserSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
