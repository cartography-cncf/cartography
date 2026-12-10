import logging
import re
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.fivetran.client import FivetranClient
from cartography.intel.fivetran.client import FivetranError
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.fivetran.account import FivetranAccountSchema
from cartography.models.fivetran.connection import FivetranConnectionSchema
from cartography.models.fivetran.destination import FivetranDestinationSchema
from cartography.models.fivetran.group import FivetranGroupSchema
from cartography.models.fivetran.relationships import FivetranMembershipRel
from cartography.models.fivetran.role import FivetranRoleSchema
from cartography.models.fivetran.user import FivetranUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

MAX_GROUPS = 1_000
MAX_RECORDS = 100_000
_ID = re.compile(r"[A-Za-z0-9_~-][A-Za-z0-9._~-]*")

Row = dict[str, Any]

_USERS = {
    "email": str,
    "role": str,
    "active": bool,
    "has_api_key": bool,
    "verified": bool,
    "invited": bool,
    "given_name": str,
    "family_name": str,
    "created_at": str,
    "logged_in_at": str,
    "user_type": str,
}
_ROLES = {
    "name": str,
    "description": str,
    "is_custom": bool,
    "is_deprecated": bool,
    "replacement_role_name": str,
}
_GROUPS = {"name": str, "created_at": str}
_DESTINATIONS = {
    "service": str,
    "region": str,
    "time_zone_offset": str,
    "setup_status": str,
    "networking_method": str,
}
_CONNECTIONS = {
    "service": str,
    "schema": str,
    "paused": bool,
    "networking_method": str,
    "private_link_id": str,
    "proxy_agent_id": str,
    "hybrid_deployment_agent_id": str,
    "sync_frequency": int,
    "connected_by": str,
    "created_at": str,
    "succeeded_at": str,
    "failed_at": str,
}
_CONNECTION_STATUS = {"setup_state": str, "sync_state": str}


@dataclass
class Snapshot:
    account: Row
    resources: dict[str, list[Row]] = field(default_factory=dict)
    memberships: list[Row] = field(default_factory=list)
    count: int = 0

    def bounded(self, rows: Iterator[Row]) -> Iterator[Row]:
        for row in rows:
            self.count += 1
            if self.count > MAX_RECORDS:
                raise FivetranError(
                    "Fivetran account exceeded the snapshot record limit"
                )
            yield row


def _required_text(row: Row, field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise FivetranError(f"Missing or invalid Fivetran {field}")
    return value


def _provider_id(row: Row, field: str = "id") -> str:
    value = _required_text(row, field)
    if not _ID.fullmatch(value):
        raise FivetranError(f"Invalid Fivetran identifier in {field}")
    return value


def _select(row: Row, fields: Mapping[str, type]) -> Row:
    selected = {}
    for key, expected in fields.items():
        value = row.get(key)
        if value is not None and type(value) is not expected:
            raise FivetranError(f"Invalid Fivetran field type for {key}")
        selected[key] = value
    return selected


def _scoped(account_id: str, provider_id: str) -> str:
    return f"{account_id}/{provider_id}"


def _resource(account_id: str, provider_id: str, metadata: Row) -> Row:
    return {
        "id": _scoped(account_id, provider_id),
        "provider_id": provider_id,
        **metadata,
    }


def _group_resource(
    row: Row, account_id: str, group_id: str, fields: Mapping[str, type]
) -> Row:
    if _provider_id(row, "group_id") != group_id:
        raise FivetranError("Fivetran resource belongs to an unexpected group")
    return _resource(
        account_id,
        _provider_id(row),
        {
            **_select(row, fields),
            "group_id": group_id,
            "scoped_group_id": _scoped(account_id, group_id),
        },
    )


def _role(row: Row, account_id: str) -> Row:
    name = _required_text(row, "name")
    scope = row.get("scope")
    if not isinstance(scope, list) or not all(
        isinstance(value, str) and value for value in scope
    ):
        raise FivetranError("Invalid Fivetran role scope")
    return _resource(account_id, name, {**_select(row, _ROLES), "scope": scope})


def _connection(row: Row, account_id: str, group_id: str, user_ids: set[str]) -> Row:
    result = _group_resource(row, account_id, group_id, _CONNECTIONS)
    status = row.get("status")
    if not isinstance(status, dict):
        raise FivetranError("Missing or invalid Fivetran connection status")
    actor = result["connected_by"]
    return {
        **result,
        **_select(status, _CONNECTION_STATUS),
        "scoped_connected_by": (
            _scoped(account_id, actor) if actor in user_ids else None
        ),
    }


def _role_name(value: str | None) -> str | None:
    return value if value and value.strip() else None


def _unique_ids(rows: list[Row]) -> set[str]:
    ids = {row["provider_id"] for row in rows}
    if len(ids) != len(rows):
        raise FivetranError("Duplicate Fivetran resource identifiers in listing")
    return ids


def read_snapshot(client: FivetranClient, account_id: str) -> Snapshot:
    account = client.get("/account/info")
    if _provider_id(account, "account_id") != account_id:
        raise FivetranError(
            "Fivetran credentials do not match the configured account ID"
        )
    name = _select(account, {"account_name": str})["account_name"]
    snapshot = Snapshot({"id": account_id, "name": name or account_id})

    roles = [_role(row, account_id) for row in snapshot.bounded(client.list("/roles"))]
    role_names = _unique_ids(roles)
    users = []
    for row in snapshot.bounded(client.list("/users")):
        user = _resource(account_id, _provider_id(row), _select(row, _USERS))
        role_name = _role_name(user["role"])
        user["role"] = role_name
        user["scoped_role_id"] = (
            _scoped(account_id, role_name) if role_name in role_names else None
        )
        users.append(user)
    user_ids = _unique_ids(users)

    groups: list[Row] = []
    for row in snapshot.bounded(client.list("/groups")):
        if len(groups) >= MAX_GROUPS:
            raise FivetranError("Fivetran account exceeded the group fan-out limit")
        groups.append(_resource(account_id, _provider_id(row), _select(row, _GROUPS)))
    group_ids = _unique_ids(groups)

    # A group has no destination until one is set up, so list destinations once
    # and join on the group ID instead of reading each group's destination.
    destinations_by_group: dict[str, Row] = {}
    for row in snapshot.bounded(client.list("/destinations")):
        group_id = _provider_id(row, "group_id")
        if _provider_id(row) != group_id:
            raise FivetranError("Fivetran destination ID does not match its group ID")
        if group_id in destinations_by_group:
            raise FivetranError("Duplicate Fivetran resource identifiers in listing")
        if group_id not in group_ids:
            logger.warning(
                "Skipping Fivetran destination %s: its group is missing from the "
                "group listing.",
                group_id,
            )
            continue
        destinations_by_group[group_id] = row

    destinations = []
    connections: list[Row] = []
    for group in groups:
        group_id = group["provider_id"]
        members: set[str] = set()
        for row in snapshot.bounded(client.list(f"/groups/{group_id}/users")):
            user_id = _provider_id(row)
            if user_id in members:
                raise FivetranError("Duplicate Fivetran group member")
            members.add(user_id)
            role = row.get("role")
            if role is not None and not isinstance(role, str):
                raise FivetranError("Invalid Fivetran group member role")
            if user_id not in user_ids:
                logger.warning(
                    "Skipping membership of Fivetran user %s in group %s: the user "
                    "is missing from the user listing.",
                    user_id,
                    group_id,
                )
                continue
            snapshot.memberships.append(
                {
                    "user_id": _scoped(account_id, user_id),
                    "group_id": group["id"],
                    "role": _role_name(role),
                }
            )
        destination = destinations_by_group.get(group_id)
        if destination is not None:
            destinations.append(
                _group_resource(destination, account_id, group_id, _DESTINATIONS)
            )
        connections.extend(
            _connection(row, account_id, group_id, user_ids)
            for row in snapshot.bounded(client.list(f"/groups/{group_id}/connections"))
        )
    _unique_ids(connections)
    snapshot.resources = {
        "FivetranRole": roles,
        "FivetranUser": users,
        "FivetranGroup": groups,
        "FivetranDestination": destinations,
        "FivetranConnection": connections,
    }
    return snapshot


@timeit
def sync(
    neo4j_session: neo4j.Session,
    account_id: str,
    api_key: str,
    api_secret: str,
    update_tag: int,
) -> None:
    with FivetranClient(api_key, api_secret) as client:
        snapshot = read_snapshot(client, account_id)

    account = FivetranAccountSchema()
    membership = FivetranMembershipRel()
    schemas: tuple[CartographyNodeSchema, ...] = (
        FivetranRoleSchema(),
        FivetranUserSchema(),
        FivetranGroupSchema(),
        FivetranDestinationSchema(),
        FivetranConnectionSchema(),
    )
    load(neo4j_session, account, [snapshot.account], lastupdated=update_tag)
    for schema in schemas:
        load(
            neo4j_session,
            schema,
            snapshot.resources[schema.label],
            lastupdated=update_tag,
            ACCOUNT_ID=account_id,
        )
    load_matchlinks(
        neo4j_session,
        membership,
        snapshot.memberships,
        lastupdated=update_tag,
        _sub_resource_label=account.label,
        _sub_resource_id=account_id,
    )
    GraphJob.from_matchlink(membership, account.label, account_id, update_tag).run(
        neo4j_session
    )
    for schema in reversed(schemas):
        GraphJob.from_node_schema(
            schema, {"UPDATE_TAG": update_tag, "ACCOUNT_ID": account_id}
        ).run(neo4j_session)
