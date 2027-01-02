# Cursor configuration

To sync a Cursor team, give Cartography a team API key for the Cursor Admin API.
Cartography reads the team's members and the audit log events for API keys and
service accounts.

## Prerequisites

You need a Cursor team, on the Teams or Enterprise plan. Cursor's documentation
and dashboard say that audit logs require the Enterprise plan, but the Admin API
also returns them to a team on the Teams plan.

## Authentication

Only team admins can create a team API key. To create one, follow these steps:

1. On the [API keys](https://cursor.com/dashboard/api-keys) page, select
   **Create API key**, and leave **Team key** on.
1. Enter a name, and choose an expiry under **Expires**. A fine-grained key
   expires within a year.
1. Select the permissions listed in [Required permissions](#required-permissions).
1. Create the key, and copy it. Cursor shows it only once.

## Required permissions

| API endpoint | Cartography data | Key permission |
| --- | --- | --- |
| `GET /teams/members` | `CursorUser` | **View members** |
| `GET /teams/audit-logs` | `CursorTeam`, `CursorAPIKeyEvent` | **View audit logs** |

A legacy key needs the `read:*` scope.

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--cursor-api-key-env-var` | Name of the environment variable that holds the team API key. If you omit this option or the variable is unset or empty, Cartography skips Cursor. |

## Run Cartography

```bash
export CURSOR_API_KEY="grok_..."
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules cursor \
  --cursor-api-key-env-var CURSOR_API_KEY
```

## Security rules

Run the Cursor rule against the ingested graph with
`cartography-rules run cursor_api_key_created_recently`. See
[Running Rules](../../usage/rules.md) for connection options. The rule is
experimental.

| Rule | Flags |
| --- | --- |
| `cursor_api_key_created_recently` | Personal, team, and service account keys created in the last 30 days. A finding closes when the creation is 30 days old, not when the key is revoked, because older Cursor events don't say which personal or team key was revoked. |

## Troubleshooting

- **`401` or `403`**: The key is invalid, expired, or missing a permission, or
  Cursor doesn't offer audit logs to the team. Personal keys don't work.

## References

- [Cursor Admin API](https://cursor.com/docs/account/teams/admin-api)
- [Cursor audit log events](https://cursor.com/docs/enterprise/compliance-and-monitoring)
