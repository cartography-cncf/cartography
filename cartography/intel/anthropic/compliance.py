import logging
from hashlib import sha256
from typing import Any
from typing import TypeGuard
from uuid import UUID

import neo4j
import requests

from cartography.client.core.tx import run_write_query
from cartography.intel.anthropic.util import TIMEOUT
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Maps Compliance API setting names to AnthropicOrganization properties. These
# settings carry a scalar or a list of strings that is stored as is.
SETTINGS = {
    "access_transparency_enabled": "access_transparency_enabled",
    "account_session_duration_seconds": "account_session_duration_seconds",
    "allowed_invite_domains": "allowed_invite_domains",
    "api_workbench_feedback_collection_enabled": (
        "api_workbench_feedback_collection_enabled"
    ),
    "api_zero_data_retention_enabled": "api_zero_data_retention_enabled",
    "claude_ai_chat_external_sharing_enabled": (
        "claude_ai_chat_external_sharing_enabled"
    ),
    "claude_ai_feedback_collection_enabled": "claude_ai_feedback_collection_enabled",
    "claude_code_desktop_bypass_permissions_enabled": (
        "claude_code_desktop_bypass_permissions_enabled"
    ),
    "claude_code_trusted_devices_required": "claude_code_trusted_devices_required",
    "claude_enterprise_claude_code_zero_data_retention_enabled": (
        "claude_code_zero_data_retention_enabled"
    ),
    "cmek_enabled": "cmek_enabled",
    "code_execution_enabled": "code_execution_enabled",
    "code_execution_network_egress_enabled": "code_execution_network_egress_enabled",
    "connector_tools_default_always_allow": "connector_tools_default_always_allow",
    "content_redaction_enabled": "content_redaction_enabled",
    "desktop_extension_allowlist_enabled": "desktop_extension_allowlist_enabled",
    "directory_sync_enabled": "directory_sync_enabled",
    "frontier_data_use_enabled": "frontier_data_use_enabled",
    "hipaa_compliance_enabled": "hipaa_compliance_enabled",
    "ip_allowlist_enabled": "ip_allowlist_enabled",
    "ip_allowlist_ip_ranges": "ip_allowlist_ip_ranges",
    "public_projects_enabled": "public_projects_enabled",
    "sso_claude_ai_enforced": "sso_claude_ai_enforced",
    "sso_console_enforced": "sso_console_enforced",
    "sso_enabled": "sso_enabled",
    "sso_provisioning_mode": "sso_provisioning_mode",
    "web_search_enabled": "web_search_enabled",
}

PAGE_SIZE = 1000
MAX_PAGES = 100

# Settings whose structured value is flattened into lists of strings.
DATA_RETENTION_PROPERTY = "data_retention_periods"
VERIFIED_DOMAIN_PROPERTIES = (
    "verified_domains",
    "sso_claude_ai_enforced_domains",
    "sso_console_enforced_domains",
)
IDENTITY_PROVIDER_PROPERTIES = (
    "identity_provider_ids",
    "sso_identity_provider_ids",
    "directory_sync_identity_provider_ids",
)
PROPERTIES = (
    *SETTINGS.values(),
    DATA_RETENTION_PROPERTY,
    *VERIFIED_DOMAIN_PROPERTIES,
    *IDENTITY_PROVIDER_PROPERTIES,
)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    update_tag: int,
    compliance_key: str,
) -> None:
    covered_ids = [org["uuid"] for org in get_organizations(api_session, base_url)]
    organizations = []
    for org_uuid in covered_ids:
        settings = get_settings(api_session, base_url, org_uuid)
        if settings is None:
            continue
        try:
            properties = transform(settings)
        except ValueError as exc:
            logger.warning(
                "Invalid Anthropic settings for %s; skipping: %s", org_uuid, exc
            )
            continue
        if properties:
            organizations.append({"id": org_uuid, "properties": properties})
    fingerprint = sha256(compliance_key.encode()).hexdigest()
    load_organizations(neo4j_session, organizations, update_tag, fingerprint)
    clear_removed_coverage(neo4j_session, covered_ids, fingerprint)


@timeit
def get_organizations(
    api_session: requests.Session,
    base_url: str,
) -> list[dict[str, Any]]:
    """List the organizations the Compliance Access Key covers.

    Raises ValueError when the response is malformed or pagination doesn't
    end, so a partial list is never treated as complete.
    """
    organizations: list[dict[str, Any]] = []
    params: dict[str, str | int] = {"limit": PAGE_SIZE}
    seen_pages: set[str] = set()
    seen_orgs: set[str] = set()
    for _ in range(MAX_PAGES):
        response = api_session.get(
            f"{base_url}/compliance/organizations",
            params=params,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, list):
            raise ValueError("Anthropic organization list has no data array.")
        has_more = body.get("has_more")
        if not isinstance(has_more, bool):
            raise ValueError("Anthropic organization list has no boolean has_more.")
        for org in data:
            org_uuid = org.get("uuid") if isinstance(org, dict) else None
            if not _valid_uuid(org_uuid):
                raise ValueError("Anthropic organization list has an invalid UUID.")
            if org_uuid in seen_orgs:
                raise ValueError("Anthropic organization list repeated a UUID.")
            seen_orgs.add(org_uuid)
            organizations.append(org)
        if not has_more:
            return organizations
        next_page = body.get("next_page")
        if not isinstance(next_page, str) or not next_page.strip():
            raise ValueError(
                "Anthropic organization list has more pages but no cursor."
            )
        if next_page in seen_pages:
            raise ValueError("Anthropic organization list repeated a page cursor.")
        seen_pages.add(next_page)
        params = {"limit": PAGE_SIZE, "page": next_page}
    raise ValueError(
        f"Anthropic organization list exceeded {MAX_PAGES} pages.",
    )


def _valid_uuid(value: object) -> TypeGuard[str]:
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


@timeit
def get_settings(
    api_session: requests.Session,
    base_url: str,
    org_uuid: str,
) -> list[dict[str, Any]] | None:
    """Return the organization's effective settings, or None to skip it.

    A 404 or an incomplete response returns None so the organization keeps
    the values from its last good sync. Other HTTP errors raise.
    """
    response = api_session.get(
        f"{base_url}/compliance/organizations/{org_uuid}/settings",
        timeout=TIMEOUT,
    )
    if response.status_code == 404:
        logger.warning(
            "Anthropic organization settings are not available for %s; skipping.",
            org_uuid,
        )
        return None
    response.raise_for_status()
    try:
        body = response.json()
    except requests.exceptions.JSONDecodeError:
        body = None
    organization_id = body.get("organization_id") if isinstance(body, dict) else None
    settings = body.get("settings") if isinstance(body, dict) else None
    if (
        not _valid_uuid(organization_id)
        or organization_id != org_uuid
        or not isinstance(settings, list)
        or not settings
        or not all(isinstance(setting, dict) for setting in settings)
    ):
        logger.warning(
            "Anthropic organization settings for %s are incomplete or mismatched; skipping.",
            org_uuid,
        )
        return None
    return settings


def transform(settings: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate reported settings and flatten them into a sparse property update."""
    properties: dict[str, Any] = {}
    seen: set[str] = set()
    for setting in settings:
        name = setting.get("name")
        if (
            not isinstance(name, str)
            or not name
            or name in seen
            or "value" not in setting
        ):
            raise ValueError("Missing or duplicate setting name, or missing value.")
        seen.add(name)
        value = setting["value"]
        if name in SETTINGS:
            if name == "account_session_duration_seconds":
                valid = value is None or type(value) is int
            elif name == "sso_provisioning_mode":
                valid = isinstance(value, str) and bool(value)
            elif name in ("allowed_invite_domains", "ip_allowlist_ip_ranges"):
                valid = isinstance(value, list) and all(
                    isinstance(item, str) for item in value
                )
            else:
                valid = isinstance(value, bool)
            if not valid:
                raise ValueError(f"Invalid value for {name}.")
            properties[SETTINGS[name]] = value
        elif name == "data_retention_periods":
            properties[DATA_RETENTION_PROPERTY] = _retention_periods(value)
        elif name == "verified_domains":
            properties.update(
                _flatten_items(
                    name,
                    value,
                    "domain",
                    VERIFIED_DOMAIN_PROPERTIES,
                    ("sso_claude_ai_enforced", "sso_console_enforced"),
                )
            )
        elif name == "identity_providers":
            properties.update(
                _flatten_items(
                    name,
                    value,
                    "id",
                    IDENTITY_PROVIDER_PROPERTIES,
                    ("sso_enabled", "directory_sync_enabled"),
                )
            )
    return properties


def _flatten_items(
    name: str,
    items: Any,
    key: str,
    properties: tuple[str, str, str],
    flags: tuple[str, str],
) -> dict[str, list[str]]:
    if not isinstance(items, list) or not all(
        isinstance(item, dict)
        and isinstance(item.get(key), str)
        and item[key]
        and all(isinstance(item.get(flag), bool) for flag in flags)
        for item in items
    ):
        raise ValueError(f"Invalid value for {name}.")
    return {
        properties[0]: [item[key] for item in items],
        **{
            prop: [item[key] for item in items if item[flag]]
            for prop, flag in zip(properties[1:], flags)
        },
    }


def _retention_periods(periods: Any) -> list[str]:
    """Render each retention period as a string."""
    if not isinstance(periods, dict):
        raise ValueError("Invalid value for data_retention_periods.")
    rendered = []
    for data_type, period in sorted(periods.items()):
        if isinstance(period, dict):
            if period.get("type") == "indefinite":
                rendered.append(f"{data_type}:indefinite")
                continue
            duration = period.get("duration")
            timescale = period.get("timescale")
            if (
                period.get("type", "fixed") == "fixed"
                and isinstance(duration, (int, float))
                and not isinstance(duration, bool)
                and 0 < duration < float("inf")
                and timescale in ("day", "month")
            ):
                rendered.append(f"{data_type}:{duration} {timescale}")
                continue
        raise ValueError("Invalid entry in data_retention_periods.")
    return rendered


@timeit
def load_organizations(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    fingerprint: str,
) -> None:
    """Patch supplied properties only; the schema loader clears omitted values."""
    run_write_query(
        neo4j_session,
        """
        UNWIND $rows AS row
        MERGE (org:AnthropicOrganization {id: row.id})
        SET org:Tenant, org.lastupdated = $update_tag,
            org._compliance_key_fingerprint = $fingerprint
        SET org += row.properties
        """,
        rows=data,
        update_tag=update_tag,
        fingerprint=fingerprint,
    )


def clear_removed_coverage(
    neo4j_session: neo4j.Session,
    covered_ids: list[str],
    fingerprint: str,
) -> None:
    """Clear settings for absent organizations last updated by this key only."""
    run_write_query(
        neo4j_session,
        """
        MATCH (org:AnthropicOrganization {_compliance_key_fingerprint: $fingerprint})
        WHERE NOT org.id IN $covered_ids
        SET org += $removed_properties
        REMOVE org._compliance_key_fingerprint
        """,
        fingerprint=fingerprint,
        covered_ids=covered_ids,
        removed_properties=dict.fromkeys(PROPERTIES),
    )
