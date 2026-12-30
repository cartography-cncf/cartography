# Sentry Configuration

## Authentication

Create a Sentry [Internal Integration](https://docs.sentry.io/organization/integrations/integration-platform/internal-integration/):

1. Open **Settings** > **Developer Settings** > **Custom Integrations** > **Create New Integration**.
1. Select **Internal Integration**.
1. Save the integration and copy its generated token into an environment variable.

## Required Permissions

Grant the integration these scopes:

- `org:read`
- `member:read`
- `project:read`
- `project:releases`
- `alerts:read`
- `team:read`

## Configure Cartography

Provide these options:

- `--sentry-token-env-var`: Name of the environment variable containing the integration token.
- `--sentry-org`: Organization slug from a URL such as `https://sentry.io/organizations/<slug>/`.

## Run Cartography

```bash
export SENTRY_TOKEN='<integration-token>'
cartography \
  --selected-modules sentry \
  --sentry-token-env-var SENTRY_TOKEN \
  --sentry-org '<organization-slug>'
```

## Advanced Configuration

For a self-hosted instance, set `--sentry-host` to its host URL. The default is `https://sentry.io`.

## Security rules

Run the Sentry rule against the ingested graph with
`cartography-rules run sentry_data_scrubbing_disabled`. See
[Running Rules](../../usage/rules.md) for connection options. The rule is
experimental.

| Rule | Flags |
| --- | --- |
| `sentry_data_scrubbing_disabled` | Projects where server-side data scrubbing, the default scrubbers, or both are off in the project and in its organization. Sentry then stores passwords, tokens, and other credentials in events as sent. Projects synced before Cartography read these settings are skipped until the next sync. |
