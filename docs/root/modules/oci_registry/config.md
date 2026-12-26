# OCI Registry configuration

The `oci_registry` module syncs the repositories, tags, images, manifest lists, and layers of one container registry that implements the [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec), such as CNCF Distribution (`registry:2`), Harbor, Zot, Nexus, or Quay. Use it for a registry that Cartography has no provider module for. Containers that run an image from the registry link to it through `HAS_IMAGE` by digest, the same as images in ECR or Artifact Registry: Kubernetes, Amazon ECS, Cloud Run, Azure Container Apps, Azure Container Instances, Azure Functions, and Railway. Trivy reports for these images attach to them when the `trivy` module runs after this one.

## Prerequisites

- Cartography must reach the registry's `/v2/` API over HTTPS or HTTP.
- If the registry serves a certificate from a private certificate authority, set `REQUESTS_CA_BUNDLE` to a file that holds that authority's certificate.

## Authentication

The module authenticates the way the registry asks in its `WWW-Authenticate` challenge:

- **Bearer token**: Cartography sends the username and password to the token service that the challenge names and uses the token it returns, scoped to one repository at a time. Harbor, Quay, Docker Hub, and CNCF Distribution with token authentication work this way.
- **Basic**: Cartography sends the username and password with every request.
- **Anonymous**: when you supply no credentials, Cartography reads only what the registry serves without authentication.

Create a read-only robot account or access token for Cartography. It needs to pull, and to read the catalog if you don't list repositories yourself.

## Required permissions

| Permission | Used for |
| --- | --- |
| Pull (`repository:<name>:pull`) on each repository | Listing tags and reading manifests and image configs. |

## Optional permissions

| Permission | Used for |
| --- | --- |
| Catalog (`registry:catalog:*`) | Listing repositories through `/v2/_catalog`. Without it, set `--oci-registry-repositories`. |

## Configure Cartography

| Option | Description |
| --- | --- |
| `--oci-registry-url` | Base URL of the registry, such as `https://registry.example.com`, without credentials. Required to enable the module. The host and port in this URL become the registry ID that image and tag references start with. |
| `--oci-registry-username` | Username or robot account name. Omit for anonymous access. |
| `--oci-registry-password-env-var` | Name of the environment variable that holds the password or access token. |
| `--oci-registry-repositories` | Comma-separated repository names to sync, such as `team/app,team/worker`. When set, Cartography skips `/v2/_catalog`. |
| `--oci-registry-allow-partial` | Continue with readable repositories and preserve existing registry inventory if any repository is skipped. Off by default. |

Set `--oci-registry-url` to the host that your workloads pull from. A Kubernetes container links to an image by digest, and image URIs are built from this host, so a URL for a mirror or proxy produces URIs that name the mirror.

## Run Cartography

```bash
export OCI_REGISTRY_PASSWORD="REGISTRY_TOKEN"
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules oci_registry \
  --oci-registry-url https://registry.example.com \
  --oci-registry-username cartography-robot \
  --oci-registry-password-env-var OCI_REGISTRY_PASSWORD
```

Replace `REGISTRY_TOKEN` with the robot account's password or access token.

Containers link to the registry's images when their module runs after `oci_registry`. The default module order runs `oci_registry` before the AWS, Azure, GCP, Kubernetes, and Railway modules. When you pass `--selected-modules`, list `oci_registry` before those modules, because stages run in the order you give.

## Advanced configuration

### Choose which repositories to sync

Many registries don't serve `/v2/_catalog`, or serve it only to administrators: Harbor, for example, answers it only for system administrators. Set `--oci-registry-repositories` to the repositories you want, and Cartography reads only those.

### Continue when a repository is unreadable

Use `--oci-registry-allow-partial` when a repository list can contain private or deleted repositories. Cartography warns about invalid repository names and repository requests that return HTTP 401, 403, 404, or 400 with a `NAME_INVALID` error, then continues with other repositories. If it skips a repository, it skips cleanup for the entire registry to preserve existing images, tags, and layers. A complete sync still runs cleanup.

The sync fails when every repository is skipped or when the token server returns HTTP 401 for supplied credentials. Catalog failures and other unexpected errors also fail the sync.

### Sync more than one registry

Each run syncs one registry. To sync several, run Cartography once for each registry with its own `--oci-registry-url`. Every node carries the registry ID, so the same image pushed to two registries becomes two `OCIRegistryImage` nodes, and each registry's cleanup removes only its own nodes.

### Artifacts that are not images

Cartography records only manifests whose config is an image config and whose layers are filesystem layers. Helm charts, cosign signatures, in-toto attestations, and other OCI artifacts in the same registry are skipped, and so are their tags.

## Troubleshooting

- **`401 Unauthorized` from `/v2/_catalog`**: the account cannot read the catalog. Set `--oci-registry-repositories`, or grant the account catalog access.
- **`requires a username and password`**: the registry asked for Basic authentication and no credentials were supplied.
- **`SSLError`**: the registry's certificate chain is not trusted. Set `REQUESTS_CA_BUNDLE`.
