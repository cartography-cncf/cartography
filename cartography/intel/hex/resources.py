from typing import Any

from cartography.intel.hex.client import HexAPIError
from cartography.intel.hex.client import identifier
from cartography.intel.hex.client import object_value

_ACCESS_LEVELS = ("NONE", "QUERY", "VIEW_RESULTS")


def _text(record: dict[str, Any], field: str, *, required: bool = False) -> str | None:
    value = record.get(field)
    if isinstance(value, str) or (value is None and not required):
        return value
    raise HexAPIError(f"Hex returned an invalid {field} field")


def _boolean(record: dict[str, Any], field: str) -> bool | None:
    value = record.get(field)
    if value is None or isinstance(value, bool):
        return value
    raise HexAPIError(f"Hex returned an invalid {field} field")


def _id_properties(record: dict[str, Any], workspace_id: str) -> dict[str, str]:
    provider_id = identifier(record.get("id"))
    return {"id": f"{workspace_id}/{provider_id}", "provider_id": provider_id}


def transform_user(record: dict[str, Any], workspace_id: str) -> dict[str, Any]:
    return {
        **_id_properties(record, workspace_id),
        "name": _text(record, "name"),
        "email": _text(record, "email", required=True),
        "role": _text(record, "role", required=True),
        "last_login_date": _text(record, "lastLoginDate"),
    }


def transform_group(record: dict[str, Any], workspace_id: str) -> dict[str, Any]:
    return {
        **_id_properties(record, workspace_id),
        "name": _text(record, "name", required=True),
        "created_at": _text(record, "createdAt", required=True),
    }


def _access(value: Any, *, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str) or value not in _ACCESS_LEVELS:
        raise HexAPIError("Hex returned an invalid data connection access level")
    return value


def _sharing(value: Any) -> dict[str, Any]:
    sharing = object_value(value, "sharing") if value is not None else {}
    workspace = object_value(sharing.get("workspace", {}), "workspace sharing")
    groups = sharing.get("groups")
    group_access = None
    if groups is not None:
        if not isinstance(groups, list):
            raise HexAPIError(
                "Hex returned an invalid data connection group grant list"
            )
        group_access = []
        for entry in groups:
            grant = object_value(entry, "group grant")
            group = object_value(grant.get("group"), "grant group")
            group_id = identifier(group.get("id"))
            group_access.append(f"{group_id}:{_access(grant.get('access'))}")
    return {
        "public_access": _access(workspace.get("public"), optional=True),
        "guests_access": _access(workspace.get("guests"), optional=True),
        "members_access": _access(workspace.get("members"), optional=True),
        "group_access": group_access,
    }


def transform_connection(record: dict[str, Any], workspace_id: str) -> dict[str, Any]:
    return {
        **_id_properties(record, workspace_id),
        "name": _text(record, "name", required=True),
        "type": _text(record, "type", required=True),
        "description": _text(record, "description"),
        "connect_via_ssh": _boolean(record, "connectViaSsh"),
        "allow_writeback_cells": _boolean(record, "allowWritebackCells"),
        "include_magic": _boolean(record, "includeMagic"),
        **_sharing(record.get("sharing")),
    }
