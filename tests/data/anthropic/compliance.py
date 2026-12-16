ANTHROPIC_COMPLIANCE_ORGANIZATIONS = [
    {
        "uuid": "8834c225-ea27-405a-aea9-5ed5f07f4858",
        "name": "Springfield Nuclear Power Plant",
        "created_at": "2025-06-01T10:00:00Z",
    },
]

ANTHROPIC_COMPLIANCE_SETTINGS = [
    {"name": "api_zero_data_retention_enabled", "type": "boolean", "value": True},
    {"name": "hipaa_compliance_enabled", "type": "boolean", "value": False},
    {"name": "sso_enabled", "type": "boolean", "value": True},
    {"name": "account_session_duration_seconds", "type": "integer", "value": 86400},
    {
        "name": "ip_allowlist_ip_ranges",
        "type": "string_list",
        "value": ["203.0.113.0/24"],
    },
    {
        "name": "sso_provisioning_mode",
        "type": "provisioning_mode",
        "value": "scim_advanced",
    },
    {
        "name": "data_retention_periods",
        "type": "data_retention",
        "value": {"all": {"type": "fixed", "duration": 30, "timescale": "day"}},
    },
    {
        "name": "verified_domains",
        "type": "verified_domains",
        "value": [
            {
                "domain": "springfield.example",
                "sso_claude_ai_enforced": True,
                "sso_console_enforced": False,
            },
        ],
    },
    {
        "name": "identity_providers",
        "type": "identity_providers",
        "value": [
            {"id": "idp_1", "sso_enabled": True, "directory_sync_enabled": False}
        ],
    },
    {"name": "chat_enabled", "type": "boolean", "value": True},
]
