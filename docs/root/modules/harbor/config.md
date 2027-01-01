# Harbor configuration

The `harbor` module syncs the projects, repositories, tags, images, and vulnerability reports of one [Harbor](https://goharbor.io/) instance through the Harbor v2.0 API. Containers that run an image from the instance link to it through `HAS_IMAGE` by digest, the same as images in ECR or Artifact Registry.

## Prerequisites

- Harbor 2.5 or later.
- Cartography must reach the Harbor API over HTTPS or HTTP.
- If Harbor serves a certificate from a private certificate authority, set `REQUESTS_CA_BUNDLE` to a file that holds that authority's certificate.
- To get vulnerability data, configure a scanner in Harbor, such as the Trivy scanner that Harbor can install, and scan your images. Cartography reads existing scan results and never starts a scan.

## Authentication

Create a system robot account for Cartography:

1. Sign in to Harbor as an administrator, and go to **Administration** > **Robot Accounts**.
2. Create a robot account that covers all projects, or the projects that you want to sync, with the permissions in the next section.
3. Store the secret that Harbor shows in an environment variable, such as `HARBOR_PASSWORD`.

A Harbor user's name and password, or an OIDC user's CLI secret, also work. If you supply no credentials, Cartography syncs only public projects.

Harbor serves a wrong, disabled, or expired credential as an anonymous request instead of rejecting it. Cartography checks for this and stops the module before it changes the graph.

## Required permissions

| Robot account permission | Used for |
| --- | --- |
| Repository: List | Listing the repositories of each project. |
| Artifact: List and Read | Listing images, their tags, and their scan status. |
| Artifact Addition: Read | Reading vulnerability reports and SBOMs. |

## Configure Cartography

| Option | Description |
| --- | --- |
| `--harbor-url` | Base URL of the Harbor instance, such as `https://harbor.example.com`, without credentials. Required to enable the module. |
| `--harbor-username` | Username or full robot account name, such as `robot$cartography`. Omit for anonymous access. |
| `--harbor-password-env-var` | Name of the environment variable that holds the password or robot account secret. |
| `--harbor-sync-sboms` | Sync the software bills of materials (SBOMs) that Harbor generated. Off by default. |

Set `--harbor-url` to the host that your workloads pull from. The host and port in this URL scope all Harbor node IDs and image URIs.

## Run Cartography

```bash
export HARBOR_PASSWORD="ROBOT_SECRET"
cartography \
  --neo4j-uri bolt://localhost:7687 \
  --selected-modules harbor \
  --harbor-url https://harbor.example.com \
  --harbor-username 'robot$cartography' \
  --harbor-password-env-var HARBOR_PASSWORD
```

Replace `ROBOT_SECRET` with the robot account's secret. Quote the username so that your shell doesn't expand the `$`.

Containers link to the images when their module runs after `harbor`. The default module order runs `harbor` before the AWS, Azure, GCP, Kubernetes, and Railway modules. When you pass `--selected-modules`, list `harbor` before those modules, because stages run in the order you give.

The `kubernetes` module uses the registry from the runtime image reference if available, then the registry from the pod spec, when it links a container to a Harbor image. If that registry isn't a synced Harbor instance, such as when the cluster pulls through a mirror or an alias, the module matches by digest alone. This lets the `ontology` module resolve the platform image when multiple Harbor registries hold the same digest.

## Advanced configuration

### Link packages to the ontology with SBOMs

Harbor's vulnerability reports don't include package ecosystems, so by default `HarborPackage` nodes don't link to the ontology `PackageVersion`. To link them, pass `--harbor-sync-sboms`. For each image that has an SBOM, Cartography then records every package, including packages without vulnerabilities, and the `ontology` module links them to `PackageVersion`. Run `ontology` after `harbor`.

This option needs Harbor 2.11 or later and SBOMs that Harbor generated:

1. In Harbor, open the project, and go to **Configuration**.
2. Next to **SBOM generation**, select **Automatically generate SBOM on push**, and save.
3. For images that are already in the project, select them in the repository, and click **Generate SBOM**.

Cartography makes one more request for each image that has an SBOM, and the graph grows by one `DEPLOYED` relationship for each package in each image. If Harbor lists an SBOM but its download returns 404, Cartography uses the packages from the last successful SBOM sync for that image. If Harbor stops listing the SBOM, the next vulnerability report that Cartography syncs for that image has no SBOM package data. Cartography syncs a report only after a successful scan. Until then, it keeps the findings and packages from the last report.

Cartography doesn't read SBOMs that other tools attach to an image, such as those that `cosign` attaches, because Harbor doesn't return their content through its API.

### Sync more than one Harbor instance

Each run syncs one instance. To sync several, run Cartography once for each instance with its own `--harbor-url`. Every node carries the registry ID, so each instance's cleanup removes only its own nodes.

### Choose between the harbor and oci_registry modules

The [`oci_registry`](../oci_registry/config.md) module can also read images from Harbor. Use `harbor` for projects, scan results, push and pull times, and access to every repository that the account can list. Use `oci_registry` if you need image layers, which the Harbor API doesn't return.

Harbor counts each image manifest that `oci_registry` reads as a pull, which updates the pull times that tag retention rules can use. The `harbor` module doesn't read manifests, so it doesn't change them.

If you run both modules on one instance, each image has a `HarborImage` node and an `OCIRegistryImage` node. Both carry the `Image` label, so queries on `Image` count the image twice.

### Combine with Trivy reports

The [`trivy`](../trivy/index.md) module attaches its reports to Harbor images by digest when it runs after `harbor`. Its findings are separate `TrivyImageFinding` nodes. Use it when you need package ecosystems, package URLs, or packages without vulnerabilities, and your images don't have Harbor SBOMs.

## Troubleshooting

- **`did not accept the configured credentials`**: check the username, including the `robot$` prefix, the secret, and whether the robot account is disabled or expired.
- **`403 Client Error`**: the account can see a project but lacks one of the required permissions in it. Cartography stops the module without removing data.
- **An image has no findings**: check `scan_status` on the `HarborImage` node. If it's not set, Harbor hasn't scanned the image.
- **Packages have no `PackageVersion`**: check that you pass `--harbor-sync-sboms`, that `ontology` runs after `harbor`, and that Harbor shows an SBOM for the image.
- **`SSLError`**: the certificate chain isn't trusted. Set `REQUESTS_CA_BUNDLE`.

## References

- [Harbor system robot accounts](https://goharbor.io/docs/main/administration/robot-accounts/)
- [Harbor vulnerability scanning](https://goharbor.io/docs/main/administration/vulnerability-scanning/)
