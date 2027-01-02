<!-- Generated from the data model. Do not edit manually. -->

## Langsmith Schema

```mermaid
graph LR
    LangSmithAccessPolicy -- ATTACHED_TO --> LangSmithRole
    LangSmithAccessPolicy -- ATTACHED_TO --> LangSmithUserGroup
    LangSmithAgent -- HAS_CREDENTIAL --> LangSmithAgentCredential
    LangSmithAgent -- OWNED_BY --> LangSmithUser
    LangSmithAgentCredential -- FOR_PROVIDER --> LangSmithOAuthProvider
    LangSmithAgentCredential -- ON_BEHALF_OF --> LangSmithUser
    LangSmithApiKey -- ASSUMES --> LangSmithRole
    LangSmithApiKey -- OWNED_BY --> LangSmithUser
    LangSmithApiKey -- SCOPED_TO --> LangSmithWorkspace
    LangSmithDeployment -- RUNS --> LangSmithAgent
    LangSmithDeployment -- TAGGED --> LangSmithResourceTag
    LangSmithDeployment -- TRACES_TO --> LangSmithProject
    LangSmithOrgMembership -- HAS_ROLE --> LangSmithRole
    LangSmithOrganization -- RESOURCE --> LangSmithAccessPolicy
    LangSmithOrganization -- RESOURCE --> LangSmithApiKey
    LangSmithOrganization -- RESOURCE --> LangSmithDataPlane
    LangSmithOrganization -- RESOURCE --> LangSmithOAuthClient
    LangSmithOrganization -- RESOURCE --> LangSmithOAuthProvider
    LangSmithOrganization -- RESOURCE --> LangSmithOrgMembership
    LangSmithOrganization -- RESOURCE --> LangSmithPermission
    LangSmithOrganization -- RESOURCE --> LangSmithProject
    LangSmithOrganization -- RESOURCE --> LangSmithRole
    LangSmithOrganization -- RESOURCE --> LangSmithSSOProvider
    LangSmithOrganization -- RESOURCE --> LangSmithServiceAccount
    LangSmithOrganization -- RESOURCE --> LangSmithUserGroup
    LangSmithOrganization -- RESOURCE --> LangSmithUserGroupGrant
    LangSmithOrganization -- RESOURCE --> LangSmithWorkspace
    LangSmithProject -- TAGGED --> LangSmithResourceTag
    LangSmithRole -- GRANTS --> LangSmithPermission
    LangSmithSSOProvider -- DEFAULT_ROLE --> LangSmithRole
    LangSmithSSOProvider -- PROVISIONS_INTO --> LangSmithWorkspace
    LangSmithServiceAccount -- DEFAULT_WORKSPACE --> LangSmithWorkspace
    LangSmithUser -- HAS_MEMBERSHIP --> LangSmithOrgMembership
    LangSmithUser -- HAS_MEMBERSHIP --> LangSmithWorkspaceMembership
    LangSmithUser -- MEMBER_OF --> LangSmithUserGroup
    LangSmithUser -- MEMBER_OF --> LangSmithWorkspace
    LangSmithUserGroup -- EXTENDS --> LangSmithUserGroup
    LangSmithUserGroup -- HAS_GRANT --> LangSmithUserGroupGrant
    LangSmithUserGroup -- IN_WORKSPACE --> LangSmithWorkspace
    LangSmithUserGroupGrant -- HAS_ROLE --> LangSmithRole
    LangSmithUserGroupGrant -- IN_WORKSPACE --> LangSmithWorkspace
    LangSmithWorkspace -- CONTAINS --> LangSmithApiKey
    LangSmithWorkspace -- RESOURCE --> LangSmithAgent
    LangSmithWorkspace -- RESOURCE --> LangSmithAgentCredential
    LangSmithWorkspace -- RESOURCE --> LangSmithApiKey
    LangSmithWorkspace -- RESOURCE --> LangSmithBulkExportDestination
    LangSmithWorkspace -- RESOURCE --> LangSmithDeployment
    LangSmithWorkspace -- RESOURCE --> LangSmithMcpServer
    LangSmithWorkspace -- RESOURCE --> LangSmithProject
    LangSmithWorkspace -- RESOURCE --> LangSmithPublicShare
    LangSmithWorkspace -- RESOURCE --> LangSmithResourceTag
    LangSmithWorkspace -- RESOURCE --> LangSmithSecret
    LangSmithWorkspace -- RESOURCE --> LangSmithWebhook
    LangSmithWorkspace -- RESOURCE --> LangSmithWorkspaceMembership
    LangSmithWorkspaceMembership -- HAS_ROLE --> LangSmithRole
```

### LangSmithAccessPolicy

An attribute-based access control policy. Policies attach to roles and user groups
and restrict or extend which tagged resources their permissions apply to.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Access policy UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| condition_summary |  | Flattened, human-readable rendering of the policy's attribute-based condition groups, for example '(runs:read on project: resource_tag_key:env equals prod)'. |
| condition_tag_keys |  | Resource tag keys the policy's conditions match on. Match them against LangSmithResourceTag.key to find the tagged resources a policy can apply to. |
| description |  | Human-readable description of the policy. |
| effect |  | Whether the policy allows or denies the matched resources. |
| expires_at |  | Timestamp when the policy stops applying, or null if it does not expire. |
| name | Yes | Access policy name. |
| permissions |  | Permissions the policy allows or denies, for example runs:read. |
| resource_types |  | Resource types the policy applies to, for example project. |

#### Relationships

- `(:LangSmithAccessPolicy)-[:ATTACHED_TO]->(:LangSmithRole)`: An access policy narrows the resources a role applies to.

- `(:LangSmithAccessPolicy)-[:ATTACHED_TO]->(:LangSmithUserGroup)`: An access policy applies to a user group's members.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | all_workspaces | True if the policy applies in every workspace that the user group can access. |
    | workspace_ids | Workspaces that the policy is limited to, when it's attached for specific workspaces only. |

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithAccessPolicy)`: Links an organization to one of its access policies.

### LangSmithAgent

An agent registered in LangSmith that can hold OAuth credentials.

Cartography reads agents from the control plane's agent registry. Deployments that
declare an agent block, and credential records that name an agent, top up the
inventory.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <organization_id>\|<workspace_id>\|<agent_id>. Users choose agent IDs per workspace, so one ID, such as default, names a different agent in each workspace and organization that uses it. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| agent_id | Yes | The user-assigned LangSmith agent ID, as used by the agent-auth API. |
| agent_type |  | Agent type, for example CUSTOM or CODING. |
| created_at |  | Timestamp when the agent was created. |
| environments |  | Environments the agent has, for example production and staging. |
| name |  | Agent name. |
| source_type |  | Where the agent runs: LSD (LangSmith Deployment), MDA (managed deep agent), FLEET, or EXTERNAL. |

#### Relationships

- `(:LangSmithAgent)-[:HAS_CREDENTIAL]->(:LangSmithAgentCredential)`: The agent that can use this credential.

- `(:LangSmithAgent)-[:OWNED_BY]->(:LangSmithUser)`: An agent is owned by the user that registered it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithAgent)`: Links a workspace to an agent registered in it.

- `(:LangSmithDeployment)-[:RUNS]->(:LangSmithAgent)`: Links an agent to the deployment serving it.

Set from the deployment's agent block when LangSmith reports one. Otherwise, the
deployment and one of the agent's environments trace into the same project.

One-to-many: an agent has one deployment per environment.

### LangSmithAgentCredential

A third-party OAuth token a LangSmith agent holds on a human's behalf, letting the
agent call that provider's API as them.

Cartography ingests only metadata. oauth_token_id is an opaque reference, and
Cartography never requests or receives an access token, refresh token, or client secret.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Agent connection UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the connection was authorized. |
| expires_at |  | Timestamp when the stored token expires, or null if it does not expire. |
| oauth_token_id |  | Identifier of the stored token record. This is an opaque reference only; no access or refresh token material is ingested. |
| provider_account_label |  | Label identifying which upstream account the token belongs to. |
| scopes |  | OAuth scopes the stored token was granted. |
| status |  | Whether the connection can be used, for example active. |

#### Relationships

- `(:LangSmithAgentCredential)-[:FOR_PROVIDER]->(:LangSmithOAuthProvider)`: The third-party provider this credential authenticates against.

Matched on the provider's UUID, resolved during transform, rather than on its
provider_id slug. The slug is operator-chosen, so two organizations can both define
one called github-prod, and relationship matching carries no implicit organization
constraint.

- `(:LangSmithAgent)-[:HAS_CREDENTIAL]->(:LangSmithAgentCredential)`: The agent that can use this credential.

- `(:LangSmithAgentCredential)-[:ON_BEHALF_OF]->(:LangSmithUser)`: The human whose third-party account the agent can act as. This is the edge that answers
which agents hold which user's OAuth tokens.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithAgentCredential)`: Links a workspace to an agent credential held within it.

### LangSmithApiKey

This node label is loaded by more than one sync path:

- A credential the organization's SCIM token listing reports.
- A credential the organization's personal access token listing reports.
- A credential the organization's service-key listing reports.
- A credential the organization's tracing key listing reports.
- An API key listed by a workspace.

It shares the LangSmithApiKey label with organization credentials but belongs to its
workspace, so a workspace the token can't read keeps its keys without holding back
cleanup in the workspaces it can.
- An organization credential: a personal access token, a service key, a SCIM token, or a
tracing key.
Cartography stores only the non-secret short prefix.

> **Ontology Mapping**: This node uses the ontology label [`APIKey`](#ontology-apikey).

> **Additional Labels**: Some schema variants may also use `LangSmithPersonalAccessToken`, `LangSmithScimToken`, `LangSmithServiceKey`, `LangSmithTracingKey`.

> **Additional Label Definitions**:
>
> - `LangSmithPersonalAccessToken`: A LangSmith credential the organization's personal access token listing reports.
> - `LangSmithScimToken`: A LangSmith credential the organization's SCIM token listing reports.
> - `LangSmithServiceKey`: A LangSmith credential the organization's service-key listing reports.
> - `LangSmithTracingKey`: A LangSmith credential the organization's tracing key listing reports.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | API key UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_scope |  | Whether the key is scoped to an organization or a workspace. |
| created_at |  | Timestamp when the key was created. |
| default_workspace_name |  | Name of the workspace this key targets when no workspace header is sent. |
| expires_at |  | Timestamp when the key expires, or null if the key never expires. |
| is_tracing_key |  | Whether LangSmith reports the key as a tracing key. Null for a listing that doesn't report it. |
| key_type | Yes | Credential type from the key's prefix: pat (lsv2_pt), service_key (lsv2_sk), tracing_key (lsv2_tr), scim_token (lsv2_sc), or legacy_key (ls__, no longer accepted). A workspace-listed key with an unrecognized prefix is workspace_key. |
| last_used_at |  | Timestamp when the key was last used to authenticate. |
| name |  | User-supplied description of the key. |
| read_only |  | Deprecated LangSmith flag retained on the API response. |
| revoked_at |  | Timestamp when the key was revoked, or null if the key is still live. |
| short_key |  | Truncated, non-secret prefix of the key, used to identify it in the UI. The full key value is never ingested. |
| workspace_names |  | Names of the workspaces this key can reach. |
| *_ont_created_at* | Yes | Normalized field sourced from `created_at`. |
| *_ont_expires_at* | Yes | Normalized field sourced from `expires_at`. |
| *_ont_last_used_at* | Yes | Normalized field sourced from `last_used_at`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithApiKey)-[:ASSUMES]->(:LangSmithRole)`: An API key acts with the permissions of the roles it is bound to.

- `(:LangSmithWorkspace)-[:CONTAINS]->(:LangSmithApiKey)`: A workspace-scoped API key belongs to a workspace.

- `(:LangSmithApiKey)-[:OWNED_BY]->(:LangSmithUser)`: An API key is owned by the user account that created it.

- `(:User)-[:OWNS]->(:LangSmithApiKey)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithApiKey)`: Links an organization to an API key issued within it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithApiKey)`: A workspace API key belongs to the workspace that lists it.

- `(:LangSmithApiKey)-[:SCOPED_TO]->(:LangSmithWorkspace)`: A key can act in the workspaces it is scoped to.

### LangSmithBulkExportDestination

Object storage that LangSmith bulk-exports a workspace's traces to.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Destination UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| aws_role_arn |  | IAM role LangSmith assumes to write exports, when one is configured. |
| bucket_name | Yes | Bucket that receives exports. |
| created_at |  | Timestamp when the destination was created. |
| credential_fields |  | Names of the static credentials stored for the destination, for example access_key_id. Values are never ingested. |
| destination_type |  | Storage type, for example s3. |
| endpoint_url |  | S3-compatible endpoint, when one is configured. Usually empty for Amazon S3. |
| gcp_service_account_email |  | Google Cloud service account LangSmith impersonates to write exports, when one is configured. |
| gcp_workload_identity_provider |  | Google Cloud workload identity provider LangSmith authenticates through, when one is configured. |
| name |  | Destination display name. |
| prefix |  | Key prefix for exports. |
| region |  | Bucket region. |

#### Relationships

- `(:LangSmithBulkExportDestination)-[:ASSUMES_ROLE]->(:AWSPrincipal)`: LangSmith assumes this IAM role to write a destination's exports.

- `(:LangSmithBulkExportDestination)-[:EXPORTS_TO]->(:AWSS3Bucket)`: Links a destination on Amazon S3 to the bucket it writes traces to.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithBulkExportDestination)`: Links a bulk export destination to the workspace it belongs to.

### LangSmithDataPlane

A self-hosted or bring-your-own-cloud data plane serving LangSmith workspaces.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Data plane UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the data plane was registered. |
| name | Yes | Data plane name. |
| status |  | Data plane status. |
| url |  | URL of the data plane's API. |

#### Relationships

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithDataPlane)`: Links an organization to a data plane registered to it.

### LangSmithDeployment

A LangGraph Platform deployment serving an agent.

The workspace is the sub-resource, so Cartography cleans these up one workspace at a
time, and only in workspaces it read in full. A workspace it can't read keeps its
existing nodes, and a workspace that is deleted takes them with it.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Deployment UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| build_on_push |  | Whether a push to the repository redeploys automatically. |
| created_at |  | Timestamp when the deployment was created. |
| custom_url |  | Custom URL configured for the deployment, rather than one LangSmith assigns. |
| display_name |  | Human-readable deployment name. |
| image_version |  | Image version currently deployed. |
| is_managed_deep_agent |  | True if this is a Managed Deep Agent deployment. |
| is_preview |  | True if this is a preview-build deployment. |
| listener_id |  | Self-hosted or hybrid listener that runs the deployment, if any. |
| name | Yes | Deployment name. |
| repo_url |  | Git repository the deployment builds from. Any embedded credential is removed. |
| route_through_gateway |  | True if OpenAI and Anthropic model calls are routed through the LangSmith LLM gateway. |
| secret_names |  | Names of the environment secrets configured on the deployment. Secret values are discarded during transform and are never written to the graph. |
| secret_reference_names |  | Names of the Kubernetes Secret references configured on the deployment. |
| shareable |  | True if the deployment can be shared with LangSmith users outside the organization. |
| source |  | Where the deployment image comes from, for example github or external_docker. |
| status |  | Deployment status. |
| tracer_session_id | Yes | UUID of the LangSmith tracing project the deployment writes runs to. |
| updated_at |  | Timestamp when the deployment was last updated. |
| url |  | Serving URL of the deployment, once provisioned. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithDeployment)`: Links a deployment to the workspace that owns it.

- `(:LangSmithDeployment)-[:RUNS]->(:LangSmithAgent)`: Links an agent to the deployment serving it.

Set from the deployment's agent block when LangSmith reports one. Otherwise, the
deployment and one of the agent's environments trace into the same project.

One-to-many: an agent has one deployment per environment.

- `(:LangSmithDeployment)-[:TAGGED]->(:LangSmithResourceTag)`: A resource tag applied to the deployment. Access policies for the deployment
resource type match on these tags.

- `(:LangSmithDeployment)-[:TRACES_TO]->(:LangSmithProject)`: Links a deployment to the tracing project it writes runs to. Access policies on the
project decide who can read the deployment's traces.

### LangSmithMcpServer

An MCP server a LangSmith workspace exposes to its agents.

The workspace is the sub-resource, so Cartography cleans these up one workspace at a
time, and only in workspaces it read in full. A workspace it can't read keeps its
existing nodes, and a workspace that is deleted takes them with it.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | MCP server or gateway UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| auth_type |  | How callers authenticate to this MCP server, for example oauth or none. |
| created_at |  | Timestamp when the MCP server was registered. |
| description |  | Human-readable description of the MCP server. |
| name | Yes | MCP server name. |
| slug |  | MCP server slug. |
| status |  | MCP server status. |
| tool_names |  | Names of the tools this MCP server exposes, where the API reports them. |
| updated_at |  | Timestamp when the MCP server was last updated. |
| url |  | URL the MCP server is served from. |
| vendor |  | MCP vendor fronting this server, when it is a vendor-managed gateway. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithMcpServer)`: Links an MCP server to the workspace that exposes it.

### LangSmithOAuthClient

A third-party application registered to call the LangSmith API through OAuth. This is
LangSmith acting as the authorization server, the reverse direction from
LangSmithOAuthProvider.

> **Ontology Mapping**: This node uses the ontology label [`ThirdPartyApp`](#ontology-thirdpartyapp).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | OAuth client ID issued by LangSmith. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| allowed_scopes |  | LangSmith scopes this client is permitted to request. |
| client_type |  | Client type, for example public or confidential. |
| client_uri |  | Home page URI of the client application. |
| created_at |  | Timestamp when the client was registered. |
| disabled |  | True if the client has been disabled. |
| grant_types |  | OAuth grant types this client may use. |
| logo_uri |  | Logo URI of the client application. |
| name | Yes | Display name of the OAuth client. |
| policy_uri |  | Privacy policy URI of the client application. |
| redirect_uris |  | Redirect URIs registered for this client. |
| tos_uri |  | Terms of service URI of the client application. |
| updated_at |  | Timestamp when the client was last updated. |
| *_ont_client_id* | Yes | Normalized field sourced from `id`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:AUTHORIZED]->(:LangSmithOAuthClient)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOAuthClient)`: Links an organization to an OAuth client registered against it.

### LangSmithOAuthProvider

A third-party OAuth provider that LangSmith agents can obtain tokens from on a user's
behalf, such as GitHub, Google or an MCP server.

> **Ontology Mapping**: This node uses the ontology label [`ThirdPartyApp`](#ontology-thirdpartyapp).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | OAuth provider record UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| allowed_redirect_uris |  | Redirect URIs accepted when completing the OAuth flow. |
| auth_url |  | Upstream authorization endpoint. |
| client_id |  | OAuth client ID registered with the upstream provider. The client secret is never returned by the API and is not ingested. |
| created_at |  | Timestamp when the provider was registered. |
| is_dynamic_client |  | True if the OAuth client was registered dynamically rather than configured. |
| is_platform_provider |  | True if this is a LangChain-managed provider rather than one the organization configured. |
| mcp_server_url |  | URL of the MCP server this provider fronts, when the provider is MCP-backed. |
| name |  | Display name of the OAuth provider. |
| provider_id | Yes | Operator-chosen provider slug, for example github-prod. |
| provider_type |  | Provider category, for example oauth2 or mcp. |
| token_endpoint_auth_method |  | How LangSmith authenticates to the token endpoint. |
| token_url |  | Upstream token endpoint. |
| updated_at |  | Timestamp when the provider was last updated. |
| uses_pkce |  | True if the provider uses PKCE. |
| *_ont_client_id* | Yes | Normalized field sourced from `client_id`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:AUTHORIZED]->(:LangSmithOAuthProvider)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:LangSmithAgentCredential)-[:FOR_PROVIDER]->(:LangSmithOAuthProvider)`: The third-party provider this credential authenticates against.

Matched on the provider's UUID, resolved during transform, rather than on its
provider_id slug. The slug is operator-chosen, so two organizations can both define
one called github-prod, and relationship matching carries no implicit organization
constraint.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOAuthProvider)`: Links an organization to an OAuth provider configured within it.

### LangSmithOrganization

A LangSmith organization: the top-level tenant that owns workspaces, users and roles.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | LangSmith organization UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| disabled |  | True if the organization is disabled. |
| invites_enabled |  | True if members may be invited to the organization. |
| ip_allowlist_enabled |  | True if an IP allowlist is enforced for this organization. |
| is_personal |  | True if this is a personal organization rather than a shared one. |
| jit_provisioning_enabled |  | True if SSO just-in-time user provisioning is enabled. |
| max_api_key_expiry_days |  | Maximum lifetime in days allowed for an API key, or null for unlimited. |
| max_pat_expiry_days |  | Maximum lifetime in days allowed for a personal access token, or null for unlimited. |
| max_service_key_expiry_days |  | Maximum lifetime in days allowed for a service key, or null for unlimited. |
| max_tracing_key_expiry_days |  | Maximum lifetime in days allowed for a tracing key, or null for unlimited. |
| name |  | Organization display name. |
| pat_creation_disabled |  | True if members are blocked from creating personal access tokens. |
| public_sharing_disabled |  | True if publicly sharing runs, prompts and datasets is blocked. |
| security_contact |  | Email address listed as the organization's security contact. |
| sso_login_slug |  | Vanity slug used for the SSO login URL. |
| sso_only |  | True if members may only authenticate through SSO. |
| tier |  | Payment plan tier the organization is on. |
| workspace_admin_can_invite_to_org |  | True if workspace admins may invite users to the whole organization. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithAccessPolicy)`: Links an organization to one of its access policies.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithApiKey)`: Links an organization to an API key issued within it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithDataPlane)`: Links an organization to a data plane registered to it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOAuthClient)`: Links an organization to an OAuth client registered against it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOAuthProvider)`: Links an organization to an OAuth provider configured within it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOrgMembership)`: Links an organization to one of its memberships.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithPermission)`: Links an organization to a permission available within it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithProject)`: Links an organization to a tracing project in one of its workspaces.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithRole)`: Links an organization to a role available within it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithSSOProvider)`: Links an organization to its configured SSO provider.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithServiceAccount)`: Links an organization to one of its service accounts.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithUserGroup)`: Links an organization to one of its user groups.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithUserGroupGrant)`: Links an organization to a user group's grant into one of its workspaces.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithWorkspace)`: Links an organization to a workspace it owns.

### LangSmithOrgMembership

A user's membership in a single organization, together with the role they hold there.

Modeled as a node so that organization-specific state stays organization-specific: a
user can belong to several organizations, and each has its own view of whether that
identity is disabled, what role it holds and how it was provisioned.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <organization_id>\|<ls_user_id>. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the user joined the organization. |
| email |  | Email address of the member, denormalized for convenience. |
| identity_id |  | UUID of the organization-scoped identity row backing this membership. This is a membership identifier, not a user identifier. |
| is_disabled |  | True if this organization identity is deactivated. Deactivated identities cannot authenticate, and their personal access tokens are rejected. This is per-organization state, which is why it is not on the user node. |
| is_pending |  | True if this is an outstanding invitation rather than an accepted membership. |
| login_methods |  | Auth providers linked to this identity, for example email, oidc or saml. |
| ls_user_id | Yes | Stable LangSmith user ID of the member. |
| provisioning_methods |  | How the identity's login methods were provisioned, for example scim or saml:jit. |
| role_name |  | Display name of the organization role held. |

#### Relationships

- `(:LangSmithUser)-[:HAS_MEMBERSHIP]->(:LangSmithOrgMembership)`: Links a user to their membership of one organization.

- `(:LangSmithOrgMembership)-[:HAS_ROLE]->(:LangSmithRole)`: Links a membership to the organization role it confers.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithOrgMembership)`: Links an organization to one of its memberships.

### LangSmithPermission

A single LangSmith permission string that roles may grant.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <organization_id>\|<permission string>. Permission strings repeat across organizations, and each organization's cleanup must only ever touch its own nodes. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_scope |  | Whether the permission applies at organization or workspace scope. |
| name | Yes | Permission string, for example organization:manage or deployments:read. |

#### Relationships

- `(:LangSmithRole)-[:GRANTS]->(:LangSmithPermission)`: A role grants a permission.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithPermission)`: Links an organization to a permission available within it.

### LangSmithProject

A tracing project. Attribute-based access policies restrict who can read the traces
it holds. Cartography doesn't ingest experiments.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Tracing project UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| description |  | Human-readable description of the project. |
| name | Yes | Tracing project name. |
| start_time |  | When the project was created. |
| trace_tier |  | Retention tier that LangSmith stores the project's new traces in. |
| workspace_id |  | UUID of the workspace the project belongs to. |

#### Relationships

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithProject)`: Links an organization to a tracing project in one of its workspaces.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithProject)`: Links a tracing project to the workspace it belongs to.

- `(:LangSmithProject)-[:TAGGED]->(:LangSmithResourceTag)`: A resource tag applied to the project. Access policies for the project
resource type match on these tags.

- `(:LangSmithDeployment)-[:TRACES_TO]->(:LangSmithProject)`: Links a deployment to the tracing project it writes runs to. Access policies on the
project decide who can read the deployment's traces.

### LangSmithPublicShare

A run, dataset, thread, or repo shared publicly, so that anyone can read it without a
LangSmith account. A shared dataset also exposes its experiments and runs.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <share_type>\|<entity_id>, or thread\|<project_id>\|<thread_id> for a thread. The share token, which is the public URL's credential, is never ingested. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the entity was shared. For a repo, when it was created: LangSmith doesn't report when a repo became public. |
| entity_id |  | ID of the shared run, dataset, thread, or repo. |
| entity_name |  | Name of the shared entity, when LangSmith has one. |
| project_id |  | UUID of the tracing project a shared run or thread is in. |
| project_name |  | Name of the tracing project a shared run or thread is in. |
| repo_type |  | For a public repo, what it holds: prompt, file, agent, or skill. |
| share_type | Yes | What is exposed: run, dataset, thread, or repo. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithPublicShare)`: Links a public share to the workspace it belongs to.

### LangSmithResourceTag

A workspace resource tag. Tags are the attributes that attribute-based access policies
match on.

Tracing projects and deployments link to the tags applied to them with
TAGGED edges. Taggings on other resource types, such as datasets and prompts, are not
ingested.

The workspace is the sub-resource, so Cartography cleans these up one workspace at a
time, and only in workspaces it read in full. A workspace it can't read keeps its
existing nodes, and a workspace that is deleted takes them with it.

> **Ontology Mapping**: This node uses the ontology label [`Tag`](#ontology-tag).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Tag value UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| key | Yes | Tag key name. |
| key_id |  | UUID of the tag key this value belongs to. |
| value |  | Tag value. |
| workspace_id |  | UUID of the workspace the tag is defined in. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithResourceTag)`: Links a resource tag to the workspace it is defined in.

- `(:LangSmithDeployment)-[:TAGGED]->(:LangSmithResourceTag)`: A resource tag applied to the deployment. Access policies for the deployment
resource type match on these tags.

- `(:LangSmithProject)-[:TAGGED]->(:LangSmithResourceTag)`: A resource tag applied to the project. Access policies for the project
resource type match on these tags.

### LangSmithRole

A LangSmith RBAC role, either a built-in system role or an organization's custom role.

> **Ontology Mapping**: This node uses the ontology label [`PermissionRole`](#ontology-permissionrole).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <organization_id>\|<role UUID>. Built-in roles keep the same UUID in every organization. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_scope |  | Whether the role applies at organization or workspace scope. |
| description |  | Human-readable description of the role. |
| is_custom |  | True if this is a user-defined role rather than a LangSmith built-in. Derived from the presence of an owning organization_id. |
| is_restricted |  | True if the organization has applied a restriction to this role. |
| name | Yes | Role display name. Prefer this over system_name: every custom role is stored with the system name CUSTOM, so only the display name distinguishes them. |
| role_id | Yes | LangSmith role UUID. |
| role_type |  | builtin for a LangSmith system role, custom for an organization-defined one. |
| system_name |  | Internal role name, for example ORGANIZATION_ADMIN or WORKSPACE_VIEWER. Always CUSTOM for user-defined roles. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_scope* | Yes | Normalized field sourced from `access_scope`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Normalized field sourced from `role_type`. |

#### Relationships

- `(:LangSmithApiKey)-[:ASSUMES]->(:LangSmithRole)`: An API key acts with the permissions of the roles it is bound to.

- `(:LangSmithAccessPolicy)-[:ATTACHED_TO]->(:LangSmithRole)`: An access policy narrows the resources a role applies to.

- `(:LangSmithSSOProvider)-[:DEFAULT_ROLE]->(:LangSmithRole)`: The workspace role granted to users provisioned through this provider.

- `(:LangSmithRole)-[:GRANTS]->(:LangSmithPermission)`: A role grants a permission.

- `(:LangSmithOrgMembership)-[:HAS_ROLE]->(:LangSmithRole)`: Links a membership to the organization role it confers.

- `(:LangSmithUserGroupGrant)-[:HAS_ROLE]->(:LangSmithRole)`: Links a grant to the role it gives the user group's members in the workspace.

- `(:LangSmithWorkspaceMembership)-[:HAS_ROLE]->(:LangSmithRole)`: Links a membership to the role it confers in that workspace.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithRole)`: Links an organization to a role available within it.

### LangSmithSecret

A workspace secret. Cartography ingests only the key name and never calls LangSmith's
encrypted-secrets endpoint.

The workspace is the sub-resource, so Cartography cleans these up one workspace at a
time, and only in workspaces it read in full. A workspace it can't read keeps its
existing nodes, and a workspace that is deleted takes them with it.

> **Ontology Mapping**: This node uses the ontology label [`Secret`](#ontology-secret).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <workspace_id>\|<key>. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name | Yes | Secret key name. The secret value is never ingested. |
| workspace_id |  | UUID of the workspace holding the secret. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithSecret)`: Links a secret to the workspace that holds it.

### LangSmithServiceAccount

A LangSmith service account: a non-human principal that can hold service keys.

> **Ontology Mapping**: This node uses the ontology label [`ServiceAccount`](#ontology-serviceaccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Service account UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the service account was created. |
| name | Yes | Service account name. |
| updated_at |  | Timestamp when the service account was last updated. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithServiceAccount)-[:DEFAULT_WORKSPACE]->(:LangSmithWorkspace)`: Links a service account to the workspace it defaults to.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithServiceAccount)`: Links an organization to one of its service accounts.

### LangSmithSSOProvider

An SSO identity provider configured for a LangSmith organization.

> **Ontology Mapping**: This node uses the ontology label [`IdentityProvider`](#ontology-identityprovider).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | SSO settings UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| attribute_mapping_load_error |  | Error reported while loading the provider's attribute mapping, if any. |
| has_metadata_xml |  | True if SSO metadata was supplied inline as XML rather than by URL. The XML itself is not ingested. |
| metadata_url |  | URL of the provider's SAML or OIDC metadata document. |
| name | Yes | Identifier of the upstream SSO provider. |
| sso_groups_claim_field |  | Name of the assertion claim carrying the user's groups. |
| sso_groups_enabled |  | True if group claims from the provider are consumed. |
| sso_groups_required |  | True if a user must carry a matching group claim in order to log in. |
| sso_groups_role_sync_enabled |  | True if workspace roles are synchronized from provider group claims. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithSSOProvider)-[:DEFAULT_ROLE]->(:LangSmithRole)`: The workspace role granted to users provisioned through this provider.

- `(:LangSmithSSOProvider)-[:PROVISIONS_INTO]->(:LangSmithWorkspace)`: A workspace that just-in-time provisioned users are placed into by default.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithSSOProvider)`: Links an organization to its configured SSO provider.

### LangSmithUser

A LangSmith user account, keyed on the stable ls_user_id.

A user can belong to several organizations, so this node deliberately carries only
identity that is true of the person everywhere. Everything organization-specific, such as
whether the identity is disabled, which organization role it holds, and how it was
provisioned, lives on LangSmithOrgMembership, because storing it here would mean one
organization's sync overwriting another's view of the same human.

For the same reason the node has no sub-resource relationship: it is not owned by any
single organization, and cleanup never deletes it, so one organization's sync cannot
destroy an identity another organization still references. Its relationships are all
owned by organization-scoped schemas (memberships, keys, credentials) or by the
organization-scoped MEMBER_OF matchlink, and cleanup prunes them with their owner.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable LangSmith user ID. Used instead of the user_id field, which mirrors the first linked auth provider subject and is not stable across login methods. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| avatar_url |  | URL of the user's avatar image. |
| display_name |  | User display name. |
| email | Yes | User email address. |
| ls_user_id |  | Stable LangSmith user ID. |
| name |  | User full name. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_fullname* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:HAS_ACCOUNT]->(:LangSmithUser)`: generated by analysis job `Ontology - UserAccount HAS_ACCOUNT User linking by normalized email`.

- `(:LangSmithUser)-[:HAS_MEMBERSHIP]->(:LangSmithOrgMembership)`: Links a user to their membership of one organization.

- `(:LangSmithUser)-[:HAS_MEMBERSHIP]->(:LangSmithWorkspaceMembership)`: Links a user to one of their workspace memberships.

- `(:LangSmithUser)-[:MEMBER_OF]->(:LangSmithUserGroup)`: Links a user to a user group they belong to.

- `(:LangSmithUser)-[:MEMBER_OF]->(:LangSmithWorkspace)`: A user is a member of a workspace. The role held there is on the membership node.

- `(:LangSmithAgentCredential)-[:ON_BEHALF_OF]->(:LangSmithUser)`: The human whose third-party account the agent can act as. This is the edge that answers
which agents hold which user's OAuth tokens.

- `(:LangSmithAgent)-[:OWNED_BY]->(:LangSmithUser)`: An agent is owned by the user that registered it.

- `(:LangSmithApiKey)-[:OWNED_BY]->(:LangSmithUser)`: An API key is owned by the user account that created it.

### LangSmithUserGroup

A user group: a set of organization members that gets a role in each workspace it
is granted into, and the access policies attached to it.

A user's permissions in a workspace combine their own role with the role of each user
group they belong to, and a deny policy from any of them blocks access. A user group
grants its role only to members who also belong to the workspace.

Granting an organization-wide user group into a workspace creates a workspace-scoped
user group there, which EXTENDS the organization-wide one. A workspace admin can add
workspace-only members and policies to it.

> **Ontology Mapping**: This node uses the ontology label [`UserGroup`](#ontology-usergroup).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | User group UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | When the user group was created. |
| description |  | Human-readable description of the user group. |
| idp_group_name | Yes | Name of the identity provider group, from SCIM or SSO group sync, that the user group is linked to. |
| idp_sync_enabled |  | True if LangSmith sets the user group's members from its identity provider group. |
| name | Yes | User group name. |
| parent_user_group_id |  | UUID of the organization-wide user group that a workspace-scoped user group extends. Empty for an organization-wide user group. |
| updated_at |  | When the user group was last updated. |
| workspace_id |  | UUID of the workspace that a workspace-scoped user group belongs to. Empty for an organization-wide user group. |
| *_ont_description* |  | Normalized field sourced from `description`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithAccessPolicy)-[:ATTACHED_TO]->(:LangSmithUserGroup)`: An access policy applies to a user group's members.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | all_workspaces | True if the policy applies in every workspace that the user group can access. |
    | workspace_ids | Workspaces that the policy is limited to, when it's attached for specific workspaces only. |

- `(:LangSmithUserGroup)-[:EXTENDS]->(:LangSmithUserGroup)`: A workspace-scoped user group extends an organization-wide user group in one
workspace. Its members get only its own access policies, not the parent's role.

- `(:LangSmithUserGroup)-[:HAS_GRANT]->(:LangSmithUserGroupGrant)`: Links a user group to its grant into one workspace.

- `(:LangSmithUserGroup)-[:IN_WORKSPACE]->(:LangSmithWorkspace)`: Links a workspace-scoped user group to the workspace it belongs to.

- `(:LangSmithUser)-[:MEMBER_OF]->(:LangSmithUserGroup)`: Links a user to a user group they belong to.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithUserGroup)`: Links an organization to one of its user groups.

### LangSmithUserGroupGrant

A user group's access to one workspace, together with the role its members get there.

Modeled as a node for the same reason as LangSmithWorkspaceMembership: the grant is a
(user group, workspace, role) triple, and roles can be organization-defined. Only
organization-wide user groups have grants. A workspace-scoped user group's access to
its workspace gives no permissions, and LangSmith doesn't list it.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <user_group_id>\|<workspace_id>. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | When the user group was granted into the workspace. |
| role_name |  | Display name of the role that the user group holds in the workspace. |
| updated_at |  | When the grant's role was last changed. |
| user_group_id |  | UUID of the user group. |
| workspace_id | Yes | UUID of the workspace. |

#### Relationships

- `(:LangSmithUserGroup)-[:HAS_GRANT]->(:LangSmithUserGroupGrant)`: Links a user group to its grant into one workspace.

- `(:LangSmithUserGroupGrant)-[:HAS_ROLE]->(:LangSmithRole)`: Links a grant to the role it gives the user group's members in the workspace.

- `(:LangSmithUserGroupGrant)-[:IN_WORKSPACE]->(:LangSmithWorkspace)`: Links a grant to the workspace it gives the user group's members a role in.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithUserGroupGrant)`: Links an organization to a user group's grant into one of its workspaces.

### LangSmithWebhook

An endpoint outside LangSmith that receives runs or prompt changes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | The prompt webhook UUID, or <rule_id>\|<index> for a webhook on an automation rule. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the webhook was created. |
| dataset_name |  | Dataset whose runs the rule sends. |
| enabled |  | Whether the webhook currently sends. |
| host | Yes | Host the webhook delivers to. The path, query, and headers are never ingested, because webhook URLs often embed a secret. |
| project_name |  | Tracing project whose runs the rule sends. |
| rule_name |  | Name of the automation rule that sends runs. |
| scheme |  | URL scheme, for example https. |
| source |  | What sends to the webhook: run_rule (an automation) or prompt. |

#### Relationships

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithWebhook)`: Links a webhook to the workspace it belongs to.

### LangSmithWorkspace

A LangSmith workspace, called a tenant in the API, scoping projects, datasets and deployments.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Workspace (tenant) UUID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the workspace was created. |
| data_plane_url |  | URL of the data plane serving this workspace, for self-hosted and BYOC deployments. |
| is_deleted |  | True if the workspace has been deleted. |
| is_personal |  | True if this is a user's personal workspace rather than a shared one. |
| name |  | Workspace display name. |
| tenant_handle |  | URL handle for the workspace. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:LangSmithWorkspace)-[:CONTAINS]->(:LangSmithApiKey)`: A workspace-scoped API key belongs to a workspace.

- `(:LangSmithServiceAccount)-[:DEFAULT_WORKSPACE]->(:LangSmithWorkspace)`: Links a service account to the workspace it defaults to.

- `(:LangSmithUserGroup)-[:IN_WORKSPACE]->(:LangSmithWorkspace)`: Links a workspace-scoped user group to the workspace it belongs to.

- `(:LangSmithUserGroupGrant)-[:IN_WORKSPACE]->(:LangSmithWorkspace)`: Links a grant to the workspace it gives the user group's members a role in.

- `(:LangSmithUser)-[:MEMBER_OF]->(:LangSmithWorkspace)`: A user is a member of a workspace. The role held there is on the membership node.

- `(:LangSmithSSOProvider)-[:PROVISIONS_INTO]->(:LangSmithWorkspace)`: A workspace that just-in-time provisioned users are placed into by default.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithAgent)`: Links a workspace to an agent registered in it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithAgentCredential)`: Links a workspace to an agent credential held within it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithApiKey)`: A workspace API key belongs to the workspace that lists it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithBulkExportDestination)`: Links a bulk export destination to the workspace it belongs to.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithDeployment)`: Links a deployment to the workspace that owns it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithMcpServer)`: Links an MCP server to the workspace that exposes it.

- `(:LangSmithOrganization)-[:RESOURCE]->(:LangSmithWorkspace)`: Links an organization to a workspace it owns.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithProject)`: Links a tracing project to the workspace it belongs to.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithPublicShare)`: Links a public share to the workspace it belongs to.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithResourceTag)`: Links a resource tag to the workspace it is defined in.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithSecret)`: Links a secret to the workspace that holds it.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithWebhook)`: Links a webhook to the workspace it belongs to.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithWorkspaceMembership)`: Links a workspace to a membership that grants access to it.

- `(:LangSmithApiKey)-[:SCOPED_TO]->(:LangSmithWorkspace)`: A key can act in the workspaces it is scoped to.

### LangSmithWorkspaceMembership

A user's membership in a single workspace, together with the role they hold there.

This is modeled as a node rather than a relationship because role assignment is a
(user, workspace, role) triple and LangSmith supports organization-defined custom roles,
so the role cannot be encoded in a fixed set of relationship labels.

The workspace is the sub-resource, so Cartography cleans these up one workspace at a
time, and only in workspaces it read in full. A workspace it can't read keeps its
existing nodes, and a workspace that is deleted takes them with it.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Synthetic identifier of the form <ls_user_id>\|<workspace_id>. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the membership was created. |
| email |  | Email address of the member, denormalized for convenience. |
| identity_id |  | UUID of the workspace-scoped identity row backing this membership. |
| is_disabled |  | True if the member's identity is deactivated. |
| is_pending |  | True if this is an outstanding workspace invitation rather than an accepted membership. |
| ls_user_id | Yes | Stable LangSmith user ID of the member. |
| role_name |  | Display name of the role held in this workspace. |
| workspace_id | Yes | UUID of the workspace. |

#### Relationships

- `(:LangSmithUser)-[:HAS_MEMBERSHIP]->(:LangSmithWorkspaceMembership)`: Links a user to one of their workspace memberships.

- `(:LangSmithWorkspaceMembership)-[:HAS_ROLE]->(:LangSmithRole)`: Links a membership to the role it confers in that workspace.

- `(:LangSmithWorkspace)-[:RESOURCE]->(:LangSmithWorkspaceMembership)`: Links a workspace to a membership that grants access to it.
