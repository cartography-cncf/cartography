<!-- Generated from the data model. Do not edit manually. -->

## Oci Registry Schema

```mermaid
graph LR
    OCIRegistry -- RESOURCE --> OCIRegistryImage
    OCIRegistry -- RESOURCE --> OCIRegistryImageLayer
    OCIRegistry -- RESOURCE --> OCIRegistryImageTag
    OCIRegistry -- RESOURCE --> OCIRegistryRepository
    OCIRegistryImage -- CONTAINS_IMAGE --> OCIRegistryImage
    OCIRegistryImage -- HAS_LAYER --> OCIRegistryImageLayer
    OCIRegistryImage -- HEAD --> OCIRegistryImageLayer
    OCIRegistryImage -- TAIL --> OCIRegistryImageLayer
    OCIRegistryImageLayer -- NEXT --> OCIRegistryImageLayer
    OCIRegistryImageTag -- IMAGE --> OCIRegistryImage
    OCIRegistryRepository -- REPO_IMAGE --> OCIRegistryImageTag
```

### OCIRegistry

A container registry that implements the OCI Distribution Specification,
such as CNCF Distribution, Harbor, Zot, or Nexus. Each sync covers one
registry, so this node is the scope that its repositories, tags, images,
and layers are cleaned up under.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Registry host, with the port when the URL names one, such as `registry.example.com:5000`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| url |  | Base URL that Cartography calls the registry's distribution API on. |

#### Relationships

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImage)`: Links the registry to an image it holds.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImageLayer)`: Links the registry to a layer that one of its images uses.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImageTag)`: Links the registry to a tag it holds.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryRepository)`: Links the registry to a repository it holds.

### OCIRegistryImage

A platform image or a manifest list in an OCI registry, keyed by digest.
Platform images carry the `Image` label and manifest lists carry the
`ImageManifestList` label, so runtime containers that report a matching
digest resolve to them like images in any other registry.

> **Conditional Labels**:
>
> - [`Image`](#ontology-image) (ontology label) when `type` equals `image`. A concrete single-platform container image.
> - [`ImageManifestList`](#ontology-imagemanifestlist) (ontology label) when `type` equals `manifest_list`. A cross-provider ImageManifestList resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Registry ID and manifest digest joined by `@`, such as `registry.example.com@sha256:...`. The registry ID keeps an image pushed to two registries as two nodes. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| architecture |  | CPU architecture from the image config, such as `amd64`. |
| child_image_digests |  | Digests of the platform images that a manifest list contains, excluding attestation manifests. |
| digest | Yes | Content-addressable digest of the image manifest or manifest list. |
| head_layer_diff_id |  | Uncompressed digest of the first, base layer. |
| label_provenance_version |  | Version of the config-label provenance extraction last applied to the image. Cartography compares it with the current version to decide whether to read the image config again. |
| layer_diff_ids |  | Ordered uncompressed layer digests from the image config. |
| media_type |  | OCI or Docker media type of the manifest. |
| os |  | Operating system from the image config, such as `linux`. |
| registry_id | Yes | ID of the `OCIRegistry` that holds the image. |
| schema_version |  | Manifest schema version. |
| source_path_uri |  | URL of the branch, folder, or file that the `org.opencontainers.image.source` value names, from the config label or the manifest annotation, when the value is not the repository URL itself. |
| source_revision |  | Source revision from the `org.opencontainers.image.revision` label of the image config, or from the manifest annotation of the same name when the config has no such label. |
| source_uri | Yes | Normalized source repository URL from the `org.opencontainers.image.source` label of the image config, or from the manifest annotation of the same name when the config has no such label. |
| tail_layer_diff_id |  | Uncompressed digest of the last, topmost layer. |
| type | Yes | `image` for a platform image, or `manifest_list` for an image index or Docker manifest list. |
| uri | Yes | Pull location of a repository that holds the image, without a tag or digest. When several repositories in the registry hold the same digest, this names one of them. |
| variant |  | CPU architecture variant from the image config, such as `v8`. |
| *_ont_architecture* | Yes | Normalized field sourced from `architecture`. |
| *_ont_digest* | Yes | Normalized field sourced from `digest`. |
| *_ont_os* | Yes | Normalized field sourced from `os`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_source_revision* | Yes | Normalized field sourced from `source_revision`. |
| *_ont_source_uri* | Yes | Normalized field sourced from `source_uri`. |
| *_ont_uri* | Yes | Normalized field sourced from `uri`. |
| *_ont_variant* | Yes | Normalized field sourced from `variant`. |

#### Relationships

- `(:OCIRegistryImage)-[:CONTAINS_IMAGE]->(:OCIRegistryImage)`: Links a manifest list to each platform image it contains.

- `(:PackageVersion)-[:DEPLOYED]->(:OCIRegistryImage)`: A canonical package version is deployed on a container image.

- `(:AWSECSContainer)-[:HAS_IMAGE]->(:OCIRegistryImage)`: Relationship from AWSECSContainer to OCIRegistryImage.
Matches containers to OCI Distribution registry images by runtime digest (imageDigest).

- `(:AzureContainerAppContainer)-[:HAS_IMAGE]->(:OCIRegistryImage)`: A container app container uses an OCI Distribution registry container image with the same digest.

- `(:AzureContainerInstance)-[:HAS_IMAGE]->(:OCIRegistryImage)`: An Azure container uses an OCI Distribution registry container image with the same digest.

- `(:AzureFunctionApp)-[:HAS_IMAGE]->(:OCIRegistryImage)`: An Azure Function App uses an OCI Distribution registry container image with the same digest.

- `(:GCPCloudRunJobContainer)-[:HAS_IMAGE]->(:OCIRegistryImage)`

- `(:GCPCloudRunServiceContainer)-[:HAS_IMAGE]->(:OCIRegistryImage)`

- `(:KubernetesContainer)-[:HAS_IMAGE]->(:OCIRegistryImage)`: Links a container to the image it runs, hosted in an OCI Distribution registry.

- `(:RailwayDeployment)-[:HAS_IMAGE]->(:OCIRegistryImage)`: Links a Railway deployment to an OCI Distribution registry image by immutable digest.

- `(:OCIRegistryImage)-[:HAS_LAYER]->(:OCIRegistryImageLayer)`: Links a platform image to each of its layers.

- `(:ComputeService)-[:HAS_RUNTIME_IMAGE]->(:OCIRegistryImage)`: generated by analysis job `Workload HAS_RUNTIME_IMAGE inventory analysis`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposed_internet | Property generated by analysis job: `Workload HAS_RUNTIME_IMAGE inventory analysis`. |

- `(:OCIRegistryImage)-[:HEAD]->(:OCIRegistryImageLayer)`: Links a platform image to its first, base layer.

- `(:OCIRegistryImageTag)-[:IMAGE]->(:OCIRegistryImage)`: Links a tag to the image or manifest list it points to.

- `(:Container)-[:RESOLVED_IMAGE]->(:OCIRegistryImage)`: generated by analysis job `Container RESOLVED_IMAGE analysis`.

- `(:Function)-[:RESOLVED_IMAGE]->(:OCIRegistryImage)`: generated by analysis job `Function RESOLVED_IMAGE analysis`.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImage)`: Links the registry to an image it holds.

- `(:OCIRegistryImage)-[:TAIL]->(:OCIRegistryImageLayer)`: Links a platform image to its last, topmost layer.

### OCIRegistryImageLayer

This node label is loaded by more than one sync path:

- An uncompressed layer of an image in an OCI registry.
- An uncompressed layer of an image in an OCI registry. `NEXT` edges order
the layers of each image from base to top, and images link to their layers
through `HAS_LAYER`, `HEAD`, and `TAIL`.

> **Ontology Mapping**: Some schema variants may also use the ontology label [`ImageLayer`](#ontology-imagelayer).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Registry ID and uncompressed layer digest joined by `@`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| diff_id | Yes | Uncompressed layer digest from the image config, which matches the same layer in other registries. |
| digest | Yes | Compressed layer digest from the image manifest. |
| history |  | Build command that created the layer, from the image config history. |
| is_empty |  | Whether the layer represents an empty filesystem change. |
| media_type |  | OCI or Docker media type of the compressed layer. |
| registry_id |  | ID of the `OCIRegistry` that holds the layer. |
| size |  | Compressed layer size in bytes. |

#### Relationships

- `(:OCIRegistryImage)-[:HAS_LAYER]->(:OCIRegistryImageLayer)`: Links a platform image to each of its layers.

- `(:OCIRegistryImage)-[:HEAD]->(:OCIRegistryImageLayer)`: Links a platform image to its first, base layer.

- `(:OCIRegistryImageLayer)-[:NEXT]->(:OCIRegistryImageLayer)`: Links a layer to the layer stacked on it in at least one image.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImageLayer)`: Links the registry to a layer that one of its images uses.

- `(:OCIRegistryImage)-[:TAIL]->(:OCIRegistryImageLayer)`: Links a platform image to its last, topmost layer.

### OCIRegistryImageTag

A tag in an OCI registry repository. Cartography resolves each tag to the
digest it points to, so a tag that moves links to its new image on the next
sync.

> **Ontology Mapping**: This node uses the ontology label [`ImageTag`](#ontology-imagetag).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Tag reference, such as `registry.example.com/team/app:v1.2.0`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| digest | Yes | Digest of the manifest the tag pointed to when Cartography synced it. |
| name | Yes | Tag name, such as `v1.2.0`. |
| registry_id |  | ID of the `OCIRegistry` that holds the tag. |
| repository_uri |  | Pull location of the repository that holds the tag. |
| uri | Yes | Tag reference that pulls the tagged image. |

#### Relationships

- `(:OCIRegistryImageTag)-[:IMAGE]->(:OCIRegistryImage)`: Links a tag to the image or manifest list it points to.

- `(:OCIRegistryRepository)-[:REPO_IMAGE]->(:OCIRegistryImageTag)`: Links a repository to one of its tags.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryImageTag)`: Links the registry to a tag it holds.

### OCIRegistryRepository

A repository in an OCI registry. Cartography lists repositories with the
registry's `/v2/_catalog` endpoint. When a list of repositories is
configured, Cartography syncs that list instead and does not call the catalog.

> **Ontology Mapping**: This node uses the ontology label [`ContainerRegistry`](#ontology-containerregistry).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Pull location of the repository: the registry host and the repository name, such as `registry.example.com/team/app`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name | Yes | Repository name within the registry, such as `team/app`. |
| registry_id |  | ID of the `OCIRegistry` that holds the repository. |
| uri | Yes | Pull location of the repository, without a tag or digest. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_uri* | Yes | Normalized field sourced from `uri`. |

#### Relationships

- `(:OCIRegistryRepository)-[:REPO_IMAGE]->(:OCIRegistryImageTag)`: Links a repository to one of its tags.

- `(:OCIRegistry)-[:RESOURCE]->(:OCIRegistryRepository)`: Links the registry to a repository it holds.
