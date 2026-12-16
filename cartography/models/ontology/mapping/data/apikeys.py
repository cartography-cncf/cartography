from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# APIKey fields:
# name
# created_at
# updated_at
# expires_at
# last_used_at

anthropic_mapping = OntologyMapping(
    module_name="anthropic",
    nodes=[
        OntologyNodeMapping(
            node_label="AnthropicApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                # last_used_at: Not available - the Anthropic Admin API
                # (GET /v1/organizations/api_keys) does not return a
                # last_used_at field for API keys.
                # expires_at: Available upstream but not currently ingested
                # on AnthropicApiKey; add the property to the schema and map
                # it here when needed.
            ],
        ),
    ],
)

openai_mapping = OntologyMapping(
    module_name="openai",
    nodes=[
        OntologyNodeMapping(
            node_label="OpenAIApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="OpenAIAdminApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
            ],
        ),
    ],
)

scaleway_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="description", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="updated_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
            ],
        ),
    ],
)

workos_apikeys_mapping = OntologyMapping(
    module_name="workos",
    nodes=[
        OntologyNodeMapping(
            node_label="WorkOSAPIKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="updated_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
            ],
        ),
    ],
)

subimage_mapping = OntologyMapping(
    module_name="subimage",
    nodes=[
        OntologyNodeMapping(
            node_label="SubImageAPIKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
            ],
        ),
    ],
)

aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSAccountAccessKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="accesskeyid", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="createdate_dt"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="lastuseddate_dt"
                ),
            ],
        ),
    ],
)

gcp_mapping = OntologyMapping(
    module_name="gcp",
    nodes=[
        OntologyNodeMapping(
            node_label="GCPServiceAccountKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="valid_after_time"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="valid_before_time"
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="GCPApiKey",
            fields=[
                # display_name is optional upstream; fall back to the resource
                # name so _ont_name is always populated.
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="display_name",
                    required=True,
                    special_handling="coalesce",
                    extra={"fields": ["name"]},
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="create_time"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="update_time"
                ),
            ],
        ),
    ],
)

github_mapping = OntologyMapping(
    module_name="github",
    nodes=[
        OntologyNodeMapping(
            node_label="GitHubPersonalAccessToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="token_name", required=True
                ),
                OntologyFieldMapping(ontology_field="type", node_field="token_kind"),
                OntologyFieldMapping(
                    ontology_field="created_at",
                    node_field="access_granted_at",
                    special_handling="coalesce",
                    extra={"fields": ["credential_authorized_at", "created_at"]},
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at",
                    node_field="last_used_at",
                    special_handling="coalesce",
                    extra={"fields": ["credential_accessed_at"]},
                ),
            ],
        ),
    ],
)

# Railway has two token kinds: account/workspace-scoped API tokens and project tokens that
# are pinned to a single environment. Neither exposes a last-used timestamp.
railway_mapping = OntologyMapping(
    module_name="railway",
    nodes=[
        OntologyNodeMapping(
            node_label="RailwayApiToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
                # created_at: Not available on Railway's ApiToken type.
                # last_used_at: Not available.
            ],
        ),
        OntologyNodeMapping(
            node_label="RailwayProjectToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                # expires_at: project tokens do not expire.
                # last_used_at: Not available.
            ],
        ),
    ],
)

supabase_mapping = OntologyMapping(
    module_name="supabase",
    nodes=[
        OntologyNodeMapping(
            node_label="SupabaseApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="inserted_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="updated_at"
                ),
                # expires_at: Supabase project API keys do not expire.
                # last_used_at: Not exposed by the Management API.
            ],
        ),
    ],
)


modal_mapping = OntologyMapping(
    module_name="modal",
    nodes=[
        OntologyNodeMapping(
            node_label="ModalApiToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                # updated_at: not exposed.
                # expires_at: Modal API tokens do not expire.
            ],
        ),
        OntologyNodeMapping(
            node_label="ModalProxyToken",
            fields=[
                # Modal proxy tokens are unnamed, so the token id is the only stable label.
                OntologyFieldMapping(
                    ontology_field="name", node_field="token_id", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
            ],
        ),
    ],
)

zendesk_mapping = OntologyMapping(
    module_name="zendesk",
    nodes=[
        OntologyNodeMapping(
            node_label="ZendeskAPIToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="description", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="updated_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used"
                ),
            ],
        ),
    ],
)

langsmith_mapping = OntologyMapping(
    module_name="langsmith",
    nodes=[
        OntologyNodeMapping(
            node_label="LangSmithApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
            ],
        ),
    ],
)


neon_mapping = OntologyMapping(
    module_name="neon",
    nodes=[
        OntologyNodeMapping(
            node_label="NeonApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                # expires_at: Neon API keys do not expire.
            ],
        ),
        OntologyNodeMapping(
            node_label="NeonCredential",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="name",
                    special_handling="coalesce",
                    extra={"fields": ["token_id_short"]},
                    required=True,
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
            ],
        ),
    ],
)


fireworks_mapping = OntologyMapping(
    module_name="fireworks",
    nodes=[
        OntologyNodeMapping(
            node_label="FireworksApiKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="name",
                    special_handling="coalesce",
                    extra={"fields": ["prefix"]},
                    required=True,
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
            ],
        ),
    ],
)


baseten_mapping = OntologyMapping(
    module_name="baseten",
    nodes=[
        OntologyNodeMapping(
            node_label="BasetenApiKey",
            fields=[
                # Key names are optional in Baseten; fall back to the key prefix.
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="name",
                    required=True,
                    special_handling="coalesce",
                    extra={"fields": ["prefix"]},
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                # updated_at: Baseten API keys cannot be modified after creation.
            ],
        ),
    ],
)


datadog_mapping = OntologyMapping(
    module_name="datadog",
    nodes=[
        OntologyNodeMapping(
            node_label="DatadogAPIKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="modified_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                # expires_at: Not available; Datadog API keys don't expire.
            ],
        ),
        OntologyNodeMapping(
            node_label="DatadogApplicationKey",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
                # updated_at: Not available in the list response.
                # expires_at: Not available; application keys don't expire.
            ],
        ),
        OntologyNodeMapping(
            node_label="DatadogAccessToken",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="created_at"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="modified_at"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expires_at"
                ),
                OntologyFieldMapping(
                    ontology_field="last_used_at", node_field="last_used_at"
                ),
            ],
        ),
    ],
)


# ZITADEL: personal access tokens and machine keys have no name, so the
# credential ID stands in for it.
zitadel_mapping = OntologyMapping(
    module_name="zitadel",
    nodes=[
        OntologyNodeMapping(
            node_label=node_label,
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="created_at", node_field="creation_date"
                ),
                OntologyFieldMapping(
                    ontology_field="updated_at", node_field="change_date"
                ),
                OntologyFieldMapping(
                    ontology_field="expires_at", node_field="expiration_date"
                ),
                # last_used_at: Not available
            ],
        )
        for node_label in ("ZitadelPersonalAccessToken", "ZitadelMachineKey")
    ],
)


APIKEYS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "datadog": datadog_mapping,
    "baseten": baseten_mapping,
    "fireworks": fireworks_mapping,
    "zendesk": zendesk_mapping,
    "anthropic": anthropic_mapping,
    "github": github_mapping,
    "openai": openai_mapping,
    "scaleway": scaleway_mapping,
    "workos": workos_apikeys_mapping,
    "subimage": subimage_mapping,
    "aws": aws_mapping,
    "gcp": gcp_mapping,
    "railway": railway_mapping,
    "supabase": supabase_mapping,
    "neon": neon_mapping,
    "modal": modal_mapping,
    "okta": OntologyMapping(
        module_name="okta",
        nodes=[
            OntologyNodeMapping(
                node_label="OktaApiToken",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name", node_field="name", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="created_at", node_field="created"
                    ),
                    OntologyFieldMapping(
                        ontology_field="expires_at", node_field="expires_at"
                    ),
                    # last_used_at: Not available. Okta only exposes expiresAt,
                    # which it extends by tokenWindow on each use.
                ],
            ),
        ],
    ),
    "snowflake": OntologyMapping(
        module_name="snowflake",
        nodes=[
            OntologyNodeMapping(
                node_label="SnowflakeProgrammaticAccessToken",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name", node_field="name", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="created_at", node_field="created_on"
                    ),
                    OntologyFieldMapping(
                        ontology_field="expires_at", node_field="expires_at"
                    ),
                    # last_used_at: SHOW USER PROGRAMMATIC ACCESS TOKENS does not
                    # report it; the SnowflakeCredential node sourced from
                    # ACCOUNT_USAGE carries last_used_on instead.
                ],
            ),
        ],
    ),
    "langsmith": langsmith_mapping,
    "zitadel": zitadel_mapping,
}
