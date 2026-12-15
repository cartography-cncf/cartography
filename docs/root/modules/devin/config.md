# Devin Enterprise configuration

Use the optional `devin` module to inventory organizations, direct and identity provider (IdP) memberships, active service users, role definitions, Git connections, repositories, and organization Git grants from the Devin Enterprise v3 API. Cartography sends only `GET` requests to Devin.

## Authentication

Use a dedicated [Devin service user](https://docs.devin.ai/api-reference/v3/service-users/members-service-users) with a custom enterprise role containing only the permissions below. A [personal access token](https://docs.devin.ai/api-reference/personal-access-tokens) with the same enterprise permissions also works. Set `DEVIN_API_KEY` in the environment running Cartography. Don't put the token in a command-line argument.

## Required permissions

| Enterprise permission | Data collected |
| --- | --- |
| [`ViewOrganizations`](https://docs.devin.ai/api-reference/v3/organizations/organizations) | Organization list. |
| [`ViewAccountMembership`](https://docs.devin.ai/api-reference/v3/overview) | Roles, direct users, IdP users and groups, and active service users in the enterprise and its organizations. |
| [`ViewGitIntegrations`](https://docs.devin.ai/api-reference/v3/git-connections/git-providers-connections) | Enterprise Git connections and each connection's repository catalog. |
| [`ViewRepoPermissions`](https://docs.devin.ai/api-reference/v3/git-permissions/organizations-git-providers-permissions) | Organization Git grants, including their `read_only` setting. |

Don't grant management permissions or use a management credential if a read endpoint is unavailable. Cartography doesn't fall back to a different endpoint, API version, or permission.

## Configure Cartography

| Option | Value |
| --- | --- |
| `--devin-api-key-env-var` | Name of the environment variable storing the bearer credential, such as `DEVIN_API_KEY`. |
| `--devin-enterprise-id` | A stable identifier of your choice, unique per Devin enterprise in this graph. This identifier scopes graph joins and cleanup; Cartography doesn't send it to Devin. Use the same value on subsequent runs. |
| `--devin-api-url` | Optional trusted HTTPS API origin for a dedicated deployment. Defaults to `https://api.devin.ai`. Don't include `/v3` or credentials. |

## Run Cartography

```sh
cartography --neo4j-uri bolt://localhost:7687 \
  --selected-modules create-indexes,devin \
  --devin-api-key-env-var DEVIN_API_KEY \
  --devin-enterprise-id my-devin-enterprise
```

## Troubleshooting

- If Devin returns `403`, check that the credential has all four View permissions at the enterprise level. Don't substitute an administrator role.
- If a page fails, has invalid continuation metadata, or reports an inconsistent total, the sync fails before stale-data cleanup. Earlier batches may already have updated the graph. Rerun with the same enterprise ID after resolving the issue. A successful empty result removes stale inventory in that scope. Run only one sync at a time for a given enterprise ID.

## References

- [Devin v3 permissions](https://docs.devin.ai/api-reference/v3/overview)
- [Devin cursor pagination](https://docs.devin.ai/api-reference/concepts/pagination)
- [Generated graph schema](schema.md)
