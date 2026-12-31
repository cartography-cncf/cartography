# Cursor configuration

To sync a Cursor team, give Cartography a team API key for the Cursor Admin API.
Cartography reads the team's members and the audit log events for API keys and
service accounts.

## Prerequisites

The Admin API and audit logs require the Cursor Enterprise plan.

## Authentication

Only team admins can create a team API key. To create one, follow these steps:

1. On the [API Keys](https://grok.com/dashboard/api-keys) page, select the
   **Team** tab, and then select **New API Key**.
1. Enter a name, and choose an expiry under **Expires**. A fine-grained key
   expires within a year.
1. Select the permissions listed in [Required permissions](#required-permissions).
1. Create the key, and copy it. Cursor shows it only once.

## Required permissions

| API endpoint | Cartography data | Key permission |
| --- | --- | --- |
| `GET /teams/members` | `CursorUser` | **View members** |
| `GET /teams/audit-logs` | `CursorTeam`, `CursorAPIKeyEvent` | The view permission for audit logs |

A legacy key needs the `read:*` scope.

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--cursor-api-key-env-var` | Name of the environment variable that holds the team API key. If you omit this option or the variable is unset or empty, Cartography skips Cursor. |

## Run Cartography

```bash
export CURSOR_API_KEY="crsr_..."
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules cursor \
  --cursor-api-key-env-var CURSOR_API_KEY
```

## Troubleshooting

- **`401` or `403`**: The key is invalid, expired, or missing a permission, or
  the team isn't on the Enterprise plan.

## References

- [Cursor Admin API](https://cursor.com/docs/account/teams/admin-api)
- [Cursor audit log events](https://cursor.com/docs/enterprise/compliance-and-monitoring)
