# InsightVM configuration

Cartography syncs one InsightVM Security Console: its assets, vulnerability
definitions, and the findings on each asset.

## Authentication

The module uses the console API v3 with HTTP Basic authentication. Create an
API user in the Security Console and store the username and password in
environment variables. The password is not a command-line argument.

## Required permissions

The API user needs permission to list assets, list vulnerability definitions,
and list the vulnerabilities on an asset.

| Request | Permission |
| --- | --- |
| `GET /api/3/assets` | View assets |
| `GET /api/3/vulnerabilities` | View vulnerability definitions |
| `GET /api/3/assets/{id}/vulnerabilities` | View asset vulnerability findings |

## Configure Cartography

| Option | Default | Purpose |
| --- | --- | --- |
| `--insightvm-url` | unset | Console base URL, including the scheme and port. |
| `--insightvm-username-env-var` | `INSIGHTVM_USERNAME` | Environment variable that holds the API username. |
| `--insightvm-password-env-var` | `INSIGHTVM_PASSWORD` | Environment variable that holds the API password. |
| `--insightvm-tenant-id` | host and port of `--insightvm-url` | Graph id of the `InsightVMConsole` node. |
| `--insightvm-verify-tls` / `--no-insightvm-verify-tls` | verify | Whether to verify the console TLS certificate. |

Set `--insightvm-tenant-id` when two consoles share a host, or when the URL is
not a stable identifier. Asset and vulnerability ids from the console are stored
on the node and are also prefixed into Cartography's node id, so a sync of one
console does not delete another console's nodes.

## Run Cartography

```bash
export INSIGHTVM_USERNAME="<api-user>"
export INSIGHTVM_PASSWORD="<api-password>"

cartography \
  --selected-modules insightvm \
  --insightvm-url https://insightvm.example.com:3780
```

## Troubleshooting

A console that uses a private certificate fails the sync until you pass
`--no-insightvm-verify-tls`. Prefer installing the console CA and leaving
verification on.

If a request fails after some pages have loaded, Cartography leaves the
previous graph in place. Cleanup runs only after assets, vulnerability
definitions, and findings have all been read.

## References

- [InsightVM Security Console API](https://help.rapid7.com/insightvm/en-us/api/index.html)
- [Get assets](https://help.rapid7.com/insightvm/en-us/api/index.html#operation/getAssets)
- [Get vulnerabilities](https://help.rapid7.com/insightvm/en-us/api/index.html#operation/getVulnerabilities)
