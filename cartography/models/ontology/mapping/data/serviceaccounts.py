from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# ServiceAccount fields:
# name - Display name of the service account (REQUIRED)
# email - Service account email address
# active - Whether the service account is active

# GCP
gcp_mapping = OntologyMapping(
    module_name="gcp",
    nodes=[
        OntologyNodeMapping(
            node_label="GCPServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                OntologyFieldMapping(ontology_field="email", node_field="email"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="disabled",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)

# Kubernetes
kubernetes_mapping = OntologyMapping(
    module_name="kubernetes",
    nodes=[
        OntologyNodeMapping(
            node_label="KubernetesServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available
                # active: Not available
            ],
        ),
    ],
)

# OpenAI
openai_mapping = OntologyMapping(
    module_name="openai",
    nodes=[
        OntologyNodeMapping(
            node_label="OpenAIServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available
                # active: Not available
            ],
        ),
    ],
)

# Scaleway
scaleway_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayApplication",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available
                # active: Not available
            ],
        ),
    ],
)

# AWS
aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSServicePrincipal",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="arn", required=True
                ),
                # email: Not available
                # active: Not available
            ],
        ),
    ],
)

# Microsoft Entra
microsoft_mapping = OntologyMapping(
    module_name="microsoft",
    nodes=[
        OntologyNodeMapping(
            node_label="EntraServicePrincipal",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                # email: Not available
                OntologyFieldMapping(
                    ontology_field="active", node_field="account_enabled"
                ),
            ],
        ),
    ],
)

modal_mapping = OntologyMapping(
    module_name="modal",
    nodes=[
        OntologyNodeMapping(
            node_label="ModalServiceUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Modal service users have no email address.
                # active: Modal has no disabled state for a service user; it exists or it
                # is deleted.
            ],
        ),
    ],
)

langsmith_mapping = OntologyMapping(
    module_name="langsmith",
    nodes=[
        OntologyNodeMapping(
            node_label="LangSmithServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available - LangSmith service accounts are not mailboxes and
                # carry no email address.
                # active: Not available - the service account endpoint reports no
                # enabled/disabled state.
            ],
        ),
    ],
)

onepassword_mapping = OntologyMapping(
    module_name="onepassword",
    nodes=[
        OntologyNodeMapping(
            node_label="OnePasswordServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available - 1Password service accounts have no mailbox.
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="state",
                    extra={"values": ["ACTIVE"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)


# Pylon
devin_mapping = OntologyMapping(
    module_name="devin",
    nodes=[
        OntologyNodeMapping(
            node_label="DevinServiceUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available
                # active: Devin lists only active service users
            ],
        ),
    ],
)
pylon_mapping = OntologyMapping(
    module_name="pylon",
    nodes=[
        OntologyNodeMapping(
            node_label="PylonServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="is_deactivated",
                    special_handling="invert_boolean",
                ),
                # email: Not available; API tokens and bots have no email.
            ],
        ),
    ],
)

# Fireworks AI
fireworks_mapping = OntologyMapping(
    module_name="fireworks",
    nodes=[
        OntologyNodeMapping(
            node_label="FireworksServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="display_name",
                    special_handling="coalesce",
                    extra={"fields": ["user_id"]},
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="email", node_field="email"),
                # active: Not available
            ],
        ),
    ],
)


datadog_mapping = OntologyMapping(
    module_name="datadog",
    nodes=[
        OntologyNodeMapping(
            node_label="DatadogServiceAccount",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(ontology_field="email", node_field="email"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="disabled",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)


# ZITADEL
zitadel_mapping = OntologyMapping(
    module_name="zitadel",
    nodes=[
        OntologyNodeMapping(
            node_label="ZitadelServiceUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # email: Not available
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="state",
                    extra={"values": ["USER_STATE_ACTIVE"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)


SERVICEACCOUNTS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "datadog": datadog_mapping,
    "devin": devin_mapping,
    "fireworks": fireworks_mapping,
    "gcp": gcp_mapping,
    "kubernetes": kubernetes_mapping,
    "openai": openai_mapping,
    "pylon": pylon_mapping,
    "scaleway": scaleway_mapping,
    "aws": aws_mapping,
    "microsoft": microsoft_mapping,
    "onepassword": onepassword_mapping,
    "databricks": OntologyMapping(
        module_name="databricks",
        nodes=[
            OntologyNodeMapping(
                node_label="DatabricksServicePrincipal",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name",
                        node_field="display_name",
                        required=True,
                    ),
                    # email: Not available
                    OntologyFieldMapping(ontology_field="active", node_field="active"),
                ],
            ),
            OntologyNodeMapping(
                node_label="DatabricksAccountServicePrincipal",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name",
                        node_field="display_name",
                        required=True,
                    ),
                    # email: Not available
                    OntologyFieldMapping(ontology_field="active", node_field="active"),
                ],
            ),
        ],
    ),
    "modal": modal_mapping,
    "snowflake": OntologyMapping(
        module_name="snowflake",
        nodes=[
            OntologyNodeMapping(
                node_label="SnowflakeServiceUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name", node_field="name", required=True
                    ),
                    OntologyFieldMapping(ontology_field="email", node_field="email"),
                    OntologyFieldMapping(
                        ontology_field="active",
                        node_field="disabled",
                        special_handling="invert_boolean",
                    ),
                ],
            ),
        ],
    ),
    "langsmith": langsmith_mapping,
    "zitadel": zitadel_mapping,
}
