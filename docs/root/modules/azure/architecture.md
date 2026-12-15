# Azure Modeling Notes

## Azure Container Instances

`AzureGroupContainer` represents an Azure Container Instances container group,
which is a co-scheduled group of one or more containers. It carries the
`ComputePod` ontology label because its semantics are closer to an ECS task or
Kubernetes pod than to an individual container.

Each container in the group is represented separately as an
`AzureContainerInstance` with the `Container` ontology label. Azure Container
Instances does not expose host architecture, so Cartography records `amd64`.
For how a container links to the image it runs, see
[Container images](#container-images).

## Azure Container Apps

`AzureContainerApp` represents a container app and carries the `ComputeService`
ontology label. Each container in the app's template, init containers included,
is an `AzureContainerAppContainer` with the `Container` ontology label that
points to the app through `WORKLOAD_PARENT`. A container node describes the
template, not a running replica. Azure Container Apps runs only linux/amd64
images, so Cartography records `amd64`. For how a container links to the image
it runs, see [Container images](#container-images).

The app's managed identities link to their Entra service principals through
`RUNS_AS`, and the `workload_identity` sync adds `ASSUMES` to the role
definitions assigned to them. `exposed_internet` is `true` when the app's
ingress is external and its managed environment is known to be reachable from
outside its virtual network. An app whose environment Cartography can't find in
the subscription stays unexposed.

## Azure Container Registry

`AzureContainerRegistry` is the registry resource. Each repository in it is an
`AzureContainerRegistryRepository` with the `ContainerRegistry` ontology label,
and each tag is an `AzureContainerRegistryImageTag` that points to an
`AzureContainerRegistryImage` through `IMAGE`. Repositories, tags and images
come from the registry's data plane; see the required permissions in the
configuration guide.

An `AzureContainerRegistryImage` is keyed by its manifest digest, so an image
pushed to several repositories is one node linked to each of them. Its `type`
is one of:

- `image`: a single-platform image, with the `Image` label.
- `manifest_list`: a multi-platform image, with the `ImageManifestList` label
  and `CONTAINS_IMAGE` to its platform images.
- `attestation`: a build attestation stored beside an image, with the
  `ImageAttestation` label. A manifest list never `CONTAINS_IMAGE` one. When the
  manifest list names the image it attests, the attestation carries
  `attests_digest` and `attestation_type` and links to that image through
  `ATTESTS`.
- `artifact`: anything else stored in the registry, such as a Helm chart. It
  carries no ontology label.

The registry's manifest listing reports a platform only for images, and no media
type or variant, so Cartography reads every other manifest once per registry to
type it and to find the members of a manifest list. A platform image takes its
`variant` from the manifest list that references it, and an attestation is
recognized from the list's annotations as well as from its `unknown/unknown`
platform. If a manifest can't be read, Cartography leaves its node from earlier
syncs as it was and skips cleanup, rather than guess its type.

A single-platform image also carries its layers and build provenance, the same
way Amazon ECR, GitHub and GitLab images do, so the GitHub, GitLab and CircleCI
supply-chain matchers can link it to the repository that built it through
`PACKAGED_FROM`:

- `layer_diff_ids` lists the uncompressed layer digests from the image config.
  Each layer is an `AzureContainerRegistryImageLayer` with the `ImageLayer`
  label, shared by every image built on it and linked in build order through
  `NEXT`. The image links to its layers through `HAS_LAYER`, `HEAD` and `TAIL`.
- `source_uri` and `source_revision` come from the BuildKit SLSA provenance in
  the image's attestation, or from its `org.opencontainers.image.source` and
  `org.opencontainers.image.revision` config labels. When the attestation names
  a repository, all of the source fields come from it. They're projected to the
  ontology `Image` fields `_ont_source_uri` and `_ont_source_revision`.
- The provenance also gives the CI run that built the image
  (`invocation_uri`, `invocation_workflow`) and its parent image, which links
  through `BUILT_FROM` when the parent is in an Azure Container Registry.

Reading them costs two to four data-plane requests per image: its manifest, its
config and, when it has an attestation, the attestation manifest and the
provenance in it. The SBOM beside the provenance isn't downloaded. Each digest
is read once per registry, and a later sync skips the images an earlier one
read, since a digest fixes its content. If a read fails, the image is read again
on the next sync and keeps the layers an earlier sync found.

Repositories, images and tags are scoped to the subscription. When a sync can't
read a registry's contents, or one of its repositories, it loads what it could
read and skips their cleanup for that subscription, so a transient failure or a
missing role doesn't delete what an earlier sync found.

The data plane accepts an Entra token issued for Azure Resource Manager unless
the registry turns that off (`arm_token_auth_status` is `disabled`). Cartography
then requests a token for the registry instead, which a pre-issued Azure Resource
Manager access token can't provide, so that registry's contents are skipped when
syncing with `--azure-access-token-env-var`.

## Container images

A container links to the image it runs through `HAS_IMAGE`, and the ontology
analysis resolves that to `RESOLVED_IMAGE` on the platform image, picking the
member of a manifest list that matches the container's architecture and
operating system. Container Apps, Container Instances and container-based
Function Apps always record their operating system, and AKS containers record
their node's when the node is synced. A container whose operating system isn't
recorded is matched on architecture alone, so a multi-OS image, which many
Microsoft images are, gives it no `RESOLVED_IMAGE`. See
[Image relationships](../ontology/index.md#image-relationships). AKS containers
link by the digest their pods report.

Azure Container Instances, Azure Container Apps and container-based Function
Apps report the image reference from their configuration, not a runtime digest:

- A digest-pinned reference, such as `myregistry.azurecr.io/app@sha256:...`,
  links to the image with that digest in Amazon ECR, GitLab, Google Artifact
  Registry, GitHub or Azure Container Registry.
- A tag reference, such as `myregistry.azurecr.io/app:uat`, links to the
  `AzureContainerRegistryImage` that the tag points to when the registry is an
  Azure Container Registry. A reference without a tag pulls `latest`. The
  workload's `image_tag_uri` holds the tag it pulls, which matches the tag's
  `uri`, and the link carries `match_method: "tag"`.

Tag links load once every subscription in the tenant has synced, from the tags
in the graph, so a workload links to a registry in any subscription of the
tenant, and the tags kept from a registry a sync couldn't read still link. The
link follows the tag as the registry reports it at sync time, which can differ
from the digest a running replica pulled before the tag moved.

## Virtual machine exposure

`AzureVirtualMachine.exposed_internet` is `true` when the internet has a path to
a network interface of the virtual machine and the network security groups on
that path let traffic through. A path is either a public IP address on the
network interface or an internet-facing load balancer that routes to it.

Cartography evaluates the inbound rules of the network interface's security
group and the subnet's security group the way Azure does: the matching rule with
the lowest priority number applies, and both groups must allow the same TCP or
UDP port. For a load balancer, only the backend ports of its load balancing
rules and inbound NAT rules count.

When the graph can't settle whether traffic gets through, the virtual machine
stays exposed:

- A network interface with no security group at either level isn't filtered.
  Azure blocks inbound traffic to a Standard SKU public IP address in that case,
  but Cartography doesn't store the SKU.
- A deny rule counts only if it covers every source, source port, and
  destination.
- A security group whose rules weren't synced is ignored.

An allow rule counts only if its source is `*`, `Internet`, `0.0.0.0/0`, or
`::/0`. Cartography evaluates IPv4 and IPv6 traffic separately. The analysis
doesn't evaluate Azure Firewall rules or route tables.

## Load Balancer Exposure

Analysis jobs connect internet-facing Azure load balancers to private virtual
machines through `EXPOSE` when the virtual machine's network security groups
allow the traffic. Azure Firewall protection is inferred through
virtual network topology. This is an approximation and does not validate the
effective route path or evaluate firewall rules.

`AzureLoadBalancer` and `AzureApplicationGateway` carry the `LoadBalancer` ontology
label. `exposed_internet` is `true` on either when a frontend IP configuration has a
public IP address. The Kubernetes module links AKS Services, Ingresses, and Gateways to
`AzureLoadBalancer`, and AGIC Ingresses to `AzureApplicationGateway`, through
`USES_LOAD_BALANCER`. Pod and container exposure reuses this signal; see the
Kubernetes module's AKS section.

## Application Gateway Routing

Application Gateway uses a parent gateway with frontend IP, backend pool, and
routing rule sub-resources. Listener and backend HTTP settings are folded onto
each `AzureApplicationGatewayRule`.

For basic rules, the routing rule connects its frontend IP to a backend pool.
Path-based rules expose `url_path_map_id`, but Cartography does not create a
single `ROUTES_TO` edge or populate folded backend properties because
individual path rules can target different backend pools.

Backend pools can route to Azure network interfaces, public IP addresses, and
nodes carrying the cross-provider `DNSRecord` ontology label.

## Azure Tags

Azure resources with the same subscription, key, and value share one
`AzureTag` node. Azure tags also carry the cross-provider `Tag` ontology label
for queries across Azure, AWS, GCP, Tenable, and other providers.
