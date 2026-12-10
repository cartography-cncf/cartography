# Hex configuration

Use a workspace token to inventory Hex workspace users, groups, memberships,
and data connection governance metadata. Cartography only sends `GET` requests
and does not modify Hex resources.

## Prerequisites

Use a Hex workspace on a plan that provides the required public API endpoints.
See the [Hex Public API overview](https://learn.hex.tech/docs/api-integrations/api/overview)
for plan availability.

## Authentication

As a Hex workspace admin, open your user settings and go to **Account** >
**API keys**. Select **New Token** and create a workspace token (`hxtw_…`).
Grant only the read scopes listed below. Store the token in
an environment variable such as `HEX_API_TOKEN`. Do not pass the token itself on
the command line.

## Required permissions

| Workspace token scope | Endpoints | Coverage |
| --- | --- | --- |
| Users: Read only | `GET /v1/users/me`, `GET /v1/users`, `GET /v1/users?groupId=…` | Workspace ID, users, and membership. |
| Groups: Read only | `GET /v1/groups`, `GET /v1/groups/{groupId}` | Group metadata. The group detail resource does not contain members, so Cartography filters the users endpoint by group ID. |
| Data connections: Read only | `GET /v1/data-connections` | Connection identity, type, description, and governance flags and sharing levels when available. |

The connector collects configured and effective sensitivity, the reason for any
sensitivity override, and who can refresh the schema when Hex reports them.
It does not load connection details or credentials, including nested fields.
Hex can return a basic data connection record without flags or sharing details;
missing access metadata does not imply that access is denied. If Hex omits group
access for any data connection, Cartography keeps the workspace's existing group
grants for that sync and logs a warning. A revoked grant then stays in the graph
until a sync in which Hex reports group access for every data connection. Do not
put credentials in connection names or descriptions, which are collected as
metadata.

## Configure Cartography

| Option | Value |
| --- | --- |
| `--hex-api-token-env-var` | Name of the environment variable containing your workspace token, for example `HEX_API_TOKEN`. |
| `--hex-workspace-id` | Optional expected workspace ID. Cartography always reads the token's workspace ID from `GET /v1/users/me` and fails if it does not match this option. |
| `--hex-api-url` | Optional HTTPS origin, such as `https://eu.hex.tech` or your Hex-provisioned `https://<tenant>.hex.tech` host. Defaults to `https://app.hex.tech`. Do not include `/api/v1`, a port, or credentials. |

## Run Cartography

```bash
cartography --selected-modules hex --hex-api-token-env-var HEX_API_TOKEN
```

To link accounts to canonical users, include `ontology` in the selected modules.
To also allow Hex to create canonical users from account email addresses, set
`--ontology-users-source hex` or include `hex` in the comma-separated list of
sources.

## Troubleshooting

A failed or incomplete API read aborts the workspace sync before any Neo4j writes
or stale-data cleanup. Check that the token is valid, belongs to the expected
workspace, and has all three read scopes. The connector caps each list at 200
pages of up to 100 records and group memberships at 100,000 total. Exceeding a
cap fails the sync rather than applying a partial snapshot. Requests to Hex do
not follow redirects. They honor the `HTTPS_PROXY`, `NO_PROXY`, and
`REQUESTS_CA_BUNDLE` environment variables, so you can run the sync behind an
egress proxy or with a custom certificate authority.

## References

- [Hex Public API reference](https://learn.hex.tech/docs/api-integrations/api/reference)
