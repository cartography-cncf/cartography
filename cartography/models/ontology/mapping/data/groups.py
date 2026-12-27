from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# UserGroup fields:
# name - Display name of the group (REQUIRED)
# description - Group description
# email - Group email address

# AWS IAM
aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
        OntologyNodeMapping(
            node_label="AWSSSOGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Duo
duo_mapping = OntologyMapping(
    module_name="duo",
    nodes=[
        OntologyNodeMapping(
            node_label="DuoGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description", node_field="desc", indexed=False
                ),
                # email: Not available
            ],
        ),
    ],
)

# Entra (formerly Azure AD)
entra_mapping = OntologyMapping(
    module_name="microsoft",
    nodes=[
        OntologyNodeMapping(
            node_label="EntraGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="email", node_field="mail"),
            ],
        ),
    ],
)

# GitHub
github_mapping = OntologyMapping(
    module_name="github",
    nodes=[
        OntologyNodeMapping(
            node_label="GitHubTeam",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# GitLab
gitlab_mapping = OntologyMapping(
    module_name="gitlab",
    nodes=[
        OntologyNodeMapping(
            node_label="GitLabGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Google Workspace
googleworkspace_mapping = OntologyMapping(
    module_name="googleworkspace",
    nodes=[
        OntologyNodeMapping(
            node_label="GoogleWorkspaceGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="email", node_field="email"),
            ],
        ),
    ],
)

# GSuite (legacy)
gsuite_mapping = OntologyMapping(
    module_name="gsuite",
    nodes=[
        OntologyNodeMapping(
            node_label="GSuiteGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                OntologyFieldMapping(ontology_field="email", node_field="email"),
            ],
        ),
    ],
)

# Keycloak
keycloak_mapping = OntologyMapping(
    module_name="keycloak",
    nodes=[
        OntologyNodeMapping(
            node_label="KeycloakGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# OCI
oci_mapping = OntologyMapping(
    module_name="oci",
    nodes=[
        OntologyNodeMapping(
            node_label="OCIGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Okta
okta_mapping = OntologyMapping(
    module_name="okta",
    nodes=[
        OntologyNodeMapping(
            node_label="OktaGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# PagerDuty
pagerduty_mapping = OntologyMapping(
    module_name="pagerduty",
    nodes=[
        OntologyNodeMapping(
            node_label="PagerDutyTeam",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Opsgenie
opsgenie_mapping = OntologyMapping(
    module_name="opsgenie",
    nodes=[
        OntologyNodeMapping(
            node_label="OpsgenieTeam",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
            ],
        ),
    ],
)

# Sentry
sentry_mapping = OntologyMapping(
    module_name="sentry",
    nodes=[
        OntologyNodeMapping(
            node_label="SentryTeam",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

# Scaleway
scaleway_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Slack
slack_mapping = OntologyMapping(
    module_name="slack",
    nodes=[
        OntologyNodeMapping(
            node_label="SlackGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Tailscale
onepassword_mapping = OntologyMapping(
    module_name="onepassword",
    nodes=[
        OntologyNodeMapping(
            node_label="OnePasswordGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description, email: Not available
            ],
        ),
    ],
)

tailscale_mapping = OntologyMapping(
    module_name="tailscale",
    nodes=[
        OntologyNodeMapping(
            node_label="TailscaleGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

# LangSmith
langsmith_mapping = OntologyMapping(
    module_name="langsmith",
    nodes=[
        OntologyNodeMapping(
            node_label="LangSmithUserGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: Not available
            ],
        ),
    ],
)

# Kubernetes
kubernetes_mapping = OntologyMapping(
    module_name="kubernetes",
    nodes=[
        OntologyNodeMapping(
            node_label="KubernetesGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

vercel_mapping = OntologyMapping(
    module_name="vercel",
    nodes=[
        OntologyNodeMapping(
            node_label="VercelAccessGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

circleci_mapping = OntologyMapping(
    module_name="circleci",
    nodes=[
        OntologyNodeMapping(
            node_label="CircleCIGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
            ],
        ),
    ],
)

salesforce_mapping = OntologyMapping(
    module_name="salesforce",
    nodes=[
        OntologyNodeMapping(
            node_label="SalesforceGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

# Pylon
pylon_mapping = OntologyMapping(
    module_name="pylon",
    nodes=[
        OntologyNodeMapping(
            node_label="PylonTeam",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # description: Not available
                # email: Not available
            ],
        ),
    ],
)

zoom_mapping = OntologyMapping(
    module_name="zoom",
    nodes=[
        OntologyNodeMapping(
            node_label="ZoomGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
            ],
        ),
    ],
)

# BloodHound (Active Directory)
bloodhound_mapping = OntologyMapping(
    module_name="bloodhound",
    nodes=[
        OntologyNodeMapping(
            node_label="ADGroup",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="description",
                    node_field="description",
                    indexed=False,
                ),
                # email: not collected by SharpHound
            ],
        ),
    ],
)

GROUPS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "bloodhound": bloodhound_mapping,
    "zoom": zoom_mapping,
    "aws": aws_mapping,
    "circleci": circleci_mapping,
    "salesforce": salesforce_mapping,
    "duo": duo_mapping,
    "microsoft": entra_mapping,
    "github": github_mapping,
    "gitlab": gitlab_mapping,
    "googleworkspace": googleworkspace_mapping,
    "gsuite": gsuite_mapping,
    "hex": OntologyMapping(
        module_name="hex",
        nodes=[
            OntologyNodeMapping(
                node_label="HexGroup",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name", node_field="name", required=True
                    )
                ],
            ),
        ],
    ),
    "keycloak": keycloak_mapping,
    "oci": oci_mapping,
    "okta": okta_mapping,
    "pagerduty": pagerduty_mapping,
    "opsgenie": opsgenie_mapping,
    "scaleway": scaleway_mapping,
    "sentry": sentry_mapping,
    "pylon": pylon_mapping,
    "slack": slack_mapping,
    "tailscale": tailscale_mapping,
    "onepassword": onepassword_mapping,
    "kubernetes": kubernetes_mapping,
    "langsmith": langsmith_mapping,
    "vercel": vercel_mapping,
    "databricks": OntologyMapping(
        module_name="databricks",
        nodes=[
            OntologyNodeMapping(
                node_label="DatabricksGroup",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name",
                        node_field="display_name",
                        required=True,
                    ),
                    # description: Not available
                    # email: Not available
                ],
            ),
            OntologyNodeMapping(
                node_label="DatabricksAccountGroup",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="name",
                        node_field="display_name",
                        required=True,
                    ),
                    # description: Not available
                    # email: Not available
                ],
            ),
        ],
    ),
}
