# Datadog coverage and sync safety

The Datadog module covers access governance: who and what can access the
organization, which roles and teams they hold, what those roles permit, which
credentials exist, and how its cloud integrations are configured. This page lists
what the module reads, how it protects existing graph data, and what it
doesn't cover.

## Collected data

| Node or relationship | Fields |
| --- | --- |
| `DatadogOrganization` | ID, name, public ID, API base URL |
| `DatadogUser` | Scoped graph ID, opaque Datadog user ID, status, disabled, created and modified times |
| `DatadogServiceAccount` | Scoped graph ID, Datadog service account ID, name, email, status, disabled, created and modified times |
| `DatadogRole` | Scoped graph ID, Datadog role ID, name, created and modified times, user count, permission names, inherited managed roles |
| `DatadogPermission` | Scoped graph ID, Datadog permission ID, name, display name, description, group, display type, restricted |
| `DatadogTeam` | Scoped graph ID, Datadog team ID, name, handle, user count, managed, open membership, how it was provisioned, created and modified times |
| `DatadogAuthNMapping` | Scoped graph ID, Datadog mapping ID, resource type, SAML attribute key and value, created and modified times |
| `DatadogAPIKey` | Scoped graph ID, Datadog key ID, name, category, Remote Configuration access, created, modified, and last used times |
| `DatadogApplicationKey` | Scoped graph ID, Datadog key ID, name, scopes, unscoped, created and last used times |
| `DatadogAccessToken` | Scoped graph ID, Datadog token ID, personal or service type, name, scopes, leaked, created, modified, expiry, and last used times |
| `DatadogAWSIntegration` | Scoped graph ID, Datadog integration ID, AWS account ID, partition, authentication type, IAM role name and ARN, or access key ID; configured extended collection, CSPM collection, and region include-all or allowlist |
| `DatadogGCPIntegration` | Scoped graph ID, Datadog integration ID, service account email, Cloud Security enabled; configured project and org/folder collection, configured Security Command Center findings collection, and accessible project IDs |
| `DatadogAzureIntegration` | Scoped graph ID, tenant ID, client ID, secretless authentication, Cloud Security enabled, configured resource collection |
| `HAS_ROLE`, `GRANTS` | Role memberships of users and service accounts, and the permissions each role grants |
| `MEMBER_OF`, `ADMIN_OF` | Team memberships of users and service accounts, and who administers each team |
| `HAS_SUBTEAM` | Direct parent-to-subteam link; not inherited membership or effective access |
| `ASSIGNS` | The role or team that a SAML mapping assigns |
| `OWNED_BY`, `CREATED` | The user or service account that owns an application key or access token, or created an API key |
| `ASSUMES_ROLE`, `USES_ACCESS_KEY`, `IN_ACCOUNT` | The AWS IAM role or access key that an AWS integration uses, and its AWS account |
| `IMPERSONATES` | The Google Cloud service account that a Google Cloud integration impersonates |
| `AUTHENTICATES_AS`, `IN_TENANT` | The tenant-local Entra service principal and Azure tenant that an Azure integration uses |

Transforms copy an explicit list of fields, so other attributes in Datadog's
responses never reach the graph. Cartography never requests related objects
with `include`, which would return user details. In particular, Cartography
doesn't collect:

- Personal details: a person's email address, name, handle, title, icon,
  verification state, MFA state, allowed login methods, and last sign-in.
  People are identified only by their opaque Datadog user ID, so
  `DatadogUser` nodes don't carry the `UserAccount` ontology label and aren't
  linked to canonical `User` nodes.
- Secrets: API keys, application keys, and access tokens themselves, their
  last four characters, the public portion of access tokens, AWS external
  IDs, and Azure client secrets.
- Logs or any other telemetry.

Cloud integration relationships connect to nodes that other modules create.
They appear only when the AWS, GCP, or Microsoft module has synced the
target role, access key, service account, or tenant. For Azure, `AUTHENTICATES_AS` requires exactly one
service principal with the configured client ID under the configured tenant.
An app registration or a principal in a different tenant does not qualify.

Cloud collection fields report **configuration**, not verified collection,
permissions, or coverage. An absent flag or list is unknown, not `false` or
an empty list. Explicit `false` and `[]` are preserved. In particular, GCP
accessible project IDs indicate API-reported visibility, not that Datadog is
collecting resources or findings from those projects.

## Sync safety

Cartography reads and transforms every source before writing or cleaning up
the organization. A denied or failed required read, including a request
timeout, leaves that organization's existing nodes and relationships intact.
This is a guarantee about provider reads, not a rollback of graph writes.

- **Required and optional sources**: Users, service accounts, roles, and
  permissions are required. Teams, team hierarchy, SAML mappings, credential metadata, and
  cloud integrations are optional. When an optional read returns `403` or
  `404`, Cartography skips that source's writes and cleanup, so its existing
  nodes and relationships are not pruned by that source. Deleting a team
  after a successful teams read still removes its incident edges. Any other failure of an optional
  read stops the whole organization's sync before any write. Access tokens
  sync only after application keys read successfully, which confirms that
  the token listing covers the whole organization.
- **Listings**: Cartography reads up to 100 items per request, and every page
  must carry a `data` list. If Datadog reports a total, it must stay
  consistent across pages and match the item count. Without a total, a short
  page ends the listing. A page without a `data` list, duplicate IDs,
  inconsistent totals, or exceeding the page limit cause the listing to be
  retried and then rejected if the problem persists. Each team's
  membership listing follows the same rules. Hierarchy uses the unfiltered
  paginated list and requires a stable `meta.page.total` and both endpoints
  of every link in the current team listing. A denied hierarchy read does
  not trigger hierarchy cleanup. The cloud lists are documented as
  unpaginated; Cartography rejects unexpected list envelopes or duplicate
  integration IDs before writing.
- **Non-empty listings**: Cartography assumes a configured organization has at
  least one role and at least one identity. An empty roles or users response
  raises `DatadogIncompleteListError` instead of deleting all roles or identities.
  An empty optional listing is valid: an organization can have no teams,
  mappings, keys, or cloud integrations, so a successful empty read removes
  that source's nodes.
- **Permissions**: Datadog documents [List permissions](https://docs.datadoghq.com/api/latest/roles/list-permissions/)
  as a single, unpaginated `data` array. Its only query option is `include_scopes`,
  which Cartography leaves at the default `false` to request role-assignable
  permissions only. A response without a `data` list, or with an empty one,
  raises `DatadogIncompleteListError` and stops the sync before any write, so a
  malformed catalog never prunes permissions or `GRANTS` relationships. A role
  keeps the ID of a permission that the catalog doesn't list, without a
  `GRANTS` relationship.
- **Organization scope**: Every node except the organization uses a graph ID of
  the form `<org_id>/<provider_id>` and stores the original ID separately as
  `provider_id`. Relationship matching and cleanup stay within the organization.
- **Read-only client**: The HTTP session refuses every method except `GET`.

## Coverage gaps

The module doesn't read these Datadog access controls:

| Resource | Endpoint | Why it matters |
| --- | --- | --- |
| Restriction policies | `GET /api/v2/restriction_policy/{resource_id}` | Per-resource access grants on dashboards, monitors, and other objects. There's no list endpoint, so each resource must be read separately. |
| Organization login settings | `GET /api/v1/org/{public_id}` | SAML enabled/strict, IdP-initiated login, and JIT default role remain pending. The v1 endpoint does not document a minimum read scope or a JIT default-role field; the v2 SAML configuration reads require write-capable `org_management`. Existing AuthN mappings do not prove SAML enforcement. |
| IP allowlist | `GET /api/v2/ip_allowlist` | Network restrictions on API and UI access. It requires `org_management`, which is too broad for a read-only connector. |
| Org connections | `GET /api/v2/org_connections` (`org_connections_read`) | Requires an additional permission that can also enable cross-org queries. The documented filtered totals are optional, so complete inbound and outbound listings are not guaranteed. |
| Legacy Google Cloud integrations | `GET /api/v1/integration/gcp` | Integrations that authenticate with a service account key file instead of STS impersonation. |

API limits:

- **Managed roles**: The API doesn't flag managed roles, and role names aren't
  unique, so `DatadogRole` doesn't record whether a role is built in.
- **Team membership provisioning**: Datadog reports whether each team
  membership came from a SAML mapping, but Cartography records memberships as
  relationships without that detail. `DatadogAuthNMapping` shows which
  mappings assign each team.
- **Leaked keys**: Datadog marks leaked access tokens per token, which
  Cartography stores as `leaked`. The API key and application key listings
  don't link a leak to a specific key, so those nodes have no leak field.
- **Other organizations**: A user's memberships in other organizations aren't
  synced. Run Cartography with a credential from each organization.
- **Identity correlation**: Without email addresses, a Datadog user can't be
  matched to the same person in other modules. Resolve a user ID to a person
  in Datadog itself.
