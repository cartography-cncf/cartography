# Ontology in Cartography

## What is an Ontology?

An ontology is a structured representation of concepts and relationships within a given domain. It enables semantic modeling of knowledge, making it easier to organize, analyze, and query data. In Cartography, the ontology defines entity (node) types and their relationships, using semantic labels and abstract nodes for better interoperability and extensibility.

A key benefit of this approach is that it enables cross-module queries and the export of data in a unified format. By providing a common semantic layer, different modules can interact seamlessly, and data from various sources can be normalized and exported consistently.

### Implementation in Cartography

Cartography implements ontology using two main concepts:
- **Semantic Label**: Each graph node can have one or more semantic labels describing its nature (e.g., `UserAccount`, `DNSRecord`).
- **Abstract Nodes**: Some nodes serve as abstract concepts to group similar entities or define common behaviors. This allows logic to be factored and ensures model consistency.

:::{seealso}
For more background and design rationale, see:
- [Unifying the Graph: Why We Introduced an Ontology in Cartography](https://medium.com/@jychp/unifying-the-graph-why-we-introduced-an-ontology-in-cartography-33b9301de22d)
- [RFC: Cartography Ontology Schema](https://github.com/cartography-cncf/cartography/discussions/1579)
:::

## How Ontology Works in Cartography

The `intel.ontology` module in Cartography manages ontology logic. It allows:
- Loading ontology definitions from typed Python models
- Validating the consistency of entities and relationships
- Ensuring mapping between collected data and the defined semantic model

The module provides functions to traverse, enrich, and leverage the ontology during data ingestion. It plays a key role in normalizing entities from heterogeneous sources.

By default, nodes are created in the ontology based on data observed in various modules. For some node, such as User, Device, etc., you can specify "sources of truth" modules that will exclusively create those nodes. This allows for more controlled and accurate representation of certain entities.

**Example: User Nodes and Source of Truth**

If you set the `--ontology-users-source` parameter to `duo`, then a `User` node will be created for every account found in Duo. In contrast, for other integrations like Tailscale, only existing `User` nodes (those created by the source of truth) will be linked to Tailscale accounts. No new `User` nodes will be created from Tailscale data alone.

## Ontology Field Mappings

Ontology mappings are defined in Python using the `OntologyFieldMapping` class, which maps fields from source nodes to ontology nodes. Each mapping specifies:

- `ontology_field`: The field name in the ontology node (e.g., "email", "hostname")
- `node_field`: The corresponding field name in the source node (e.g., "email_address", "device_name")
- `required`: Whether this field is required for ontology node creation (defaults to `False`)

**Example:**
```python
OntologyFieldMapping(
    ontology_field="email",
    node_field="email_address",
    required=True
)
```

### Required Fields

The `required` flag serves two critical purposes:

1. **Data Quality Control**: If a source node lacks a required field (i.e., the field is `None` or missing), the entire ontology node creation is skipped for that record. This ensures only complete, usable data creates ontology nodes.

2. **Primary Identifier Validation**: Fields that serve as primary identifiers must be marked as required. For example:
   - `email` should be required for User ontology nodes
   - `hostname` should be required for Device ontology nodes

This prevents creating ontology nodes that cannot be properly identified or matched across different data sources.

**Example with Required Field:**
```python
# If a source DuoUser has no email, no User ontology node is created
OntologyFieldMapping(ontology_field="email", node_field="email", required=True)
```

### Special Field Handling

Ontology field mappings support special handling for complex data transformations using the `special_handling` parameter:

#### `invert_boolean`
Inverts boolean values - useful when a source field represents the opposite of the ontology field:
```python
OntologyFieldMapping(
    ontology_field="inactive",
    node_field="account_enabled",
    special_handling="invert_boolean",
)
# account_enabled=True becomes inactive=False
```

#### `to_boolean`
Converts any non-null value to `True`, null/missing values to `False`:
```python
OntologyFieldMapping(
    ontology_field="has_mfa",
    node_field="multifactor",
    special_handling="to_boolean",
)
# Any non-null multifactor value becomes has_mfa=True
```

#### `or_boolean`
Combines multiple boolean fields using logical OR - useful when a concept spans multiple source fields:
```python
OntologyFieldMapping(
    ontology_field="inactive",
    node_field="suspended",
    special_handling="or_boolean",
    extra={"fields": ["archived"]},
)
# inactive = suspended OR archived
```

#### `equal_boolean`
Checks if the field value equals any of the specified values:
```python
OntologyFieldMapping(
    ontology_field="inactive",
    node_field="status",
    special_handling="equal_boolean",
    extra={"values": ["disabled", "locked out", "pending deletion"]},
)
# inactive=True if status is "disabled", "locked out", or "pending deletion"
```

#### `nor_boolean`
Combines multiple boolean fields using logical NOR (true only when every field is falsy):
```python
OntologyFieldMapping(
    ontology_field="active",
    node_field="suspended",
    special_handling="nor_boolean",
    extra={"fields": ["archived"]},
)
# active = NOT (suspended OR archived)
```

#### `mapping`
Normalizes provider-specific values into a shared ontology vocabulary. Providers often use
different strings for the same concept (e.g. instance state `RUNNING` vs `running` vs
`READY`); `mapping` translates each raw value to a canonical one so cross-provider queries
can filter on a single stable value. Values not present in the `map` become `NULL`. The raw
value remains available on the source node's own property.
```python
OntologyFieldMapping(
    ontology_field="type",
    node_field="role_type",
    special_handling="mapping",
    extra={"map": {"BASIC": "builtin", "PREDEFINED": "builtin", "CUSTOM": "custom"}},
)
# role_type="PREDEFINED" becomes type="builtin"; an unmapped value becomes NULL
```

The `map` is defined per node mapping, so each semantic-label family can normalize to the
vocabulary that fits it (e.g. a `:Cluster` status map differs from a `:SecurityIssue` one).

#### `static_value`
Sets a constant value, ignoring `node_field` - useful when a provider's semantics are fixed:
```python
OntologyFieldMapping(
    ontology_field="deployment_type",
    node_field="",
    special_handling="static_value",
    extra={"value": "code"},
)
# deployment_type is always "code" (e.g. a source-only serverless provider)
```

#### `coalesce`
Sets the first non-null value from `node_field` then each entry in `extra["fields"]`:
```python
OntologyFieldMapping(
    ontology_field="endpoint",
    node_field="public_endpoint",
    special_handling="coalesce",
    extra={"fields": ["private_endpoint"]},
)
# endpoint = public_endpoint if set, otherwise private_endpoint
```

#### `normalize_hostname`
Lowercases a hostname, trims surrounding whitespace, and removes the trailing root dot, so
DNS names from different providers can be matched with an indexed equality lookup. An empty
result becomes `NULL`. The raw value remains available on the source node's own property.
Set `extra["record_types"]` to normalize only records of those types, for example when the
same field holds hostnames for `CNAME` records but IP addresses or text for other types:
```python
OntologyFieldMapping(
    ontology_field="target_hostname",
    node_field="value",
    special_handling="normalize_hostname",
    extra={"record_types": ["CNAME", "ALIAS"]},
)
# type="CNAME", value="Target.Example.COM." becomes target_hostname="target.example.com"
# type="TXT" leaves target_hostname NULL
```
The record type is read from the `type` node field, or from `extra["record_type_field"]`.

### Node Eligibility

The `eligible_for_source` parameter in `OntologyNodeMapping` controls whether a node mapping can create new ontology nodes (default: `True`).

Set `eligible_for_source=False` when:
- A node type lacks sufficient data to create meaningful ontology nodes
- The node serves only as a connection point to existing ontology nodes
- Required fields are not available or reliable enough for primary node creation

**Example:**
```python
OntologyNodeMapping(
    node_label="AWSUser",
    eligible_for_source=False,  # Cannot create User ontology nodes
    fields=[
        OntologyFieldMapping(ontology_field="username", node_field="name")
    ],
)
```

In this example, AWS IAM users don't have email addresses (required for User ontology nodes), so they're marked as ineligible for creating new User nodes. They can still be linked to existing User nodes through relationships.

## Ontology Mapping Structure

Ontology mappings are defined in `cartography/models/ontology/mapping/data/` using Python dataclasses:

```python
your_service_mapping = OntologyMapping(
    module_name="your_service",
    nodes=[
        OntologyNodeMapping(
            node_label="YourServiceUser",
            fields=[
                OntologyFieldMapping(ontology_field="email", node_field="email", required=True),
                OntologyFieldMapping(ontology_field="username", node_field="username"),
                OntologyFieldMapping(ontology_field="fullname", node_field="display_name"),
            ],
        ),
    ],
)
```

Ontology relationship linking queries are defined in typed analysis jobs under `cartography/analysis/ontology/analysis.py`.

This structure allows Cartography to flexibly describe how to map and relate entities from specific integrations into the unified ontology graph.

## Ontology Relationships

Ontology relationships can come from abstract ontology node schemas, typed
analysis jobs, or provider schemas connecting nodes that carry semantic labels.
Canonical relationship names between ontology labels are declared as
`RelConstraint` entries in
`cartography/models/ontology/constraints.py`.

A constraint validates the name and direction of an existing relationship. It
does not create that relationship. The generated schema catalog distinguishes
these validation constraints from the schemas and analysis jobs that materialize
relationships.

### DNS relationships

`(:DNSRecord)-[:DNS_POINTS_TO]->(target)` means the record resolves to the target:
an alias or CNAME target such as a load balancer, CDN distribution, or hosted
service, an address record's IP, or a delegated name server.

Objects that only declare a hostname, such as a Kubernetes Ingress host rule, are
correlated with `(:KubernetesIngress)-[:MATCHES_HOSTNAME]->(:DNSRecord)` instead.
Only host records match (`A`, `AAAA`, `CNAME`, `ALIAS`, or records without a type);
an `NS` record with the same name delegates a zone and is not linked.
A shared hostname does not mean the record resolves to that object or to its load
balancer: the record can alias a different load balancer, for example one bound to
Services through a TargetGroupBinding. Follow `DNS_POINTS_TO` for the runtime path.

The legacy `(:DNSRecord)-[:DNS_POINTS_TO]->(:KubernetesIngress)` edge is still
written alongside `MATCHES_HOSTNAME` for existing queries. It is deprecated and will
be removed in v1.0.0.

### Image relationships

`(:Container)-[:RESOLVED_IMAGE]->(:Image)` and `(:Function)-[:RESOLVED_IMAGE]->(:Image)`
point to the single-platform image that the workload runs. The ontology stage
derives them from the workload's `HAS_IMAGE` edge:

- When `HAS_IMAGE` points to an `Image`, `RESOLVED_IMAGE` points to the same image.
- When `HAS_IMAGE` points to an `ImageManifestList`, `RESOLVED_IMAGE` points to the
  platform image whose `_ont_architecture` equals the workload's
  `architecture_normalized` and whose `_ont_os` equals the workload's
  `os_normalized`. Cartography creates the edge only when exactly one image matches.

Each workload sets `os_normalized` where its platform reports the operating system:

- Amazon ECS containers: the task's Fargate platform family, then the container
  instance's `ecs.os-type` attribute, then the task definition's runtime platform.
- Kubernetes containers: the operating system of the node that runs the pod.
- Azure Container Instances: the container group's `os_type`.
- AWS Lambda functions, Azure Container Apps containers, container-based Azure
  Function Apps, and Cloud Run containers: always `linux`, because these platforms
  run only Linux containers.

When a workload has no `os_normalized`, Cartography matches on architecture alone
and doesn't assume Linux, because a wrong edge would attach another operating
system's packages and vulnerabilities to the workload. A manifest list that holds a
Linux image and a Windows image for the workload's architecture, such as
`registry.k8s.io/pause:3.9`, then gives the workload no `RESOLVED_IMAGE`.
Cartography doesn't compare Windows releases, so a Windows workload also gets no
`RESOLVED_IMAGE` from a list that holds images for several Windows releases.

### Vulnerability relationships

`(:CVE)-[:AFFECTS]->(asset)` means a scanner found the vulnerability on that asset:
an `Image`, `ComputeInstance`, `Function`, `Device`, `FilesystemSnapshot`, or
`PackageVersion`. A scanner that reports the image links the CVE to the image. A
scanner that reports a package version links the CVE to the package version, which
reaches the image through `DEPLOYED`. To find the CVEs on an image from both kinds
of scanner:

```cypher
MATCH (cve:CVE)-[:AFFECTS]->(:Image {_ont_digest: $digest})
RETURN cve._ont_cve_id
UNION
MATCH (cve:CVE)-[:AFFECTS]->(:PackageVersion)-[:DEPLOYED]->(:Image {_ont_digest: $digest})
RETURN cve._ont_cve_id
```

Some scanners label each per-asset finding `:CVE`, so the finding carries the edge
itself. AWS Inspector, Orca, SentinelOne, Semgrep, Sweet Security, and Wiz instead
keep one `:CVE` node per vulnerability, and each finding points to it with
`HAS_VULNERABILITY`. For these scanners, the ontology stage gives the `:CVE` node
one `AFFECTS` edge for each asset or package version that its findings affect.
The details of each detection, such as status, score, and fix, stay on the
finding:

```cypher
MATCH (cve:CVE)<-[:HAS_VULNERABILITY]-(finding)-[:AFFECTS]->(:Image {_ont_digest: $digest})
RETURN cve._ont_cve_id, finding
```

When you add a scanner, link the CVE to the software artifact that the scanner
names: an `Image`, a `FilesystemSnapshot`, or a `PackageVersion`. Running assets
already reach their artifact. Containers and functions reach theirs through
`RESOLVED_IMAGE`, instances through `SCANNED_AS`, and devices through
`(:PackageVersion)-[:DEPLOYED]->(:Device)`. So one edge on an image covers every
container that runs it. Link the CVE to a `ComputeInstance`, `Function`, or
`Device` only when the scanner names no artifact. For example, an agentless VM
scan or an endpoint agent reports the host itself.

AWS Inspector findings reach their resource through a finding set that many
resources share. For Inspector, the ontology stage links each CVE to every ECR
image and Lambda function whose current finding set reports it; the details of each
detection stay in the set. EC2 instances get no edge, because autoscaled fleets replace
most instances every day; read an instance's CVEs through its finding set. See
[Amazon Inspector](../aws/inspector.md). GitHub Dependabot alerts name a
repository, not an asset or package version, so their advisories have no `AFFECTS`
edge.

```{toctree}
config
schema
```
