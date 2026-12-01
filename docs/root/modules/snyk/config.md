# Snyk configuration

Cartography syncs one Snyk organization: its targets, projects, and issues.

## Authentication

Create an API token in the Snyk account settings and store it in an environment
variable. The token is not a command-line argument.

```bash
export SNYK_TOKEN="<api-token>"
```

## Required permissions

The token needs permission to read the organization, its targets and projects,
and the issues on those projects.

| Permission | Purpose |
| --- | --- |
| `org.read` | Read organization metadata and issues. |
| `org.project.read` | List targets, projects, and project-linked issues. |
| `org.project.snapshot.read` | Read issue data from project scan history. |

## Configure Cartography

The organization ID is in Snyk under **Organization settings > General**.

| Option | Default | Purpose |
| --- | --- | --- |
| `--snyk-api-key-env-var` | unset | Environment variable that holds the API token. |
| `--snyk-org-id` | unset | Snyk organization ID to sync. |
| `--snyk-base-url` | `https://api.snyk.io/rest` | REST API base URL. |

A Snyk token is region-locked. Set `--snyk-base-url` when the organization is
outside the default region, for example `https://api.us.snyk.io/rest`,
`https://api.eu.snyk.io/rest`, or `https://api.au.snyk.io/rest`.

## Run Cartography

```bash
cartography \
  --selected-modules snyk \
  --snyk-api-key-env-var SNYK_TOKEN \
  --snyk-org-id 00000000-0000-4000-8000-000000000000
```

To ingest several organizations into the same graph, run Cartography once for
each organization. Cleanup is scoped to that organization, so one run does not
delete another organization's nodes.

## References

- [Snyk REST API getting started](https://docs.snyk.io/snyk-api/rest-api/getting-started-with-the-rest-api)
- [Snyk Organizations API](https://docs.snyk.io/snyk-api/reference/orgs)
- [Snyk Targets API](https://docs.snyk.io/snyk-api/reference/targets)
- [Snyk Projects API](https://docs.snyk.io/snyk-api/reference/projects)
- [Snyk Issues API](https://docs.snyk.io/snyk-api/reference/issues)
