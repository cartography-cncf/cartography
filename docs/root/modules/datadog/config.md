# Datadog configuration

To sync a Datadog organization, give Cartography a read-only Datadog
credential. Cartography reads the organization, its users and service
accounts, its roles and permissions, its teams and SAML mappings, metadata
about its API keys, application keys, and access tokens, and its AWS, Google
Cloud, and Azure integrations. It sends only `GET` requests.

Cartography never stores a secret value: not a key, a token, its last four
characters or public portion, an AWS external ID, or an Azure client secret.
It doesn't collect logs. It identifies people only by their opaque Datadog
user ID and doesn't collect their email address or profile and sign-in
details such as name, title, MFA state, or last sign-in.

## Authentication

Cartography accepts two kinds of credentials. Both act with the permissions
of the service account that owns them, limited to the credential's scopes.

### Service account and scoped application key

1. In Datadog, go to **Organization Settings > Service Accounts**, and create a
   service account, for example `cartography-readonly`. Give it a role that
   grants the permissions in [Required permissions](#required-permissions)
   and any [optional permissions](#optional-permissions) you want.
1. In the service account's side panel, create an application key, and limit
   it to the same permissions as scopes. Datadog shows service account keys
   only once.
1. Create an API key for Cartography in **Organization Settings > API Keys**.
   Datadog requires an API key with every application key request.

An unscoped application key has every permission of its owner, so always
scope the key. Datadog only grants a scope that the owner's role also grants.

### Service access token

A service access token (SAT) belongs to a service account, has mandatory
scopes, can expire, and authenticates without an API key. Create one with
the scopes you need, and pass it in place of the application key. Creating a
SAT requires the `service_account_write` permission.

## Required permissions

`user_access_read` is the only required permission and scope. Cartography
calls these endpoints with it:

| API endpoint | Cartography data | Permission and scope |
| --- | --- | --- |
| `GET /api/v2/current_user` | `DatadogOrganization` | Any valid credential |
| `GET /api/v2/roles` | `DatadogRole` | `user_access_read` |
| `GET /api/v2/permissions` | `DatadogPermission`, `DatadogRole.permissions` | `user_access_read` |
| `GET /api/v2/users` | `DatadogUser`, `DatadogServiceAccount`, `HAS_ROLE` | `user_access_read` |

If Datadog denies or fails a required read, Cartography stops that
organization's sync before writing nodes or relationships. See
[Sync safety](coverage.md#sync-safety) for the listing requirements.

## Optional permissions

Each optional source needs its own permission. Grant only the ones you want
to sync:

| API endpoint | Cartography data | Permission and scope |
| --- | --- | --- |
| `GET /api/v2/authn_mappings` | `DatadogAuthNMapping` | `user_access_read` |
| `GET /api/v2/team`, `GET /api/v2/team/{team_id}/memberships` | `DatadogTeam`, `MEMBER_OF`, `ADMIN_OF` | `teams_read` |
| `GET /api/v2/team-hierarchy-links` | Direct `HAS_SUBTEAM` links | `teams_read` |
| `GET /api/v2/api_keys` | `DatadogAPIKey` | `api_keys_read` |
| `GET /api/v2/application_keys` | `DatadogApplicationKey` | `org_app_keys_read` |
| `GET /api/v2/personal_access_tokens` | `DatadogAccessToken` | `org_app_keys_read` |
| `GET /api/v2/integration/aws/accounts` | `DatadogAWSIntegration` | `aws_configuration_read` |
| `GET /api/v2/integration/gcp/accounts` | `DatadogGCPIntegration` | `gcp_configuration_read` |
| `GET /api/v1/integration/azure` | `DatadogAzureIntegration` | `azure_configuration_read` |

When Datadog answers an optional read with `403` or `404`, Cartography logs a
warning and skips that source’s writes and cleanup. Deleting a team after a
successful teams read still removes its incident edges. Team hierarchy syncs
only when the team and membership reads succeed. Access tokens sync only when the
application key read succeeds: the token listing also accepts
`user_app_keys`, and then returns only the caller's own tokens, so
Cartography relies on the application key read to confirm
`org_app_keys_read`. Any other failure of an optional
read stops the organization's sync before any write, as for a required read.

Don't grant `service_account_write`, `api_keys_write`, or any other write
permission. Cartography never needs one.

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--datadog-app-key-env-var` | Name of the environment variable that holds the application key or service access token. Omit this option to skip Datadog. If you set either credential option, its environment variable must have a value. |
| `--datadog-api-key-env-var` | Name of the environment variable that holds the API key. Required with an application key. Omit it with an access token. |
| `--datadog-site` | Datadog site of the organization. Defaults to `datadoghq.com`. Other values include `us3.datadoghq.com`, `us5.datadoghq.com`, `datadoghq.eu`, `ap1.datadoghq.com`, and `ddog-gov.com`. A value that starts with `https://` is used as the API base URL. |

## Run Cartography

```bash
export DD_API_KEY="..."
export DD_APP_KEY="..."
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules datadog \
  --datadog-site datadoghq.com \
  --datadog-api-key-env-var DD_API_KEY \
  --datadog-app-key-env-var DD_APP_KEY
```

To link Datadog cloud integrations to the IAM roles, access keys, service
accounts, app registrations, and tenants they use, sync the AWS, GCP, Azure,
and Microsoft modules before Datadog. The default sync already runs them
first. With `--selected-modules`, list them before `datadog`, for example
`--selected-modules aws,gcp,azure,microsoft,datadog`, because selected modules
run in the order you list them.

## Advanced configuration

Each credential reads one organization. To sync several organizations, such
as a parent and its child organizations, run Cartography once per
organization with that organization's credential. Cleanup is scoped to the
organization, so one organization's sync never deletes another's nodes.

## Troubleshooting

- **`403` on `/api/v2/users`, `/api/v2/roles`, or `/api/v2/permissions`**: The
  credential lacks `user_access_read`, as a role permission or as a scope. The
  sync stops without changing Datadog nodes.
- **`Skipping Datadog <source>` warning with an HTTP status**. HTTP 403 means
  the credential lacks the named permission. HTTP 404 means the feature
  isn't available to the organization. The sync continues and preserves
  that source's existing data.
- **`Skipping Datadog <source> because <prerequisite> weren't read` warning**.
  A prerequisite source, such as teams, was skipped. Existing data for both
  sources stays in the graph.
- **`DatadogIncompleteListError`**. For inconsistent pagination, Cartography
  makes up to three listing attempts before failing. Validation errors after
  fetching the data, such as duplicate cloud integration IDs or invalid team
  memberships, fail immediately. A failed sync stops before writing or
  cleaning up.
- **`429`**: Datadog rate limits each endpoint per organization. Cartography
  retries throttled and `5xx` responses with exponential backoff and fails the
  sync without cleanup if retries run out.

## References

- [Datadog service accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/)
- [Datadog API and application keys](https://docs.datadoghq.com/account_management/api-app-keys/)
- [Datadog service access tokens](https://docs.datadoghq.com/account_management/service-access-tokens/)
- [Datadog role permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)
- [Datadog users API](https://docs.datadoghq.com/api/latest/users/)
- [Datadog roles API](https://docs.datadoghq.com/api/latest/roles/)
- [Datadog teams API](https://docs.datadoghq.com/api/latest/teams/)
- [Datadog AuthN mappings API](https://docs.datadoghq.com/api/latest/authn-mappings/)
- [Datadog key management API](https://docs.datadoghq.com/api/latest/key-management/)
