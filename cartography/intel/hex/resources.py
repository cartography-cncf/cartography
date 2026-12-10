from typing import Any

from cartography.intel.hex.client import HexAPIError
from cartography.intel.hex.client import identifier
from cartography.intel.hex.client import object_value

_ACCESS_LEVELS = ("NONE", "QUERY", "VIEW_RESULTS")


def _text(record: dict[str, Any], field: str) -> str | None:
    value = record.get(field)
    if isinstance(value, str) or value is None:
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
        "email": _text(record, "email"),
        "role": _text(record, "role"),
        "last_login_date": _text(record, "lastLoginDate"),
    }


def transform_group(record: dict[str, Any], workspace_id: str) -> dict[str, Any]:
    return {
        **_id_properties(record, workspace_id),
        "name": _text(record, "name"),
        "created_at": _text(record, "createdAt"),
    }


def _access(value: Any, *, optional: bool = False) -> str | None:
    if value is None and optional:
        return None
    if not isinstance(value, str) or value not in _ACCESS_LEVELS:
        raise HexAPIError("Hex returned an invalid data connection access level")
    return value


def _sharing(value: Any, group_ids: set[str]) -> dict[str, Any]:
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
            if group_id not in group_ids:
                raise HexAPIError(
                    "Hex grant references a group missing from the workspace listing"
                )
            group_access.append(f"{group_id}:{_access(grant.get('access'))}")
    return {
        "public_access": _access(workspace.get("public"), optional=True),
        "guests_access": _access(workspace.get("guests"), optional=True),
        "members_access": _access(workspace.get("members"), optional=True),
        "group_access": group_access,
    }


def transform_connection(
    record: dict[str, Any], workspace_id: str, group_ids: set[str]
) -> dict[str, Any]:
    reported = record.get("sensitivity")
    sensitivity = object_value(reported, "sensitivity") if reported is not None else {}
    reason = _text(sensitivity, "overrideReason")
    if reason not in (None, "USER_SCOPED_OAUTH_RESULTS"):
        raise HexAPIError("Hex returned an invalid sensitivity override reason")
    refresh_access = _text(record, "schemaRefreshAccess")
    if refresh_access not in (None, "ADMINS", "USERS_WITH_QUERY_ACCESS"):
        raise HexAPIError("Hex returned an invalid schema refresh access level")
    return {
        **_id_properties(record, workspace_id),
        "sensitivity_configured": _boolean(sensitivity, "configured"),
        "sensitivity_effective": _boolean(sensitivity, "effective"),
        "sensitivity_override_reason": reason,
        "schema_refresh_access": refresh_access,
        "name": _text(record, "name"),
        "type": _text(record, "type"),
        "description": _text(record, "description"),
        "connect_via_ssh": _boolean(record, "connectViaSsh"),
        "allow_writeback_cells": _boolean(record, "allowWritebackCells"),
        "include_magic": _boolean(record, "includeMagic"),
        **_sharing(record.get("sharing"), group_ids),
    }
