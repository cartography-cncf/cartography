import logging
from collections.abc import Mapping
from typing import Any

from cartography.config import Config
from cartography.intel.azure.resources import RESOURCE_FUNCTIONS

logger = logging.getLogger(__name__)


def extract_identity_principal_ids(identity: Any) -> list[str]:
    """
    Collect the object (principal) ids of a resource's managed identities from
    the ARM `identity` block: the system-assigned principal plus every
    user-assigned identity. These ids match an EntraServicePrincipal.id and an
    AzureRoleAssignment.principal_id, so they anchor the workload-identity
    (RUNS_AS / ASSUMES) edges. Handles both camelCase (ARM wire) and snake_case
    key spellings defensively.
    """
    if not isinstance(identity, dict):
        return []
    ids: list[str] = []
    system_pid = identity.get("principalId") or identity.get("principal_id")
    if system_pid:
        ids.append(system_pid)
    user_assigned = (
        identity.get("userAssignedIdentities")
        or identity.get("user_assigned_identities")
        or {}
    )
    if isinstance(user_assigned, dict):
        for entry in user_assigned.values():
            if isinstance(entry, dict):
                pid = entry.get("principalId") or entry.get("principal_id")
                if pid:
                    ids.append(pid)
    # Preserve order, drop duplicates.
    return list(dict.fromkeys(ids))


def tenant_scoped_management_group_id(tenant_id: str, management_group_id: str) -> str:
    # A management group's ARM ID names only the group, and a group name is unique only
    # within its tenant.
    return f"/tenants/{tenant_id}{management_group_id}"


def copy_properties(data: dict, mapping: Mapping[str, tuple[str, ...]]) -> dict:
    """
    Lift fields out of an ARM `properties` block onto the top level of `data`.

    The current Azure SDK hybrid models serialize `as_dict()` in wire format, so
    resource-specific fields live under `properties` with camelCase names. The graph
    models read flat snake_case keys, so each mapping entry names the target key and
    the wire spellings to look for, in order of preference. Existing top-level keys
    are never overwritten.
    """
    properties = data.get("properties") or {}
    for target, sources in mapping.items():
        if target in data:
            continue
        for source in sources:
            if source in properties:
                data[target] = properties[source]
                break
    return data


def rename_keys(data: Any, mapping: Mapping[str, str]) -> Any:
    """
    Alias camelCase wire keys of a nested ARM object to the snake_case names the graph
    models read. Returns `data` untouched when it is not a dict, so callers can pipe
    optional nested blocks straight through.
    """
    if not isinstance(data, dict):
        return data
    for target, source in mapping.items():
        if target not in data and source in data:
            data[target] = data[source]
    return data


def get_resource_group_from_id(resource_id: str) -> str:
    """
    Helper function to parse the resource group name from a full resource ID string.
    e.g. /subscriptions/sub_id/resourceGroups/rg_name/providers/...
    """
    parts = resource_id.lower().split("/")
    rg_index = parts.index("resourcegroups")
    return parts[rg_index + 1]


def parse_and_validate_azure_requested_syncs(azure_requested_syncs: str) -> list[str]:
    validated_resources: list[str] = []
    for resource in azure_requested_syncs.split(","):
        resource = resource.strip()

        if resource in RESOURCE_FUNCTIONS:
            validated_resources.append(resource)
        else:
            valid_syncs = ", ".join(RESOURCE_FUNCTIONS)
            raise ValueError(
                "Error parsing `azure-requested-syncs`. You specified "
                f'"{azure_requested_syncs}". Please check that your string is '
                'formatted properly. Example valid input looks like "rbac,compute" '
                'or "storage, sql". Our full list of valid values is: '
                f"{valid_syncs}.",
            )
    return validated_resources


def requested_azure_syncs(config: Config) -> set[str] | None:
    """Return the requested Azure resources, or None to sync everything."""
    if not config.azure_requested_syncs:
        return None
    return set(parse_and_validate_azure_requested_syncs(config.azure_requested_syncs))
