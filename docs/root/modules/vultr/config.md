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
| `subscriptions_view` | Instances, VPCs, reserved IPs, block storage, SSH keys |

`subscriptions_view` is the read-only access Cartography needs for the resources
above. It does not cover `GET /account`, so a key with only this permission needs
`--vultr-account-id` (see [Configure Cartography](#configure-cartography)).

## Optional permissions

The permissions below also allow changes, so grant one only if you need the
data it returns. When the key can't read a resource type, the API answers `403`.
Cartography then logs a warning, skips that resource type, and keeps the nodes
from earlier syncs instead of deleting them.

| Permission | Resources it reads |
| --- | --- |
| `firewall` | Firewall groups and rules |
| `manage_users` | Users |
| `billing` | Account name and email (`GET /account`) |

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--vultr-api-key-env-var` | Name of the environment variable that holds the Vultr API key. |
| `--vultr-account-id` | Stable ID for the account's `VultrAccount` node, such as the account email. Required when the key may not read `GET /account`. Without it, Cartography uses the email that `GET /account` returns. Keep the value the same across syncs: changing it creates a new account node. |

## Run Cartography

```bash
export VULTR_API_KEY="<your-api-key>"
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules vultr \
  --vultr-api-key-env-var VULTR_API_KEY \
  --vultr-account-id owner@example.com
```

## Advanced configuration

To sync several Vultr accounts into one graph, run Cartography once per account
with that account's key. Each account becomes its own `VultrAccount` node, and
each sync cleans up only that account's resources.

## Troubleshooting

- `401 Client Error: Unauthorized ... (Unauthorized IP address: <ip>)`: the
  key's API access control in the Vultr console does not list the address
  Cartography connects from. Each user has its own list.
- `ValueError: The Vultr API key may not read GET /account`: pass
  `--vultr-account-id`.

## References

- [Vultr API reference](https://www.vultr.com/api/)
- [Vultr users and permissions](https://docs.vultr.com/how-to-manage-users-on-your-vultr-account)
