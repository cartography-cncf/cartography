# Fivetran configuration

Configure a stable Fivetran account ID and API credentials with visibility across that account.

## Authentication

In the Fivetran dashboard for the account you want to sync, select your
username, then **API Key**. Generate a scoped API key and store the key and
secret separately in your secret manager. A scoped key inherits the Fivetran
role permissions of its owner. If your account has access to service account
keys, you can use one with the same required visibility. Cartography uses HTTP
Basic authentication and sends requests only to `https://api.fivetran.com/v1`.

## Required permissions

Use a key that can list all account users, roles, groups, and destinations, and
read all user memberships and connections in those groups. See
[Coverage and permissions](coverage.md) for endpoint details and plan limitations.

For optional team, direct-grant, and log forwarding inventory, use a scoped
key for an active **Account Administrator**. Cartography verifies the caller
using the account-info response and the listed user role. A service-account
key qualifies only if Fivetran identifies it in both responses with that role.
Cartography skips these inventories for legacy system keys or when it can't
verify visibility, because successful list responses can still be filtered.

[External logging](https://fivetran.com/docs/logs/external-logs) requires
Enterprise or Business Critical. Team and connection role availability also
depends on the [Fivetran plan and role](https://fivetran.com/docs/getting-started/fivetran-dashboard/account-settings/role-based-access-control).
Unavailable optional inventory doesn't stop the base sync.

## Configure Cartography

| Option | Value |
| --- | --- |
| `--fivetran-account-id` | The stable Fivetran account ID used to scope graph data and cleanup. Use the `account_id` from Fivetran's [Get Account Info from the API Key](https://fivetran.com/docs/rest-api/api-reference/account/get-account-info) endpoint, not an account name, group ID, or credential. |
| `--fivetran-api-key-env-var` | The **name** of the environment variable containing the API key, such as `FIVETRAN_API_KEY`. |
| `--fivetran-api-secret-env-var` | The **name** of the environment variable containing the API secret, such as `FIVETRAN_API_SECRET`. |

Set all three values. Load the key and secret into the named environment
variables before you run Cartography. Don't pass the credential values as command-line options.

## Run Cartography

Set `FIVETRAN_ACCOUNT_ID` to the account ID, then run:

```bash
cartography \
  --selected-modules fivetran \
  --fivetran-account-id "$FIVETRAN_ACCOUNT_ID" \
  --fivetran-api-key-env-var FIVETRAN_API_KEY \
  --fivetran-api-secret-env-var FIVETRAN_API_SECRET
```

To link `FivetranUser` nodes to canonical `User` nodes by email, use
`--selected-modules fivetran,ontology` and set `--ontology-users-source fivetran` (or add `fivetran`
to your existing user sources).

## Advanced configuration

To sync multiple Fivetran accounts into the same graph, run the module separately
for each account with its matching key and secret. Cartography verifies the key
belongs to that account before it syncs. Keep the same account ID when you rotate
credentials.

## References

- [Fivetran REST API authentication](https://fivetran.com/docs/developer-resources/rest-api/getting-started/authentication)
- [Service account API key management](https://fivetran.com/docs/getting-started/fivetran-dashboard/user-management/service-account-api-keys)
