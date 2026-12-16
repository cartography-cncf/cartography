# Azure Configuration

## Authentication

Cartography supports Azure CLI authentication, service principal
authentication, and access token authentication.

### Azure CLI

Azure CLI authentication is the default. Sign in before running Cartography:

```bash
az login
```

Cartography uses the active Azure CLI identity. Always set either
`--azure-subscription-id` or `--azure-sync-all-subscriptions` to select the
subscriptions to sync explicitly.

### Service principal

Create a service principal for Cartography:

```bash
az login
az ad sp create-for-rbac --name cartography --role Reader
```

Store the returned `tenant`, `appId`, and `password` values in environment
variables such as `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, and
`AZURE_CLIENT_SECRET`.

### Access token

Access token authentication runs the sync with a pre-issued Azure Resource
Manager (ARM) access token, typically a signed-in user's delegated token. It
needs no service principal and no Azure CLI session in the environment that
runs Cartography, which suits directories where only delegated (user) sign-in
is allowed.

The token must be issued for ARM (`https://management.azure.com`). A Microsoft
Graph token is rejected: ARM and Graph are separate audiences, and a token for
one is never accepted by the other.

To mint one from a signed-in Azure CLI session:

```bash
az login
export AZURE_ACCESS_TOKEN="$(az account get-access-token \
  --resource https://management.azure.com \
  --query accessToken --output tsv)"
```

To mint one from your own app registration instead (for example, a
delegated sign-in flow in another tool):

1. In **App registrations > your app > API permissions**, add the delegated
   permission **Azure Service Management > `user_impersonation`**. It is the
   only delegated permission ARM exposes.
2. Grant consent for it: either the signed-in user consents on first sign-in,
   or an administrator selects **Grant admin consent** where user consent is
   restricted.
3. Request the token for the scope
   `https://management.azure.com/user_impersonation` (or
   `https://management.azure.com/.default`). Request it separately from any
   Microsoft Graph token.

Limitations:

- The token cannot be refreshed, and the sync fails once it expires. ARM access
  tokens typically last 60 to 90 minutes; Cartography logs the remaining
  lifetime when the sync starts. Mint the token immediately before the run, and
  use a service principal for subscriptions that take longer to sync.
- The token only reaches ARM. Key Vault secrets, keys, and certificates, and
  Synapse pipelines and linked services, are served by separate data-plane
  audiences, so they are not synced and a warning is logged. Existing Key Vault
  contents in the graph are left in place; Synapse pipelines and linked
  services are treated as empty, as with any identity that cannot read them.
  Key vaults and Synapse workspaces themselves still sync.
- Coverage is limited to what the token's identity can read through its Azure
  RBAC role assignments, exactly as with any other identity.

## Required Permissions

Grant the authenticated identity the built-in Azure
[Reader role](https://docs.microsoft.com/en-us/azure/role-based-access-control/built-in-roles#reader)
on every subscription that Cartography should sync.

Reader also covers the repositories, tags and image manifests in Azure
Container Registry, as long as the registry uses the default `RBAC Registry
Permissions` mode. A registry in `RBAC Registry + ABAC Repository Permissions`
mode (`role_assignment_mode` is `AbacRepositoryPermissions`) grants Reader,
Contributor, Owner and `AcrPull` no access to its contents. For those registries,
grant
[Container Registry Repository Catalog Lister](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-built-in-roles-directory-reference)
to list the repositories and
[Container Registry Repository Reader](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-built-in-roles-directory-reference)
to read them.

A registry whose contents Cartography can't read, because a role is missing or a
network rule blocks Cartography, still syncs as an `AzureContainerRegistry` node.
Repositories, images and tags already in the graph stay until a sync reads every
registry in the subscription. The same applies to a registry that refuses Azure
Resource Manager tokens when Cartography runs with a pre-issued access token;
see the Azure Container Registry section of the modeling notes.

To ingest the management group hierarchy and subscription placement, also
grant a management-group-scoped read role such as `Management Group Reader`.
Assign it at the tenant root management group or another scope broad enough to
cover the management groups that Cartography should sync.

## Configure Cartography

- Omit `--azure-sp-auth` to use the active Azure CLI session.
- Set `--azure-sp-auth` to use the tenant ID, client ID, and client secret
  options. The tenant ID can be a GUID or a domain such as
  `contoso.onmicrosoft.com`. Cartography keys the tenant on its lowercase GUID
  with every authentication method, the same ID the `microsoft` module uses.
- Set `--azure-access-token-env-var` to the name of an environment variable
  holding an ARM access token. It cannot be combined with `--azure-sp-auth`.
- Set `--azure-subscription-id` to sync one specific subscription.
- Set `--azure-sync-all-subscriptions` to discover and sync every subscription
  visible to the authenticated identity.

When neither subscription option is set, Azure CLI and access token
authentication select the first subscription returned by the Azure
subscription API, which may not be the CLI's current subscription. Service principal authentication has no
default subscription ID and cannot sync a single subscription without
`--azure-subscription-id`.

````{warning}
Earlier Cartography versions keyed the tenant on the tenant ID as typed for
service principal authentication and for the `microsoft` module. If that ID was
a domain or a GUID with uppercase letters, the graph keeps that old
`AzureTenant` node next to the lowercase-GUID node, still linked to the nodes it
held, and cleanup never removes it.

After the `azure` and `microsoft` modules have each synced the tenant once with
the lowercase GUID, delete the old tenant and the nodes that only it holds:

```cypher
MATCH (old:AzureTenant {id: "contoso.onmicrosoft.com"})
OPTIONAL MATCH (old)-[:RESOURCE]->(n)
WHERE NOT EXISTS {
    MATCH (n)<-[:RESOURCE]-(owner:AzureTenant)
    WHERE owner <> old
}
DETACH DELETE n, old
```

Replace `contoso.onmicrosoft.com` with the old tenant ID.
````

## Run Cartography

With the active Azure CLI session and one explicit subscription:

```bash
az login

cartography \
  --selected-modules azure \
  --azure-subscription-id "<subscription-id>"
```

With a service principal and all visible subscriptions:

```bash
cartography \
  --selected-modules azure \
  --azure-sp-auth \
  --azure-sync-all-subscriptions \
  --azure-tenant-id "$AZURE_TENANT_ID" \
  --azure-client-id "$AZURE_CLIENT_ID" \
  --azure-client-secret-env-var AZURE_CLIENT_SECRET
```

With an ARM access token and all visible subscriptions:

```bash
cartography \
  --selected-modules azure \
  --azure-sync-all-subscriptions \
  --azure-access-token-env-var AZURE_ACCESS_TOKEN
```

## Sync selected resources

Use `--azure-requested-syncs` to sync only some Azure resources, for example to
pull RBAC role assignments on their own, or to isolate a slow or failing
resource type in a large estate:

```bash
cartography \
  --selected-modules azure \
  --azure-sync-all-subscriptions \
  --azure-requested-syncs rbac,compute
```

`rbac` covers role assignments scoped to subscriptions and the resources in
them. Add `management_groups` to also sync management groups and the role
assignments scoped to them.

Valid values are `management_groups`, `compute`, `container_registry`,
`cosmosdb`, `app_service`, `functions`, `container_apps`, `event_grid`, `logic_apps`, `rbac`,
`workload_identity`, `sql`, `storage`, `resource_groups`, `key_vaults`, `aks`,
`event_hub`, `data_factory`, `data_lake`, `network`, `container_instances`,
`firewall`, `load_balancers`, `application_gateways`, `synapse`, `monitor`,
`security_center`, and `permission_relationships`. The tenant and its subscriptions always sync because
every other Azure node relates to them.

A resource that isn't requested is neither synced nor cleaned up, so its
existing graph data stays as it was. `workload_identity` and
`permission_relationships` are derived from data that other resources load, and
relationships to resources that aren't requested are created only when those
resources are already in the graph, so run the full sync at least once before
syncing selected resources.
