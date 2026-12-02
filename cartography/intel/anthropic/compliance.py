import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.anthropic.util import TIMEOUT
from cartography.models.anthropic.organization import (
    AnthropicOrganizationComplianceSettingsSchema,
)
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
) -> None:
    organizations = []
    for org in get_organizations(api_session, base_url):
        settings = get_settings(api_session, base_url, org["uuid"])
        if settings is None:
            continue
        organizations.append(transform(org["uuid"], settings))
    load_organizations(neo4j_session, organizations, update_tag)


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
        organizations.extend(
            org for org in data if isinstance(org, dict) and org.get("uuid")
        )
        if not body.get("has_more"):
            return organizations
        next_page = body.get("next_page")
        if not next_page:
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
    body = response.json()
    settings = body.get("settings") if isinstance(body, dict) else None
    if not isinstance(settings, list) or not all(
        isinstance(setting, dict) for setting in settings
    ):
        logger.warning(
            "Anthropic organization settings for %s are incomplete; skipping.",
            org_uuid,
        )
        return None
    if body.get("organization_id", org_uuid) != org_uuid:
        logger.warning(
            "Anthropic organization settings for %s belong to another "
            "organization; skipping.",
            org_uuid,
        )
        return None
    return settings


def transform(org_uuid: str, settings: list[dict[str, Any]]) -> dict[str, Any]:
    """Flatten effective settings into organization properties.

    A setting the API omits is not controllable by the organization's
    administrators, so its property stays null rather than false.
    """
    organization: dict[str, Any] = {"id": org_uuid}
    organization.update({prop: None for prop in PROPERTIES})
    for setting in settings:
        name = setting.get("name", "")
        value = setting.get("value")
        if name in SETTINGS:
            organization[SETTINGS[name]] = value
        elif name == "data_retention_periods":
            organization[DATA_RETENTION_PROPERTY] = _retention_periods(
                value if isinstance(value, dict) else {}
            )
        elif name == "verified_domains":
            domains = value if isinstance(value, list) else []
            organization["verified_domains"] = _values(domains, "domain")
            organization["sso_claude_ai_enforced_domains"] = _values(
                domains, "domain", "sso_claude_ai_enforced"
            )
            organization["sso_console_enforced_domains"] = _values(
                domains, "domain", "sso_console_enforced"
            )
        elif name == "identity_providers":
            providers = value if isinstance(value, list) else []
            organization["identity_provider_ids"] = _values(providers, "id")
            organization["sso_identity_provider_ids"] = _values(
                providers, "id", "sso_enabled"
            )
            organization["directory_sync_identity_provider_ids"] = _values(
                providers, "id", "directory_sync_enabled"
            )
    return organization


def _values(
    items: list[dict[str, Any]],
    key: str,
    flag: str | None = None,
) -> list[str]:
    """Return each item's `key`, keeping only items whose `flag` is true."""
    return [
        item[key]
        for item in items
        if isinstance(item, dict) and item.get(key) and (flag is None or item.get(flag))
    ]


def _retention_periods(periods: dict[str, dict[str, Any]]) -> list[str]:
    """Render retention periods as `<data type>:<duration> <timescale>` strings."""
    rendered = []
    for data_type, period in sorted(periods.items()):
        if not isinstance(period, dict):
            continue
        if period.get("type") == "indefinite":
            rendered.append(f"{data_type}:indefinite")
        else:
            rendered.append(
                f"{data_type}:{period.get('duration')} {period.get('timescale')}"
            )
    return rendered


@timeit
def load_organizations(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AnthropicOrganizationComplianceSettingsSchema(),
        data,
        lastupdated=update_tag,
    )
