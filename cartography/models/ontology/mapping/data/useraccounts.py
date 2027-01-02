from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

entra_mapping = OntologyMapping(
    module_name="microsoft",
    nodes=[
        OntologyNodeMapping(
            node_label="EntraUser",
            fields=[
                # Entra leaves `mail` empty for accounts without a mailbox, such
                # as admin and service accounts. The UPN is their sign-in name.
                OntologyFieldMapping(
                    ontology_field="email",
                    node_field="email",
                    required=True,
                    special_handling="coalesce",
                    extra={"fields": ["user_principal_name"]},
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="given_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="surname"),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
                OntologyFieldMapping(
                    ontology_field="active", node_field="account_enabled"
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity",
                    node_field="last_successful_sign_in_date_time",
                ),
            ],
        ),
    ],
)
onepassword_mapping = OntologyMapping(
    module_name="onepassword",
    nodes=[
        OntologyNodeMapping(
            node_label="OnePasswordUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="inactive",
                    node_field="state",
                    extra={"values": ["SUSPENDED", "PROVISION_SUSPENDED", "DELETED"]},
                    special_handling="equal_boolean",
                ),
                # has_mfa, lastactivity: Not available in collector snapshots
            ],
        ),
    ],
)
lastpass_mapping = OntologyMapping(
    module_name="lastpass",
    nodes=[
        OntologyNodeMapping(
            node_label="LastpassUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa",
                    node_field="multifactor",
                    special_handling="to_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="disabled",
                    special_handling="invert_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login"
                ),
            ],
        ),
    ],
)
gsuite_mapping = OntologyMapping(
    module_name="gsuite",
    nodes=[
        OntologyNodeMapping(
            node_label="GSuiteUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="given_name"
                ),
                OntologyFieldMapping(
                    ontology_field="lastname", node_field="family_name"
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa", node_field="is_enrolled_in_2_sv"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="suspended",
                    extra={"fields": ["archived"]},
                    special_handling="nor_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login_time"
                ),
            ],
        ),
    ],
)
googleworkspace_mapping = OntologyMapping(
    module_name="googleworkspace",
    nodes=[
        OntologyNodeMapping(
            node_label="GoogleWorkspaceUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="given_name"
                ),
                OntologyFieldMapping(
                    ontology_field="lastname", node_field="family_name"
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa", node_field="is_enrolled_in_2_sv"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="suspended",
                    extra={"fields": ["archived"]},
                    special_handling="nor_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login_time"
                ),
            ],
        ),
    ],
)
anthropic_mapping = OntologyMapping(
    module_name="anthropic",
    nodes=[
        OntologyNodeMapping(
            node_label="AnthropicUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
devin_mapping = OntologyMapping(
    module_name="devin",
    nodes=[
        OntologyNodeMapping(
            node_label="DevinUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
pylon_mapping = OntologyMapping(
    module_name="pylon",
    nodes=[
        OntologyNodeMapping(
            node_label="PylonUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="is_deactivated",
                    special_handling="invert_boolean",
                ),
                # has_mfa: Not available; sign-in happens through Slack, Google,
                # Microsoft, or SAML.
                # lastactivity: Not available
            ],
        ),
    ],
)
cursor_mapping = OntologyMapping(
    module_name="cursor",
    nodes=[
        OntologyNodeMapping(
            node_label="CursorUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="is_removed",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)
airbyte_mapping = OntologyMapping(
    module_name="airbyte",
    nodes=[
        OntologyNodeMapping(
            node_label="AirbyteUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
cloudflare_mapping = OntologyMapping(
    module_name="cloudflare",
    nodes=[
        OntologyNodeMapping(
            node_label="CloudflareMember",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="firstname"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="lastname"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="status",
                    extra={"values": ["accepted"]},
                    special_handling="equal_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="has_mfa",
                    node_field="two_factor_authentication_enabled",
                ),
            ],
        ),
    ],
)
duo_mapping = OntologyMapping(
    module_name="duo",
    nodes=[
        OntologyNodeMapping(
            node_label="DuoUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="firstname"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="lastname"),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="realname"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="status",
                    extra={"values": ["active", "bypass"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)
github_mapping = OntologyMapping(
    module_name="github",
    nodes=[
        OntologyNodeMapping(
            node_label="GitHubUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="fullname"),
                # has_mfa: GitHub reports 2FA per organization, so the GitHub user
                # organization facts analysis jobs project `_ont_has_mfa` together
                # with `has_2fa_enabled` from all of the user's organizations.
            ],
        ),
    ],
)
gitlab_mapping = OntologyMapping(
    module_name="gitlab",
    nodes=[
        OntologyNodeMapping(
            node_label="GitLabUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="state",
                    extra={"values": ["active"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)
keycloak_mapping = OntologyMapping(
    module_name="keycloak",
    nodes=[
        OntologyNodeMapping(
            node_label="KeycloakUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="enabled",
                ),
                OntologyFieldMapping(ontology_field="has_mfa", node_field="totp"),
            ],
        ),
    ],
)
openai_mapping = OntologyMapping(
    module_name="openai",
    nodes=[
        OntologyNodeMapping(
            node_label="OpenAIUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
scaleway_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="locked",
                    special_handling="invert_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login_at"
                ),
                OntologyFieldMapping(ontology_field="has_mfa", node_field="mfa"),
            ],
        ),
    ],
)
snipeit_mapping = OntologyMapping(
    module_name="snipeit",
    nodes=[
        OntologyNodeMapping(
            node_label="SnipeitUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
            ],
        ),
    ],
)
tailscale_mapping = OntologyMapping(
    module_name="tailscale",
    nodes=[
        OntologyNodeMapping(
            node_label="TailscaleUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
                OntologyFieldMapping(
                    ontology_field="username", node_field="login_name"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="status",
                    extra={"values": ["active", "idle"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)
oci_mapping = OntologyMapping(
    module_name="oci",
    nodes=[
        OntologyNodeMapping(
            node_label="OCIUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa", node_field="is_mfa_activated"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="lifecycle_state",
                    extra={"values": ["ACTIVE"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)
okta_mapping = OntologyMapping(
    module_name="okta",
    nodes=[
        OntologyNodeMapping(
            node_label="OktaUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login"
                ),
            ],
        ),
    ],
)
aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSUser",
            eligible_for_source=False,
            fields=[
                OntologyFieldMapping(ontology_field="username", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_authenticated"
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="AWSSSOUser",
            eligible_for_source=False,
            fields=[
                OntologyFieldMapping(ontology_field="username", node_field="user_name"),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="user_status",
                    extra={"values": ["ENABLED"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)
slack_mapping = OntologyMapping(
    module_name="slack",
    nodes=[
        OntologyNodeMapping(
            node_label="SlackUser",
            fields=[
                OntologyFieldMapping(ontology_field="email", node_field="email"),
                OntologyFieldMapping(ontology_field="username", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(ontology_field="fullname", node_field="real_name"),
                OntologyFieldMapping(ontology_field="has_mfa", node_field="has_mfa"),
                OntologyFieldMapping(ontology_field="inactive", node_field="deleted"),
            ],
        ),
    ],
)
notion_mapping = OntologyMapping(
    module_name="notion",
    nodes=[
        OntologyNodeMapping(
            node_label="NotionUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email",
                    node_field="email",
                    required=True,
                ),
                OntologyFieldMapping(ontology_field="username", node_field="email"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
spacelift_mapping = OntologyMapping(
    module_name="spacelift",
    nodes=[
        OntologyNodeMapping(
            node_label="SpaceliftUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                # firstname: not available in SpaceliftUser
                # lastname: not available in SpaceliftUser
                # has_mfa: not available in SpaceliftUser
                # active/inactive: not available in SpaceliftUser
                # lastactivity: not available in SpaceliftUser
            ],
        ),
    ],
)
sentry_mapping = OntologyMapping(
    module_name="sentry",
    nodes=[
        OntologyNodeMapping(
            node_label="SentryUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa",
                    node_field="has_2fa",
                ),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="pending",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)
pagerduty_mapping = OntologyMapping(
    module_name="pagerduty",
    nodes=[
        OntologyNodeMapping(
            node_label="PagerDutyUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
            ],
        ),
    ],
)
opsgenie_mapping = OntologyMapping(
    module_name="opsgenie",
    nodes=[
        OntologyNodeMapping(
            node_label="OpsgenieUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="username", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="full_name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="blocked",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)
jumpcloud_mapping = OntologyMapping(
    module_name="jumpcloud",
    nodes=[
        OntologyNodeMapping(
            node_label="JumpCloudUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="firstname"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="lastname"),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="suspended",
                    special_handling="invert_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="has_mfa",
                    node_field="mfa_configured",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="lastlogin"
                ),
            ],
        ),
    ],
)

workos_useraccounts_mapping = OntologyMapping(
    module_name="workos",
    nodes=[
        OntologyNodeMapping(
            node_label="WorkOSUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_sign_in_at"
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="WorkOSDirectoryUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="state",
                    extra={"values": ["active"]},
                    special_handling="equal_boolean",
                ),
            ],
        ),
    ],
)

# UserAccount fields:
# has_mfa
# inactive
# lastactivity

netlify_mapping = OntologyMapping(
    module_name="netlify",
    nodes=[
        OntologyNodeMapping(
            node_label="NetlifyUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="full_name"),
                # Netlify returns one `full_name` string and never splits it, so firstname and
                # lastname stay unmapped rather than guessed from a space.
                OntologyFieldMapping(
                    ontology_field="has_mfa", node_field="mfa_enabled"
                ),
                # active: not available at the identity level. Netlify's only signal is
                # `pending`, which is true while an invitation to one specific team is
                # outstanding. It lives on the MEMBER_OF edge, because a shared identity may be
                # pending in one team and accepted in another, so projecting it onto the node
                # would let whichever team synced last decide the answer. Ask
                # `(:NetlifyUser)-[r:MEMBER_OF]->(:NetlifyAccount) WHERE NOT r.pending` instead.
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_activity_date"
                ),
            ],
        ),
    ],
)

subimage_mapping = OntologyMapping(
    module_name="subimage",
    nodes=[
        OntologyNodeMapping(
            node_label="SubImageTeamMember",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
            ],
        ),
    ],
)

kubernetes_mapping = OntologyMapping(
    module_name="kubernetes",
    nodes=[
        OntologyNodeMapping(
            node_label="KubernetesUser",
            eligible_for_source=False,
            fields=[
                OntologyFieldMapping(ontology_field="username", node_field="name"),
                # email: Not available
            ],
        ),
    ],
)

salesforce_mapping = OntologyMapping(
    module_name="salesforce",
    nodes=[
        OntologyNodeMapping(
            node_label="SalesforceUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(ontology_field="active", node_field="is_active"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login_date"
                ),
            ],
        ),
    ],
)
vercel_mapping = OntologyMapping(
    module_name="vercel",
    nodes=[
        OntologyNodeMapping(
            node_label="VercelUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(ontology_field="active", node_field="confirmed"),
            ],
        ),
    ],
)

railway_mapping = OntologyMapping(
    module_name="railway",
    nodes=[
        OntologyNodeMapping(
            node_label="RailwayUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa", node_field="two_factor_auth_enabled"
                ),
                # username: Railway has no username, only email and display name.
                # active: Railway does not expose an account status on workspace members.
            ],
        ),
    ],
)

supabase_mapping = OntologyMapping(
    module_name="supabase",
    nodes=[
        OntologyNodeMapping(
            node_label="SupabaseOrganizationMember",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="user_name"),
                OntologyFieldMapping(
                    ontology_field="has_mfa",
                    node_field="mfa_enabled",
                    special_handling="to_boolean",
                ),
                # inactive: Not available. The members endpoint lists only current
                # members, with no suspended or deactivated state.
                # lastactivity: Not available.
            ],
        ),
    ],
)


modal_mapping = OntologyMapping(
    module_name="modal",
    nodes=[
        OntologyNodeMapping(
            node_label="ModalUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                # Modal's display name doubles as the workspace username: it is the value
                # the API uses to attribute object creation.
                OntologyFieldMapping(
                    ontology_field="username", node_field="display_name"
                ),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
                # inactive / lastactivity: deliberately unmapped. Modal reports removal and
                # last-activity per *workspace membership*, not per account, and a ModalUser is
                # a shared identity. Mapping them would mark a user removed from one workspace
                # as globally inactive. They live on the MEMBER_OF relationship instead.
                # firstname / lastname: Modal exposes only a single display name.
                # has_mfa: not exposed; MFA is delegated to the identity provider.
            ],
        ),
    ],
)

miradore_mapping = OntologyMapping(
    module_name="miradore",
    nodes=[
        OntologyNodeMapping(
            node_label="MiradoreUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="firstname"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="lastname"),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="retired",
                    special_handling="invert_boolean",
                ),
            ],
        ),
    ],
)

huntress_mapping = OntologyMapping(
    module_name="huntress",
    nodes=[
        OntologyNodeMapping(
            node_label="HuntressUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                # username, firstname, lastname, has_mfa, active and lastactivity: a
                # membership exposes only the user's id, email and display name.
            ],
        ),
    ],
)

zendesk_mapping = OntologyMapping(
    module_name="zendesk",
    nodes=[
        OntologyNodeMapping(
            node_label="ZendeskUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="suspended",
                    special_handling="invert_boolean",
                ),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="last_login_at"
                ),
            ],
        ),
    ],
)

langsmith_mapping = OntologyMapping(
    module_name="langsmith",
    nodes=[
        OntologyNodeMapping(
            node_label="LangSmithUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                # active: Not mapped - whether an identity is disabled is per-organization
                # state in LangSmith and lives on LangSmithOrgMembership. A user can be
                # disabled in one organization and active in another, so there is no single
                # value to put on the shared user node.
                # username: Not available - LangSmith identifies users by email and
                # ls_user_id; there is no separate username.
                # has_mfa: Not available - MFA is handled by the upstream identity
                # provider, and LangSmith does not report enrollment.
                # lastactivity: Not available on the member endpoints. The closest signal
                # is LangSmithApiKey.last_used_at, which is per-credential rather than
                # per-user.
            ],
        ),
    ],
)


neon_mapping = OntologyMapping(
    module_name="neon",
    nodes=[
        OntologyNodeMapping(
            node_label="NeonOrganizationMember",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="has_mfa", node_field="has_mfa"),
                OntologyFieldMapping(
                    ontology_field="inactive",
                    node_field="deactivated_at",
                    special_handling="to_boolean",
                ),
                # username: Not available. Neon identifies users by email.
                # lastactivity: Not available.
            ],
        ),
    ],
)


fireworks_mapping = OntologyMapping(
    module_name="fireworks",
    nodes=[
        OntologyNodeMapping(
            node_label="FireworksUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
            ],
        ),
    ],
)


baseten_mapping = OntologyMapping(
    module_name="baseten",
    nodes=[
        OntologyNodeMapping(
            node_label="BasetenUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                # inactive: Baseten lists joined members only; deactivated users are
                # absent from GET /v1/users.
                # has_mfa: Baseten does not expose MFA or SSO status per user.
            ],
        ),
    ],
)


fivetran_mapping = OntologyMapping(
    module_name="fivetran",
    nodes=[
        OntologyNodeMapping(
            node_label="FivetranUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="given_name"
                ),
                OntologyFieldMapping(
                    ontology_field="lastname", node_field="family_name"
                ),
                OntologyFieldMapping(ontology_field="active", node_field="active"),
                OntologyFieldMapping(
                    ontology_field="lastactivity", node_field="logged_in_at"
                ),
            ],
        ),
    ],
)


# ZITADEL
zitadel_useraccounts_mapping = OntologyMapping(
    module_name="zitadel",
    nodes=[
        OntologyNodeMapping(
            node_label="ZitadelUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="display_name"
                ),
                OntologyFieldMapping(
                    ontology_field="firstname", node_field="first_name"
                ),
                OntologyFieldMapping(ontology_field="lastname", node_field="last_name"),
                OntologyFieldMapping(
                    ontology_field="active",
                    node_field="state",
                    extra={"values": ["USER_STATE_ACTIVE"]},
                    special_handling="equal_boolean",
                ),
                # has_mfa, lastactivity: Not available in the user list
            ],
        ),
    ],
)


bloodhound_mapping = OntologyMapping(
    module_name="bloodhound",
    nodes=[
        OntologyNodeMapping(
            node_label="ADUser",
            fields=[
                OntologyFieldMapping(
                    ontology_field="email", node_field="email", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="username", node_field="samaccountname"
                ),
                OntologyFieldMapping(
                    ontology_field="fullname", node_field="displayname"
                ),
                OntologyFieldMapping(ontology_field="active", node_field="enabled"),
                # lastactivity: lastlogontimestamp lags by up to 14 days, so it is
                # left on the node only.
                # has_mfa: not an AD attribute.
            ],
        ),
    ],
)

USERACCOUNTS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "bloodhound": bloodhound_mapping,
    "fivetran": fivetran_mapping,
    "baseten": baseten_mapping,
    "hex": OntologyMapping(
        module_name="hex",
        nodes=[
            OntologyNodeMapping(
                node_label="HexUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(ontology_field="fullname", node_field="name"),
                    OntologyFieldMapping(
                        ontology_field="lastactivity", node_field="last_login_date"
                    ),
                ],
            ),
        ],
    ),
    "fireworks": fireworks_mapping,
    "jira": OntologyMapping(
        module_name="jira",
        nodes=[
            OntologyNodeMapping(
                node_label="JiraUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="fullname", node_field="display_name"
                    ),
                    OntologyFieldMapping(ontology_field="active", node_field="active"),
                ],
            )
        ],
    ),
    "zoom": OntologyMapping(
        module_name="zoom",
        nodes=[
            OntologyNodeMapping(
                node_label="ZoomUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="firstname", node_field="first_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="lastname", node_field="last_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="fullname", node_field="display_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="active",
                        node_field="status",
                        special_handling="equal_boolean",
                        extra={"values": ["active"]},
                    ),
                    OntologyFieldMapping(
                        ontology_field="lastactivity", node_field="last_login_time"
                    ),
                ],
            )
        ],
    ),
    "zendesk": zendesk_mapping,
    "microsoft": entra_mapping,
    "huntress": huntress_mapping,
    "lastpass": lastpass_mapping,
    "onepassword": onepassword_mapping,
    "gsuite": gsuite_mapping,
    "anthropic": anthropic_mapping,
    "devin": devin_mapping,
    "pylon": pylon_mapping,
    "cursor": cursor_mapping,
    "airbyte": airbyte_mapping,
    "cloudflare": cloudflare_mapping,
    "duo": duo_mapping,
    "github": github_mapping,
    "gitlab": gitlab_mapping,
    "keycloak": keycloak_mapping,
    "salesforce": salesforce_mapping,
    "oci": oci_mapping,
    "openai": openai_mapping,
    "scaleway": scaleway_mapping,
    "miradore": miradore_mapping,
    "snipeit": snipeit_mapping,
    "tailscale": tailscale_mapping,
    "okta": okta_mapping,
    "aws": aws_mapping,
    "googleworkspace": googleworkspace_mapping,
    "slack": slack_mapping,
    "notion": notion_mapping,
    "spacelift": spacelift_mapping,
    "pagerduty": pagerduty_mapping,
    "opsgenie": opsgenie_mapping,
    "workos": workos_useraccounts_mapping,
    "sentry": sentry_mapping,
    "subimage": subimage_mapping,
    "kubernetes": kubernetes_mapping,
    "jumpcloud": jumpcloud_mapping,
    "vercel": vercel_mapping,
    "railway": railway_mapping,
    "netlify": netlify_mapping,
    "databricks": OntologyMapping(
        module_name="databricks",
        nodes=[
            OntologyNodeMapping(
                node_label="DatabricksUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="fullname", node_field="display_name"
                    ),
                    OntologyFieldMapping(ontology_field="active", node_field="active"),
                ],
            ),
            OntologyNodeMapping(
                node_label="DatabricksAccountUser",
                fields=[
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="fullname", node_field="display_name"
                    ),
                    OntologyFieldMapping(ontology_field="active", node_field="active"),
                ],
            ),
        ],
    ),
    "supabase": supabase_mapping,
    "neon": neon_mapping,
    "modal": modal_mapping,
    "snowflake": OntologyMapping(
        module_name="snowflake",
        nodes=[
            OntologyNodeMapping(
                node_label="SnowflakeUser",
                fields=[
                    # Snowflake does not require a user to have an email, so an
                    # emailless user is normalized but not promoted to a canonical
                    # User node.
                    OntologyFieldMapping(
                        ontology_field="email", node_field="email", required=True
                    ),
                    OntologyFieldMapping(
                        ontology_field="username", node_field="login_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="firstname", node_field="first_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="lastname", node_field="last_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="fullname", node_field="display_name"
                    ),
                    OntologyFieldMapping(
                        ontology_field="active",
                        node_field="disabled",
                        special_handling="invert_boolean",
                    ),
                    OntologyFieldMapping(
                        ontology_field="has_mfa", node_field="has_mfa"
                    ),
                    OntologyFieldMapping(
                        ontology_field="lastactivity",
                        node_field="last_successful_login",
                    ),
                ],
            ),
        ],
    ),
    "langsmith": langsmith_mapping,
    "zitadel": zitadel_useraccounts_mapping,
}
