from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class AnthropicOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Anthropic organization ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AnthropicOrganizationSchema(CartographyNodeSchema):
    """An Anthropic organization containing users, workspaces, and API keys."""

    label: str = "AnthropicOrganization"
    properties: AnthropicOrganizationNodeProperties = (
        AnthropicOrganizationNodeProperties()
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])


@dataclass(frozen=True)
class AnthropicOrganizationComplianceSettingsNodeProperties(
    CartographyNodeProperties,
):
    id: PropertyRef = PropertyRef("id", description="Anthropic organization ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    access_transparency_enabled: PropertyRef = PropertyRef(
        "access_transparency_enabled",
        description=(
            "Whether an Access Transparency arrangement is in place for the "
            "organization. Set from the Compliance API; null when Cartography "
            "has no Compliance Access Key or the setting isn't reported."
        ),
    )
    account_session_duration_seconds: PropertyRef = PropertyRef(
        "account_session_duration_seconds",
        description=(
            "Maximum session length in seconds; null when the setting isn't "
            "reported or no limit is in force. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    allowed_invite_domains: PropertyRef = PropertyRef(
        "allowed_invite_domains",
        description=(
            "Email domains that members can be invited from. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    api_workbench_feedback_collection_enabled: PropertyRef = PropertyRef(
        "api_workbench_feedback_collection_enabled",
        description=(
            "Whether Workbench feedback can be sent to Anthropic. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    api_zero_data_retention_enabled: PropertyRef = PropertyRef(
        "api_zero_data_retention_enabled",
        description=(
            "Whether zero data retention is in place for the Claude API at the "
            "organization level. A workspace-level retention setting isn't "
            "reflected. Set from the Compliance API; null when Cartography has "
            "no Compliance Access Key or the setting isn't reported."
        ),
    )
    claude_ai_chat_external_sharing_enabled: PropertyRef = PropertyRef(
        "claude_ai_chat_external_sharing_enabled",
        description=(
            "Whether Claude.ai chats can be shared outside the organization. "
            "Set from the Compliance API; null when Cartography has no "
            "Compliance Access Key or the setting isn't reported."
        ),
    )
    claude_ai_feedback_collection_enabled: PropertyRef = PropertyRef(
        "claude_ai_feedback_collection_enabled",
        description=(
            "Whether Claude.ai feedback can be sent to Anthropic. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    claude_code_desktop_bypass_permissions_enabled: PropertyRef = PropertyRef(
        "claude_code_desktop_bypass_permissions_enabled",
        description=(
            "Whether Claude Code desktop allows the bypass permissions mode. "
            "Set from the Compliance API; null when Cartography has no "
            "Compliance Access Key or the setting isn't reported."
        ),
    )
    claude_code_trusted_devices_required: PropertyRef = PropertyRef(
        "claude_code_trusted_devices_required",
        description=(
            "Whether Claude Code requires a trusted device. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    claude_code_zero_data_retention_enabled: PropertyRef = PropertyRef(
        "claude_code_zero_data_retention_enabled",
        description=(
            "Whether zero data retention is in place for Claude Code in a "
            "Claude Enterprise organization. Set from the Compliance API; null "
            "when Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    cmek_enabled: PropertyRef = PropertyRef(
        "cmek_enabled",
        description=(
            "Whether customer-managed encryption keys (CMEK) are in place for a "
            "Claude Enterprise organization. Set from the Compliance API; null "
            "when Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    code_execution_enabled: PropertyRef = PropertyRef(
        "code_execution_enabled",
        description=(
            "Whether code execution is enabled. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    code_execution_network_egress_enabled: PropertyRef = PropertyRef(
        "code_execution_network_egress_enabled",
        description=(
            "Whether code execution can make outbound network requests. Set "
            "from the Compliance API; null when Cartography has no Compliance "
            "Access Key or the setting isn't reported."
        ),
    )
    connector_tools_default_always_allow: PropertyRef = PropertyRef(
        "connector_tools_default_always_allow",
        description=(
            "Whether connector tools run without asking by default. Set from "
            "the Compliance API; null when Cartography has no Compliance Access "
            "Key or the setting isn't reported."
        ),
    )
    content_redaction_enabled: PropertyRef = PropertyRef(
        "content_redaction_enabled",
        description=(
            "Whether content redaction is enabled. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    data_retention_periods: PropertyRef = PropertyRef(
        "data_retention_periods",
        description=(
            "Retention periods in force, as `<data type>:<duration> "
            "<timescale>` or `<data type>:indefinite`. A missing data type "
            "means no organization-level period is set, and Anthropic's "
            "defaults may apply. Set from the Compliance API; null when "
            "Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    desktop_extension_allowlist_enabled: PropertyRef = PropertyRef(
        "desktop_extension_allowlist_enabled",
        description=(
            "Whether desktop extensions are limited to an allowlist. Set from "
            "the Compliance API; null when Cartography has no Compliance Access "
            "Key or the setting isn't reported."
        ),
    )
    directory_sync_enabled: PropertyRef = PropertyRef(
        "directory_sync_enabled",
        description=(
            "Whether directory sync (SCIM) is enabled. Set from the Compliance "
            "API; null when Cartography has no Compliance Access Key or the "
            "setting isn't reported."
        ),
    )
    directory_sync_identity_provider_ids: PropertyRef = PropertyRef(
        "directory_sync_identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections "
            "with directory sync enabled. Set from the Compliance API; null "
            "when Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    frontier_data_use_enabled: PropertyRef = PropertyRef(
        "frontier_data_use_enabled",
        description=(
            "Whether Anthropic can use the organization's data to train models. "
            "Set from the Compliance API; null when Cartography has no "
            "Compliance Access Key or the setting isn't reported."
        ),
    )
    hipaa_compliance_enabled: PropertyRef = PropertyRef(
        "hipaa_compliance_enabled",
        description=(
            "Whether a HIPAA arrangement is in place for the organization. Set "
            "from the Compliance API; null when Cartography has no Compliance "
            "Access Key or the setting isn't reported."
        ),
    )
    identity_provider_ids: PropertyRef = PropertyRef(
        "identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections. "
            "Reported only to keys not restricted to a single organization. Set "
            "from the Compliance API; null when Cartography has no Compliance "
            "Access Key or the setting isn't reported."
        ),
    )
    ip_allowlist_enabled: PropertyRef = PropertyRef(
        "ip_allowlist_enabled",
        description=(
            "Whether access is limited to an IP allowlist. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    ip_allowlist_ip_ranges: PropertyRef = PropertyRef(
        "ip_allowlist_ip_ranges",
        description=(
            "IP ranges in the allowlist. Set from the Compliance API; null when "
            "Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    public_projects_enabled: PropertyRef = PropertyRef(
        "public_projects_enabled",
        description=(
            "Whether projects can be made public. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    sso_claude_ai_enforced: PropertyRef = PropertyRef(
        "sso_claude_ai_enforced",
        description=(
            "Whether single sign-on is required to sign in to Claude.ai. Set "
            "from the Compliance API; null when Cartography has no Compliance "
            "Access Key or the setting isn't reported."
        ),
    )
    sso_claude_ai_enforced_domains: PropertyRef = PropertyRef(
        "sso_claude_ai_enforced_domains",
        description=(
            "Verified domains that require single sign-on to sign in to "
            "Claude.ai. Set from the Compliance API; null when Cartography has "
            "no Compliance Access Key or the setting isn't reported."
        ),
    )
    sso_console_enforced: PropertyRef = PropertyRef(
        "sso_console_enforced",
        description=(
            "Whether single sign-on is required to sign in to the Claude "
            "Console. Set from the Compliance API; null when Cartography has no "
            "Compliance Access Key or the setting isn't reported."
        ),
    )
    sso_console_enforced_domains: PropertyRef = PropertyRef(
        "sso_console_enforced_domains",
        description=(
            "Verified domains that require single sign-on to sign in to the "
            "Claude Console. Set from the Compliance API; null when Cartography "
            "has no Compliance Access Key or the setting isn't reported."
        ),
    )
    sso_enabled: PropertyRef = PropertyRef(
        "sso_enabled",
        description=(
            "Whether single sign-on is enabled. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    sso_identity_provider_ids: PropertyRef = PropertyRef(
        "sso_identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections "
            "with single sign-on enabled. Set from the Compliance API; null "
            "when Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )
    sso_provisioning_mode: PropertyRef = PropertyRef(
        "sso_provisioning_mode",
        description=(
            "How members are provisioned, such as `login_only`, "
            "`jit_permissive`, or `scim_advanced`. Set from the Compliance API; "
            "null when Cartography has no Compliance Access Key or the setting "
            "isn't reported."
        ),
    )
    verified_domains: PropertyRef = PropertyRef(
        "verified_domains",
        description=(
            "Domains verified for the parent organization. Reported only to "
            "keys not restricted to a single organization. Set from the "
            "Compliance API; null when Cartography has no Compliance Access Key "
            "or the setting isn't reported."
        ),
    )
    web_search_enabled: PropertyRef = PropertyRef(
        "web_search_enabled",
        description=(
            "Whether web search is enabled. Set from the Compliance API; null "
            "when Cartography has no Compliance Access Key or the setting isn't "
            "reported."
        ),
    )


@dataclass(frozen=True)
class AnthropicOrganizationComplianceSettingsSchema(CartographyNodeSchema):
    """
    Effective settings of an Anthropic organization, read with a Compliance
    Access Key.

    This schema sets only the settings properties, so the Admin API sync
    can't clear them, and an organization whose settings fail to load keeps
    the values from its last good sync.
    """

    label: str = "AnthropicOrganization"
    properties: AnthropicOrganizationComplianceSettingsNodeProperties = (
        AnthropicOrganizationComplianceSettingsNodeProperties()
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
    scoped_cleanup: bool = False
