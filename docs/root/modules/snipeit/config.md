# SnipeIT Configuration

## Authentication

Generate an API token by following the [SnipeIT API token documentation](https://snipe-it.readme.io/reference/generating-api-tokens). Store it in `SNIPEIT_TOKEN`, or another environment variable.

## Configure Cartography

Provide these options:

- `--snipeit-base-uri`: SnipeIT API base URI.
- `--snipeit-tenant-id`: A name for this SnipeIT tenant. Cartography keys the tenant node on the server URL and this name, so two servers can share a name.
- `--snipeit-token-env-var`: Name of the environment variable containing the API token. If omitted, Cartography uses `SNIPEIT_TOKEN`.

## Run Cartography

```bash
export SNIPEIT_TOKEN='<api-token>'
cartography \
  --selected-modules snipeit \
  --snipeit-base-uri '<snipeit-api-url>' \
  --snipeit-tenant-id '<tenant-id>'
```
