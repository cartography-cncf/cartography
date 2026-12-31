INSTANCE_ID = "300000000000000001"
DEFAULT_ORG_ID = "300000000000000010"
PARTNER_ORG_ID = "300000000000000020"
PROJECT_ID = "300000000000000100"
ALICE_ID = "300000000000001000"
BOB_ID = "300000000000002000"
BILLING_SVC_ID = "300000000000003000"
WEB_APP_ID = "300000000000004000"
API_APP_ID = "300000000000005000"
SPA_APP_ID = "300000000000004100"
SAML_APP_ID = "300000000000004200"
PAT_ID = "300000000000006000"
MACHINE_KEY_ID = "300000000000007000"

GET_INSTANCE_RESPONSE = {
    "id": INSTANCE_ID,
    "changeDate": "2026-12-01T10:00:00Z",
    "creationDate": "2026-12-01T10:00:00Z",
    "name": "ZITADEL",
    "version": "v4.22.0",
    "customDomains": [
        {"instanceId": INSTANCE_ID, "domain": "zitadel-abc123.example.com"},
        {"instanceId": INSTANCE_ID, "domain": "auth.example.com", "primary": True},
    ],
}

LIST_ORGANIZATIONS_RESPONSE = [
    {
        "id": DEFAULT_ORG_ID,
        "details": {
            "resourceOwner": DEFAULT_ORG_ID,
            "creationDate": "2026-12-01T10:00:00Z",
            "changeDate": "2026-12-01T10:00:00Z",
        },
        "state": "ORGANIZATION_STATE_ACTIVE",
        "name": "Example",
        "primaryDomain": "example.auth.example.com",
    },
    {
        "id": PARTNER_ORG_ID,
        "details": {
            "resourceOwner": PARTNER_ORG_ID,
            "creationDate": "2026-12-02T10:00:00Z",
            "changeDate": "2026-12-02T10:00:00Z",
        },
        "state": "ORGANIZATION_STATE_ACTIVE",
        "name": "Partner",
        "primaryDomain": "partner.auth.example.com",
    },
]

LIST_HUMAN_USERS_RESPONSE = [
    {
        "userId": ALICE_ID,
        "details": {
            "resourceOwner": DEFAULT_ORG_ID,
            "creationDate": "2026-12-01T10:00:00Z",
            "changeDate": "2026-12-01T10:00:00Z",
        },
        "state": "USER_STATE_ACTIVE",
        "username": "alice",
        "loginNames": ["alice"],
        "preferredLoginName": "alice",
        "human": {
            "profile": {
                "givenName": "Alice",
                "familyName": "Liddell",
                "displayName": "Alice Liddell",
            },
            "email": {"email": "alice@example.com", "isVerified": True},
            "phone": {},
        },
    },
    {
        "userId": BOB_ID,
        "details": {
            "resourceOwner": PARTNER_ORG_ID,
            "creationDate": "2026-12-02T10:00:00Z",
            "changeDate": "2026-12-02T10:00:00Z",
        },
        "state": "USER_STATE_INACTIVE",
        "username": "bob",
        "loginNames": ["bob"],
        "preferredLoginName": "bob",
        "human": {
            "profile": {
                "givenName": "Bob",
                "familyName": "Builder",
                "displayName": "Bob Builder",
            },
            "email": {"email": "bob@partner.example.com"},
            "phone": {},
            "passwordChangeRequired": True,
        },
    },
]

LIST_MACHINE_USERS_RESPONSE = [
    {
        "userId": BILLING_SVC_ID,
        "details": {
            "resourceOwner": DEFAULT_ORG_ID,
            "creationDate": "2026-12-01T10:00:00Z",
            "changeDate": "2026-12-01T10:00:00Z",
        },
        "state": "USER_STATE_ACTIVE",
        "username": "billing-svc",
        "loginNames": ["billing-svc"],
        "preferredLoginName": "billing-svc",
        "machine": {"name": "Billing service", "description": "Calls the ledger"},
    },
]

# ListProjects also returns a copy of a granted project for each granted
# organization, with the granted* fields set.
LIST_PROJECTS_RESPONSE = [
    {
        "projectId": PROJECT_ID,
        "organizationId": DEFAULT_ORG_ID,
        "creationDate": "2026-12-01T10:00:00Z",
        "changeDate": "2026-12-01T10:00:00Z",
        "name": "Ledger",
        "state": "PROJECT_STATE_ACTIVE",
        "projectRoleAssertion": True,
        "authorizationRequired": True,
    },
    {
        "projectId": PROJECT_ID,
        "organizationId": DEFAULT_ORG_ID,
        "creationDate": "2026-12-03T10:00:00Z",
        "changeDate": "2026-12-03T10:00:00Z",
        "name": "Ledger",
        "state": "PROJECT_STATE_ACTIVE",
        "projectRoleAssertion": True,
        "authorizationRequired": True,
        "grantedOrganizationId": PARTNER_ORG_ID,
        "grantedOrganizationName": "Partner",
        "grantedState": "GRANTED_PROJECT_STATE_ACTIVE",
    },
]

LIST_PROJECT_ROLES_RESPONSE = [
    {
        "projectId": PROJECT_ID,
        "key": "reader",
        "displayName": "Reader",
        "group": "ledger",
    },
    {
        "projectId": PROJECT_ID,
        "key": "writer",
        "displayName": "Writer",
        "group": "ledger",
    },
]

# The applications of PROJECT_ID. ZITADEL before v4.10 leaves out projectId.
LIST_APPLICATIONS_RESPONSE = [
    {
        "applicationId": API_APP_ID,
        "state": "APPLICATION_STATE_ACTIVE",
        "name": "ledger-api",
        "apiConfiguration": {
            "clientId": "300000000000005001",
            "authMethodType": "API_AUTH_METHOD_TYPE_PRIVATE_KEY_JWT",
        },
    },
    {
        "applicationId": WEB_APP_ID,
        "state": "APPLICATION_STATE_ACTIVE",
        "name": "ledger-web",
        # The API omits applicationType and authMethodType when they hold
        # their defaults, OIDC_APP_TYPE_WEB and OIDC_AUTH_METHOD_TYPE_BASIC.
        "oidcConfiguration": {
            "redirectUris": ["https://ledger.example.com/callback"],
            "responseTypes": ["OIDC_RESPONSE_TYPE_CODE"],
            "grantTypes": ["OIDC_GRANT_TYPE_AUTHORIZATION_CODE"],
            "clientId": "300000000000004001",
        },
    },
    {
        "applicationId": SPA_APP_ID,
        "state": "APPLICATION_STATE_ACTIVE",
        "name": "ledger-spa",
        "oidcConfiguration": {
            "redirectUris": ["http://localhost:3000/callback"],
            "responseTypes": ["OIDC_RESPONSE_TYPE_CODE"],
            "grantTypes": ["OIDC_GRANT_TYPE_AUTHORIZATION_CODE"],
            "applicationType": "OIDC_APP_TYPE_USER_AGENT",
            "clientId": "300000000000004101",
            "authMethodType": "OIDC_AUTH_METHOD_TYPE_NONE",
            "nonCompliant": True,
            "developmentMode": True,
            "accessTokenType": "OIDC_TOKEN_TYPE_JWT",
        },
    },
    {
        "applicationId": SAML_APP_ID,
        "state": "APPLICATION_STATE_INACTIVE",
        "name": "wiki",
        "samlConfiguration": {"metadataUrl": "https://wiki.example.com/saml/metadata"},
    },
]

LIST_PROJECT_GRANTS_RESPONSE = [
    {
        "organizationId": DEFAULT_ORG_ID,
        "grantedOrganizationId": PARTNER_ORG_ID,
        "grantedOrganizationName": "Partner",
        "grantedRoleKeys": ["reader"],
        "projectId": PROJECT_ID,
        "projectName": "Ledger",
        "state": "PROJECT_GRANT_STATE_ACTIVE",
    },
]

LIST_AUTHORIZATIONS_RESPONSE = [
    {
        "id": "300000000000008001",
        "project": {"id": PROJECT_ID, "name": "Ledger"},
        "organization": {"id": DEFAULT_ORG_ID, "name": "Example"},
        "user": {"id": ALICE_ID, "organizationId": DEFAULT_ORG_ID},
        "state": "STATE_ACTIVE",
        "roles": [{"key": "reader"}, {"key": "writer"}],
    },
    {
        "id": "300000000000008002",
        "project": {"id": PROJECT_ID, "name": "Ledger"},
        "organization": {"id": DEFAULT_ORG_ID, "name": "Example"},
        "user": {"id": BILLING_SVC_ID, "organizationId": DEFAULT_ORG_ID},
        "state": "STATE_ACTIVE",
        "roles": [{"key": "writer"}],
    },
    {
        "id": "300000000000008003",
        "project": {"id": PROJECT_ID, "name": "Ledger"},
        "organization": {"id": PARTNER_ORG_ID, "name": "Partner"},
        "user": {"id": BOB_ID, "organizationId": PARTNER_ORG_ID},
        "state": "STATE_ACTIVE",
        "roles": [{"key": "reader"}],
    },
]

LIST_ADMINISTRATORS_RESPONSE = [
    {
        "user": {"id": ALICE_ID},
        "instance": True,
        "roles": ["IAM_OWNER"],
    },
    {
        "user": {"id": BOB_ID},
        "organization": {"id": PARTNER_ORG_ID, "name": "Partner"},
        "roles": ["ORG_OWNER"],
    },
    {
        "user": {"id": BILLING_SVC_ID},
        "project": {"id": PROJECT_ID, "name": "Ledger"},
        "roles": ["PROJECT_OWNER"],
    },
    {
        "user": {"id": BOB_ID},
        "projectGrant": {
            "id": "300000000000000300",
            "projectId": PROJECT_ID,
            "projectName": "Ledger",
            "organizationId": DEFAULT_ORG_ID,
            "grantedOrganizationId": PARTNER_ORG_ID,
        },
        "roles": ["PROJECT_GRANT_OWNER"],
    },
]

LIST_PERSONAL_ACCESS_TOKENS_RESPONSE = [
    {
        "id": PAT_ID,
        "userId": BILLING_SVC_ID,
        "organizationId": DEFAULT_ORG_ID,
        "expirationDate": "2029-01-01T00:00:00Z",
    },
]

LIST_MACHINE_KEYS_RESPONSE = [
    {
        "id": MACHINE_KEY_ID,
        "userId": BILLING_SVC_ID,
        "organizationId": DEFAULT_ORG_ID,
        "expirationDate": "2028-01-01T00:00:00Z",
    },
]
