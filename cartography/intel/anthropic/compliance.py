import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.anthropic.util import TIMEOUT
from cartography.models.anthropic.organization import AnthropicOrganizationSchema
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
    organizations: list[dict[str, Any]] = []
    params: dict[str, str] = {}
    while True:
        response = api_session.get(
            f"{base_url}/compliance/organizations",
            params=params,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
        organizations.extend(body.get("data", []))
        if not body.get("has_more") or not body.get("next_page"):
            return organizations
        params = {"page": body["next_page"]}


@timeit
def get_settings(
    api_session: requests.Session,
    base_url: str,
    org_uuid: str,
) -> list[dict[str, Any]] | None:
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
    return response.json().get("settings", [])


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
            organization[DATA_RETENTION_PROPERTY] = _retention_periods(value or {})
        elif name == "verified_domains":
            domains = value or []
            organization["verified_domains"] = [d["domain"] for d in domains]
            organization["sso_claude_ai_enforced_domains"] = [
                d["domain"] for d in domains if d.get("sso_claude_ai_enforced")
            ]
            organization["sso_console_enforced_domains"] = [
                d["domain"] for d in domains if d.get("sso_console_enforced")
            ]
        elif name == "identity_providers":
            providers = value or []
            organization["identity_provider_ids"] = [p["id"] for p in providers]
            organization["sso_identity_provider_ids"] = [
                p["id"] for p in providers if p.get("sso_enabled")
            ]
            organization["directory_sync_identity_provider_ids"] = [
                p["id"] for p in providers if p.get("directory_sync_enabled")
            ]
    return organization


def _retention_periods(periods: dict[str, dict[str, Any]]) -> list[str]:
    """Render retention periods as `<data type>:<duration> <timescale>` strings."""
    rendered = []
    for data_type, period in sorted(periods.items()):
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
        AnthropicOrganizationSchema(),
        data,
        lastupdated=update_tag,
    )
