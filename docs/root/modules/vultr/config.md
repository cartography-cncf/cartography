# Vultr configuration

Cartography reads one Vultr account per sync with a Vultr API key.

## Authentication

Create a sub-user for Cartography and enable API access for it:

1. In the [Vultr customer portal](https://my.vultr.com/settings/#settingsusers),
   open **Account > Users** and add a user.
1. Turn on **API Enabled** for the user and save. Vultr shows the user's API
   key.
1. Store the key in an environment variable.

A sub-user's key carries only the permissions granted to that user, so
Cartography doesn't need the account owner's key. In **Account > API**, you can
also limit the key to the IP addresses Cartography connects from.

## Required permissions

| Permission | Resources it reads |
| --- | --- |
| `subscriptions_view` | Instances, block storage, VPCs, reserved IPs |

`GET /account`, which identifies the account, must succeed for the module to
run.

## Optional permissions

Vultr doesn't document which permission each read endpoint checks, and most
permissions other than `subscriptions_view` also allow changes. When the key
can't read a resource type, the API answers `401` or `403`. Cartography then
logs a warning, skips that resource type, and keeps the nodes from earlier
syncs instead of deleting them. Grant a permission only if you need the data it
returns:

| Permission | Resources it reads |
| --- | --- |
| `firewall` | Firewall groups and rules |
| `manage_users` | Users |

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--vultr-api-key-env-var` | Name of the environment variable that holds the Vultr API key. |

## Run Cartography

```bash
export VULTR_API_KEY="<your-api-key>"
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules vultr \
  --vultr-api-key-env-var VULTR_API_KEY
```

## Advanced configuration

To sync several Vultr accounts into one graph, run Cartography once per account
with that account's key. Each account becomes its own `VultrAccount` node, and
each sync cleans up only that account's resources.

## References

- [Vultr API reference](https://www.vultr.com/api/)
- [Vultr users and permissions](https://docs.vultr.com/how-to-manage-users-on-your-vultr-account)
