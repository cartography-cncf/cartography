<!-- Generated from the data model. Do not edit manually. -->

## Zitadel Schema

```mermaid
graph LR
    ZitadelAdministrator -- ADMINISTERS --> ZitadelInstance
    ZitadelAdministrator -- ADMINISTERS --> ZitadelOrganization
    ZitadelAdministrator -- ADMINISTERS --> ZitadelProject
    ZitadelAdministrator -- ADMINISTERS --> ZitadelProjectGrant
    ZitadelAdministrator -- ASSIGNED_TO --> ZitadelServiceUser
    ZitadelAdministrator -- ASSIGNED_TO --> ZitadelUser
    ZitadelInstance -- RESOURCE --> ZitadelAdministrator
    ZitadelInstance -- RESOURCE --> ZitadelApplication
    ZitadelInstance -- RESOURCE --> ZitadelMachineKey
    ZitadelInstance -- RESOURCE --> ZitadelOrganization
    ZitadelInstance -- RESOURCE --> ZitadelPersonalAccessToken
    ZitadelInstance -- RESOURCE --> ZitadelProject
    ZitadelInstance -- RESOURCE --> ZitadelProjectGrant
    ZitadelInstance -- RESOURCE --> ZitadelProjectRole
    ZitadelInstance -- RESOURCE --> ZitadelServiceUser
    ZitadelInstance -- RESOURCE --> ZitadelUser
    ZitadelMachineKey -- OWNED_BY --> ZitadelServiceUser
    ZitadelOrganization -- CONTAINS --> ZitadelProject
    ZitadelOrganization -- CONTAINS --> ZitadelServiceUser
    ZitadelOrganization -- CONTAINS --> ZitadelUser
    ZitadelPersonalAccessToken -- OWNED_BY --> ZitadelServiceUser
    ZitadelProject -- CONTAINS --> ZitadelApplication
    ZitadelProject -- CONTAINS --> ZitadelProjectRole
    ZitadelProject -- HAS_GRANT --> ZitadelProjectGrant
    ZitadelProjectGrant -- GRANTED_TO --> ZitadelOrganization
    ZitadelProjectGrant -- GRANTS_ROLE --> ZitadelProjectRole
    ZitadelServiceUser -- HAS_ROLE --> ZitadelProjectRole
    ZitadelUser -- HAS_ROLE --> ZitadelProjectRole
```

### ZitadelAdministrator

The ZITADEL administrator roles that one user holds on one resource.

Administrator roles, such as IAM_OWNER or ORG_OWNER, control ZITADEL itself
rather than the applications that ZITADEL signs users in to. Cartography
loads one node for each user and resource pair, with every role the user
holds there.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID, user ID, scope, and resource ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the roles last changed. |
| creation_date |  | RFC 3339 timestamp when the roles were first assigned. |
| resource_id |  | ID of the instance, organization, project, or project grant. |
| roles |  | ZITADEL administrator roles, such as IAM_OWNER, ORG_OWNER, or PROJECT_OWNER. |
| scope |  | Resource type the roles apply to: instance, organization, project, or project_grant. |
| user_id | Yes | ID of the administrator user. |

#### Relationships

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelInstance)`: The administrator roles apply to the whole instance.

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelOrganization)`: The administrator roles apply to this organization.

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProject)`: The administrator roles apply to this project.

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProjectGrant)`: The administrator roles apply to this project grant.

- `(:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelServiceUser)`: The administrator roles belong to this service user.

- `(:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelUser)`: The administrator roles belong to this human user.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelAdministrator)`: The ZITADEL instance contains this administrator assignment.

### ZitadelApplication

A ZITADEL application, the OIDC, API, or SAML client that signs users in through ZITADEL.

> **Ontology Mapping**: This node uses the ontology label [`ThirdPartyApp`](#ontology-thirdpartyapp).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and application ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_token_type |  | Type of access token issued to the client, bearer or JWT. |
| app_type |  | OIDC application type, such as OIDC_APP_TYPE_WEB or OIDC_APP_TYPE_USER_AGENT. |
| application_id | Yes | ZITADEL application ID. |
| auth_method_type |  | How the client authenticates to ZITADEL, such as OIDC_AUTH_METHOD_TYPE_BASIC or API_AUTH_METHOD_TYPE_PRIVATE_KEY_JWT. |
| change_date |  | RFC 3339 timestamp when the application last changed. |
| client_id | Yes | OAuth client ID. |
| creation_date |  | RFC 3339 timestamp when the application was created. |
| dev_mode |  | Whether development mode relaxes redirect URI checks for the client. |
| enabled |  | Whether the application state is active. |
| grant_types |  | OAuth grant types that the client can use. |
| metadata_url |  | URL that ZITADEL reads the SAML service provider metadata from. |
| name |  | Application name. |
| non_compliant |  | Whether ZITADEL reports that the OIDC configuration breaks the OIDC specification. |
| post_logout_redirect_uris |  | Allowed post-logout redirect URIs. |
| project_id |  | ID of the project that contains the application. |
| protocol |  | Application protocol: oidc, api, or saml. |
| redirect_uris |  | Allowed redirect URIs. |
| response_types |  | OAuth response types that the client can use. |
| state |  | Application state, such as APPLICATION_STATE_ACTIVE. |
| *_ont_client_id* | Yes | Normalized field sourced from `client_id`. |
| *_ont_enabled* | Yes | Normalized field sourced from `enabled`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_native_app* | Yes | Normalized field sourced from `app_type`. |
| *_ont_protocol* | Yes | Normalized field sourced from `protocol`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:AUTHORIZED]->(:ZitadelApplication)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:ZitadelProject)-[:CONTAINS]->(:ZitadelApplication)`: The ZITADEL project contains this application.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelApplication)`: The ZITADEL instance contains this application.

### ZitadelInstance

A ZITADEL instance, the tenant that holds organizations, users, and projects.

One ZITADEL installation can serve several instances. Each Cartography sync
covers the one instance that the configured URL resolves to.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | ZITADEL instance ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the instance last changed. |
| creation_date |  | RFC 3339 timestamp when the instance was created. |
| name |  | Instance name. |
| primary_domain |  | Primary custom domain of the instance. |
| url |  | Base URL that Cartography used to reach the instance. |
| version |  | ZITADEL version that serves the instance. |
| *_ont_domain* | Yes | Normalized field sourced from `primary_domain`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelInstance)`: The administrator roles apply to the whole instance.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelAdministrator)`: The ZITADEL instance contains this administrator assignment.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelApplication)`: The ZITADEL instance contains this application.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelMachineKey)`: The ZITADEL instance contains this machine key.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelOrganization)`: The ZITADEL instance contains this organization.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelPersonalAccessToken)`: The ZITADEL instance contains this personal access token.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProject)`: The ZITADEL instance contains this project.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectGrant)`: The ZITADEL instance contains this project grant.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectRole)`: The ZITADEL instance contains this project role.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelServiceUser)`: The ZITADEL instance contains this service user.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelUser)`: The ZITADEL instance contains this user.

### ZitadelMachineKey

A key pair that a ZITADEL service user signs JWT profile assertions with.

ZITADEL never returns the private key, so Cartography stores only its
metadata.

> **Ontology Mapping**: This node uses the ontology label [`APIKey`](#ontology-apikey).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and credential ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the credential last changed. |
| creation_date |  | RFC 3339 timestamp when the credential was created. |
| credential_id | Yes | ZITADEL credential ID. |
| expiration_date |  | RFC 3339 timestamp when the credential expires. |
| name |  | Credential ID, kept as the name because ZITADEL credentials have no name. |
| organization_id |  | ID of the organization of the owning user. |
| user_id |  | ID of the service user that owns the credential. |
| *_ont_created_at* | Yes | Normalized field sourced from `creation_date`. |
| *_ont_expires_at* | Yes | Normalized field sourced from `expiration_date`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_updated_at* | Yes | Normalized field sourced from `change_date`. |

#### Relationships

- `(:ZitadelMachineKey)-[:OWNED_BY]->(:ZitadelServiceUser)`: The service user signs JWT assertions with this machine key.

- `(:User)-[:OWNS]->(:ZitadelMachineKey)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelMachineKey)`: The ZITADEL instance contains this machine key.

### ZitadelOrganization

A ZITADEL organization, which owns users, projects, and applications.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and organization ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the organization last changed. |
| creation_date |  | RFC 3339 timestamp when the organization was created. |
| name |  | Organization name. |
| organization_id | Yes | ZITADEL organization ID. |
| primary_domain |  | Primary domain of the organization. |
| state |  | Organization state, such as ORGANIZATION_STATE_ACTIVE. |

#### Relationships

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelOrganization)`: The administrator roles apply to this organization.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelProject)`: The ZITADEL organization owns this project.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelServiceUser)`: The ZITADEL organization owns this service user.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelUser)`: The ZITADEL organization owns this user.

- `(:ZitadelProjectGrant)-[:GRANTED_TO]->(:ZitadelOrganization)`: The project grant gives this organization access to the project.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelOrganization)`: The ZITADEL instance contains this organization.

### ZitadelPersonalAccessToken

A personal access token that a ZITADEL service user authenticates with.

ZITADEL never returns the token value, so Cartography stores only its
metadata.

> **Ontology Mapping**: This node uses the ontology label [`APIKey`](#ontology-apikey).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and credential ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the credential last changed. |
| creation_date |  | RFC 3339 timestamp when the credential was created. |
| credential_id | Yes | ZITADEL credential ID. |
| expiration_date |  | RFC 3339 timestamp when the credential expires. |
| name |  | Credential ID, kept as the name because ZITADEL credentials have no name. |
| organization_id |  | ID of the organization of the owning user. |
| user_id |  | ID of the service user that owns the credential. |
| *_ont_created_at* | Yes | Normalized field sourced from `creation_date`. |
| *_ont_expires_at* | Yes | Normalized field sourced from `expiration_date`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_updated_at* | Yes | Normalized field sourced from `change_date`. |

#### Relationships

- `(:ZitadelPersonalAccessToken)-[:OWNED_BY]->(:ZitadelServiceUser)`: The service user authenticates with this personal access token.

- `(:User)-[:OWNS]->(:ZitadelPersonalAccessToken)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelPersonalAccessToken)`: The ZITADEL instance contains this personal access token.

### ZitadelProject

A ZITADEL project, which groups applications and defines the roles they check.

Cartography loads the projects that organizations own. A project that one
organization grants to another appears once, under its owner, with a
`ZitadelProjectGrant` for each organization that it is granted to.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and project ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| authorization_required |  | Whether a user needs a role in the project to sign in to its applications. |
| change_date |  | RFC 3339 timestamp when the project last changed. |
| creation_date |  | RFC 3339 timestamp when the project was created. |
| name |  | Project name. |
| organization_id |  | ID of the organization that owns the project. |
| private_labeling_setting |  | Which organization's branding ZITADEL shows on the sign-in page. |
| project_access_required |  | Whether the user's organization needs access to the project to sign in. |
| project_id | Yes | ZITADEL project ID. |
| project_role_assertion |  | Whether ZITADEL adds the user's project roles to tokens. |
| state |  | Project state, such as PROJECT_STATE_ACTIVE. |

#### Relationships

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProject)`: The administrator roles apply to this project.

- `(:ZitadelProject)-[:CONTAINS]->(:ZitadelApplication)`: The ZITADEL project contains this application.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelProject)`: The ZITADEL organization owns this project.

- `(:ZitadelProject)-[:CONTAINS]->(:ZitadelProjectRole)`: The ZITADEL project defines this role.

- `(:ZitadelProject)-[:HAS_GRANT]->(:ZitadelProjectGrant)`: The ZITADEL project is shared with another organization through this grant.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProject)`: The ZITADEL instance contains this project.

### ZitadelProjectGrant

A grant that shares a ZITADEL project with another organization.

The granted organization can assign the listed project roles to its own
users, which lets users from outside the owning organization sign in to the
project's applications.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID, project ID, and granted organization ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the grant last changed. |
| creation_date |  | RFC 3339 timestamp when the grant was created. |
| granted_organization_id | Yes | ID of the organization that receives the grant. |
| granted_organization_name |  | Name of the organization that receives the grant. |
| granted_role_keys |  | Keys of the project roles that the granted organization can assign. |
| organization_id |  | ID of the organization that owns the project. |
| project_id | Yes | ID of the granted project. |
| project_name |  | Name of the granted project. |
| state |  | Grant state, such as PROJECT_GRANT_STATE_ACTIVE. |

#### Relationships

- `(:ZitadelAdministrator)-[:ADMINISTERS]->(:ZitadelProjectGrant)`: The administrator roles apply to this project grant.

- `(:ZitadelProjectGrant)-[:GRANTED_TO]->(:ZitadelOrganization)`: The project grant gives this organization access to the project.

- `(:ZitadelProjectGrant)-[:GRANTS_ROLE]->(:ZitadelProjectRole)`: The granted organization can assign this project role to its own users.

- `(:ZitadelProject)-[:HAS_GRANT]->(:ZitadelProjectGrant)`: The ZITADEL project is shared with another organization through this grant.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectGrant)`: The ZITADEL instance contains this project grant.

### ZitadelProjectRole

A role that a ZITADEL project defines and that authorizations give to users.

> **Ontology Mapping**: This node uses the ontology label [`PermissionRole`](#ontology-permissionrole).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID, project ID, and role key. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the role last changed. |
| creation_date |  | RFC 3339 timestamp when the role was created. |
| group |  | Group that the console uses to list related roles. |
| key | Yes | Role key that tokens carry. |
| name |  | Role display name. |
| project_id |  | ID of the project that defines the role. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_scope* | Yes | Property generated by the ontology mapping. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Property generated by the ontology mapping. |

#### Relationships

- `(:ZitadelProject)-[:CONTAINS]->(:ZitadelProjectRole)`: The ZITADEL project defines this role.

- `(:ZitadelProjectGrant)-[:GRANTS_ROLE]->(:ZitadelProjectRole)`: The granted organization can assign this project role to its own users.

- `(:ZitadelServiceUser)-[:HAS_ROLE]->(:ZitadelProjectRole)`: An active ZITADEL authorization gives the service user this project role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:ZitadelUser)-[:HAS_ROLE]->(:ZitadelProjectRole)`: An active ZITADEL authorization gives the user this project role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelProjectRole)`: The ZITADEL instance contains this project role.

### ZitadelServiceUser

A ZITADEL machine user, a non-human identity that services authenticate as.

Machine users sign in with personal access tokens, machine keys, or client
credentials, and receive project roles through authorizations like human
users.

> **Ontology Mapping**: This node uses the ontology label [`ServiceAccount`](#ontology-serviceaccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and user ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_token_type |  | Type of access token ZITADEL issues to the service user, bearer or JWT. |
| change_date |  | RFC 3339 timestamp when the user last changed. |
| creation_date |  | RFC 3339 timestamp when the user was created. |
| description |  | Service user description. |
| login_names |  | Every login name of the service user. |
| name |  | Service user name. |
| organization_id |  | ID of the organization that owns the user. |
| preferred_login_name |  | Login name that ZITADEL shows first. |
| state |  | User state, such as USER_STATE_ACTIVE. |
| user_id | Yes | ZITADEL user ID. |
| username | Yes | Username. |
| *_ont_active* | Yes | Normalized field sourced from `state`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelServiceUser)`: The administrator roles belong to this service user.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelServiceUser)`: The ZITADEL organization owns this service user.

- `(:ZitadelServiceUser)-[:HAS_ROLE]->(:ZitadelProjectRole)`: An active ZITADEL authorization gives the service user this project role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:ZitadelMachineKey)-[:OWNED_BY]->(:ZitadelServiceUser)`: The service user signs JWT assertions with this machine key.

- `(:ZitadelPersonalAccessToken)-[:OWNED_BY]->(:ZitadelServiceUser)`: The service user authenticates with this personal access token.

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelServiceUser)`: The ZITADEL instance contains this service user.

### ZitadelUser

A ZITADEL human user, a person who signs in interactively.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Node ID, built from the instance ID and user ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| change_date |  | RFC 3339 timestamp when the user last changed. |
| creation_date |  | RFC 3339 timestamp when the user was created. |
| display_name |  | Display name. |
| email | Yes | Email address. |
| email_verified |  | Whether the email address is verified. |
| first_name |  | Given name. |
| last_name |  | Family name. |
| login_names |  | Every login name the user can sign in with. |
| mfa_init_skipped |  | RFC 3339 timestamp when the user last skipped MFA setup. |
| organization_id |  | ID of the organization that owns the user. |
| password_change_required |  | Whether the user must change the password at the next sign-in. |
| password_changed |  | RFC 3339 timestamp when the password last changed. |
| phone |  | Phone number. |
| phone_verified |  | Whether the phone number is verified. |
| preferred_login_name |  | Login name that ZITADEL shows first. |
| state |  | User state, such as USER_STATE_ACTIVE. |
| user_id | Yes | ZITADEL user ID. |
| username | Yes | Username. |
| *_ont_active* | Yes | Normalized field sourced from `state`. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_firstname* | Yes | Normalized field sourced from `first_name`. |
| *_ont_fullname* | Yes | Normalized field sourced from `display_name`. |
| *_ont_lastname* | Yes | Normalized field sourced from `last_name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_username* | Yes | Normalized field sourced from `username`. |

#### Relationships

- `(:ZitadelAdministrator)-[:ASSIGNED_TO]->(:ZitadelUser)`: The administrator roles belong to this human user.

- `(:ZitadelOrganization)-[:CONTAINS]->(:ZitadelUser)`: The ZITADEL organization owns this user.

- `(:User)-[:HAS_ACCOUNT]->(:ZitadelUser)`: generated by analysis job `Ontology - UserAccount HAS_ACCOUNT User linking by normalized email`.

- `(:ZitadelUser)-[:HAS_ROLE]->(:ZitadelProjectRole)`: An active ZITADEL authorization gives the user this project role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:ZitadelInstance)-[:RESOURCE]->(:ZitadelUser)`: The ZITADEL instance contains this user.
