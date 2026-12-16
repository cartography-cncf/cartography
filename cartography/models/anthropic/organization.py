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
            "organization."
        ),
    )
    account_session_duration_seconds: PropertyRef = PropertyRef(
        "account_session_duration_seconds",
        description=(
            "Maximum session length in seconds. Null when no limit is in force or "
            "when the API doesn't report the setting."
        ),
    )
    allowed_invite_domains: PropertyRef = PropertyRef(
        "allowed_invite_domains",
        description="Email domains that members can be invited from.",
    )
    api_workbench_feedback_collection_enabled: PropertyRef = PropertyRef(
        "api_workbench_feedback_collection_enabled",
        description="Whether Workbench feedback can be sent to Anthropic.",
    )
    api_zero_data_retention_enabled: PropertyRef = PropertyRef(
        "api_zero_data_retention_enabled",
        description=(
            "Whether zero data retention is in place for the Claude API at the "
            "organization level. A workspace-level retention setting isn't reflected."
        ),
    )
    claude_ai_chat_external_sharing_enabled: PropertyRef = PropertyRef(
        "claude_ai_chat_external_sharing_enabled",
        description="Whether Claude.ai chats can be shared outside the organization.",
    )
    claude_ai_feedback_collection_enabled: PropertyRef = PropertyRef(
        "claude_ai_feedback_collection_enabled",
        description="Whether Claude.ai feedback can be sent to Anthropic.",
    )
    claude_code_desktop_bypass_permissions_enabled: PropertyRef = PropertyRef(
        "claude_code_desktop_bypass_permissions_enabled",
        description="Whether Claude Code desktop allows the bypass permissions mode.",
    )
    claude_code_trusted_devices_required: PropertyRef = PropertyRef(
        "claude_code_trusted_devices_required",
        description="Whether Claude Code requires a trusted device.",
    )
    claude_code_zero_data_retention_enabled: PropertyRef = PropertyRef(
        "claude_code_zero_data_retention_enabled",
        description=(
            "Whether zero data retention is in place for Claude Code in a Claude "
            "Enterprise organization."
        ),
    )
    cmek_enabled: PropertyRef = PropertyRef(
        "cmek_enabled",
        description=(
            "Whether customer-managed encryption keys (CMEK) are in place for a Claude "
            "Enterprise organization."
        ),
    )
    code_execution_enabled: PropertyRef = PropertyRef(
        "code_execution_enabled",
        description="Whether code execution is enabled.",
    )
    code_execution_network_egress_enabled: PropertyRef = PropertyRef(
        "code_execution_network_egress_enabled",
        description="Whether code execution can make outbound network requests.",
    )
    connector_tools_default_always_allow: PropertyRef = PropertyRef(
        "connector_tools_default_always_allow",
        description="Whether connector tools run without asking by default.",
    )
    content_redaction_enabled: PropertyRef = PropertyRef(
        "content_redaction_enabled",
        description="Whether content redaction is enabled.",
    )
    data_retention_periods: PropertyRef = PropertyRef(
        "data_retention_periods",
        description=(
            "Retention periods in force, as `<data type>:<duration> <timescale>` or "
            "`<data type>:indefinite`. A missing data type means no organization-level "
            "period is set, and Anthropic's defaults may apply."
        ),
    )
    desktop_extension_allowlist_enabled: PropertyRef = PropertyRef(
        "desktop_extension_allowlist_enabled",
        description="Whether desktop extensions are limited to an allowlist.",
    )
    directory_sync_enabled: PropertyRef = PropertyRef(
        "directory_sync_enabled",
        description="Whether directory sync (SCIM) is enabled.",
    )
    directory_sync_identity_provider_ids: PropertyRef = PropertyRef(
        "directory_sync_identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections with "
            "directory sync enabled."
        ),
    )
    frontier_data_use_enabled: PropertyRef = PropertyRef(
        "frontier_data_use_enabled",
        description=(
            "Whether Anthropic can use the organization's data to train models."
        ),
    )
    hipaa_compliance_enabled: PropertyRef = PropertyRef(
        "hipaa_compliance_enabled",
        description="Whether a HIPAA arrangement is in place for the organization.",
    )
    identity_provider_ids: PropertyRef = PropertyRef(
        "identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections. The API "
            "reports them only to a key that isn't restricted to a single "
            "organization, so this is null for other keys."
        ),
    )
    ip_allowlist_enabled: PropertyRef = PropertyRef(
        "ip_allowlist_enabled",
        description="Whether access is limited to an IP allowlist.",
    )
    ip_allowlist_ip_ranges: PropertyRef = PropertyRef(
        "ip_allowlist_ip_ranges",
        description="IP ranges in the allowlist.",
    )
    public_projects_enabled: PropertyRef = PropertyRef(
        "public_projects_enabled",
        description="Whether projects can be made public.",
    )
    sso_claude_ai_enforced: PropertyRef = PropertyRef(
        "sso_claude_ai_enforced",
        description="Whether single sign-on is required to sign in to Claude.ai.",
    )
    sso_claude_ai_enforced_domains: PropertyRef = PropertyRef(
        "sso_claude_ai_enforced_domains",
        description=(
            "Verified domains that require single sign-on to sign in to Claude.ai."
        ),
    )
    sso_console_enforced: PropertyRef = PropertyRef(
        "sso_console_enforced",
        description=(
            "Whether single sign-on is required to sign in to the Claude Console."
        ),
    )
    sso_console_enforced_domains: PropertyRef = PropertyRef(
        "sso_console_enforced_domains",
        description=(
            "Verified domains that require single sign-on to sign in to the Claude "
            "Console."
        ),
    )
    sso_enabled: PropertyRef = PropertyRef(
        "sso_enabled",
        description="Whether single sign-on is enabled.",
    )
    sso_identity_provider_ids: PropertyRef = PropertyRef(
        "sso_identity_provider_ids",
        description=(
            "IDs of the parent organization's identity provider connections with "
            "single sign-on enabled."
        ),
    )
    sso_provisioning_mode: PropertyRef = PropertyRef(
        "sso_provisioning_mode",
        description=(
            "How members are provisioned, such as `login_only`, `jit_permissive`, or "
            "`scim_advanced`."
        ),
    )
    verified_domains: PropertyRef = PropertyRef(
        "verified_domains",
        description=(
            "Domains verified for the parent organization. The API reports them only "
            "to a key that isn't restricted to a single organization, so this is null "
            "for other keys."
        ),
    )
    web_search_enabled: PropertyRef = PropertyRef(
        "web_search_enabled",
        description="Whether web search is enabled.",
    )


@dataclass(frozen=True)
class AnthropicOrganizationComplianceSettingsSchema(CartographyNodeSchema):
    """
    Effective settings of an Anthropic organization, read with a Compliance
    Access Key.

    Each successful settings read writes every settings property, and a
    setting that the Compliance API omits becomes null. When the settings
    read for an organization returns a 404, an incomplete response, or only
    unknown settings, the sync skips that organization and its properties keep the values from the
    last successful read. An organization that the key no longer covers keeps
    its last values too. The Admin API sync doesn't change these properties.
    """

    label: str = "AnthropicOrganization"
    properties: AnthropicOrganizationComplianceSettingsNodeProperties = (
        AnthropicOrganizationComplianceSettingsNodeProperties()
    )
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
