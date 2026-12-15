# ZITADEL configuration

To sync a ZITADEL instance, give Cartography the instance URL and a personal
access token of a service user that can read the whole instance. The module
works with ZITADEL Cloud and with self-hosted ZITADEL.

## Prerequisites

- ZITADEL v4 or later. The module reads the ZITADEL v2 APIs.
- A network path from Cartography to the instance. For a self-hosted instance
  with a certificate from a private certificate authority, set
  `REQUESTS_CA_BUNDLE` to a bundle that contains that certificate authority.

## Authentication

To create the credential, follow these steps:

1. In the ZITADEL console, create a service user in any organization.
1. Give the service user the `IAM_OWNER_VIEWER` role on the instance. To do so,
   open **Default settings**, select **Administrators**, and add the service
   user.
1. On the service user's page, create a personal access token and copy it.

## Required permissions

| Role | Scope | Why |
| --- | --- | --- |
| `IAM_OWNER_VIEWER` | Instance | Reads the instance and every organization, user, project, application, project grant, authorization, administrator, personal access token, and machine key in it. |

## Configure Cartography

| CLI option | Description |
| --- | --- |
| `--zitadel-url` | Base URL of the instance, such as `https://auth.example.com`. |
| `--zitadel-token-env-var` | Name of the environment variable that holds the personal access token. |

## Run Cartography

```bash
export ZITADEL_TOKEN="PERSONAL_ACCESS_TOKEN"

cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules zitadel \
  --zitadel-url https://auth.example.com \
  --zitadel-token-env-var ZITADEL_TOKEN
```

Replace `PERSONAL_ACCESS_TOKEN` with the token that you created.

## Advanced configuration

One ZITADEL installation can serve several instances, each on its own domain.
Each run syncs the instance that `--zitadel-url` resolves to. To sync several
instances, run Cartography once for each instance URL, with a token from that
instance.

## References

- [ZITADEL APIs](https://zitadel.com/docs/apis/introduction)
- [Access ZITADEL APIs](https://zitadel.com/docs/guides/integrate/zitadel-apis/access-zitadel-apis)
