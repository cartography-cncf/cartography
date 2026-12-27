# Amazon Inspector

Cartography stores every Amazon Inspector finding in one shape. Each resource that
Inspector reports on gets one findings node, which points at one
`AWSInspectorFindingSet`. The set contains the `AWSInspectorFindingContent` nodes that
the resource shares with other resources:

```cypher
(:AWSAccount)-[:MEMBER]->(findings)
(findings)-[:HAS_FINDING_SET]->(:AWSInspectorFindingSet)
(:AWSInspectorFindingSet)-[:CONTAINS]->(:AWSInspectorFindingContent)
(:AWSInspectorFindingContent)-[:HAS_VULNERABILITY]->(:AWSInspectorVulnerability)
(:AWSInspectorFindingContent)-[:HAS]->(:AWSInspectorPackage)
```

The findings node depends on the type of resource:

| Resource | Findings node | Links to |
|---|---|---|
| EC2 instance | `AWSInspectorInstanceFindings` | `AWSEC2Instance` |
| ECR container image | `AWSInspectorImageFindings` | `AWSECRImage`, by digest, and its `AWSECRRepository` |
| Lambda function | `AWSInspectorFunctionFindings` | `AWSLambda` |
| ECR repository | `AWSInspectorResourceFindings` | `AWSECRRepository` |
| Any other resource, such as a code repository | `AWSInspectorResourceFindings` | Nothing; `resourcetype` names the type |

Each findings node links to its resource with `AFFECTS`. It exists even when
Cartography has not synced the resource, and links to it once it has.

Earlier versions stored each finding as an `AWSInspectorFinding` node. To update queries
written for that shape, see [Migrate queries from AWSInspectorFinding](#migrate-queries-from-awsinspectorfinding).

## Vulnerabilities and CVEs

Each package vulnerability that Inspector reports is one `AWSInspectorVulnerability`
node. It holds the advisory data that is the same for every finding of the vulnerability:
the description, reference URLs, and the vendor and NVD CVSS entries.

```cypher
(:AWSInspectorFindingContent)-[:HAS_VULNERABILITY]->(:AWSInspectorVulnerability)
(:CVEMetadata)-[:ENRICHES]->(:AWSInspectorVulnerability:CVE)
(:AWSInspectorVulnerability:CVE)-[:AFFECTS]->(:Image|Function)
```

Cartography labels a vulnerability `:CVE` only when its identifier is a CVE. Inspector
also reports GHSA and ALAS advisories; those vulnerabilities have no `cve_id` and no
`:CVE` label. A query on `:CVE` returns each Inspector CVE once, not once per affected
resource.

The [ontology](../ontology/index.md) sync gives each Inspector CVE one `AFFECTS` edge
for each ECR image and Lambda function whose current finding set reports it. The edge
holds no finding data; read the details of each detection from the set. EC2 instances
get no edge: autoscaled fleets replace most of their instances every day, so the edges
would be rewritten daily. Read an instance's CVEs through its set.

### Read the CVEs that affect a resource

For an image or a function, use the ontology edge when the ontology sync runs:

```cypher
MATCH (cve:AWSInspectorVulnerability:CVE)-[:AFFECTS]->(:AWSECRImage {id: $digest})
RETURN cve.cve_id
```

For a function, replace `AWSECRImage {id: $digest}` with `AWSLambda {id: $function_arn}`.

For an EC2 instance, without the ontology sync, or to read the findings' details too, go
through the resource's current set:

```cypher
MATCH (:AWSEC2Instance {id: $instance_id})<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
      -[:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[:CONTAINS]->(f:AWSInspectorFindingContent)
      -[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id, f.severity
```

For an image, a function, or a repository, match the findings node from the table in
[Amazon Inspector](#amazon-inspector) instead of `AWSInspectorInstanceFindings`.

## Packages

Each vulnerable package that Inspector reports is one `AWSInspectorPackage` node. Its
ID starts with Inspector's package manager and, for an operating system package, the
distribution, such as `OS|amazon|openssl|1:1.0.2k-24.amzn2.X86_64` or
`PIP|requests|2.28.0`. Packages from different ecosystems or distributions never share a
node. The same build on two releases of one distribution, such as Debian 11 and 12,
shares one, as it shares one `PackageVersion`.

When Cartography recognizes the package manager, the package also gets a package URL in
`purl`. An operating system package needs the platform of the affected EC2 instance or
ECR image, such as `AMAZON_LINUX_2023` or `DEBIAN_12`, to name its distribution. The
ontology packages sync maps each package with a package URL to a `PackageVersion`, the
same node that Trivy, Syft, and other scanners report the package as:

```cypher
(:PackageVersion)-[:DETECTED_AS]->(:AWSInspectorPackage)
```

To find the package versions a finding affects, follow its packages:

```cypher
MATCH (f:AWSInspectorFindingContent)-[:HAS]->(:AWSInspectorPackage)
      <-[:DETECTED_AS]-(pv:PackageVersion)
RETURN f.vulnerabilityid, pv.id
```

## Finding sets

Inspector reports one finding per resource and vulnerability, and many resources report
almost the same findings. Instances launched from the same AMI report almost the same
findings, builds of an image report the findings of the packages they have in common,
and autoscaled fleets replace instances daily. Finding sets store the data that many
resources share once:

- An `AWSInspectorFindingContent` is everything in a finding that does not depend on the
  resource. `type` is `PACKAGE_VULNERABILITY`, `NETWORK_REACHABILITY`, or
  `CODE_VULNERABILITY`, and the content holds that type's details:
  - A package vulnerability: the vulnerability, packages, Inspector score, severity,
    status, and fix and exploit availability. Each package's fix, remediation, and file
    path are on the `HAS` relationship to the package.
  - A network reachability finding: `protocol`, `portrange`, and `networkpath`, the IDs
    of the gateways, security groups, and other components on the path, without the
    instance and its network interface. Cartography labels it `SecurityIssue`, not
    `CVE`.
  - A code vulnerability: `description`, `detectorname`, `ruleid`, `cwes`, `filepath`,
    `startline`, and `endline`.
- An `AWSInspectorFindingSet` is a distinct group of contents that one or more resources
  report. Each content has one or more slots in the set, one per finding that reports it.
  The `CONTAINS` relationship lists them in `slots`.
- The `HAS_FINDING_SET` relationship holds the resource's own findings as lists that line
  up with the set's slots. Entry `k` of `finding_ids`, `first_observed_at_ms`,
  `last_observed_at_ms`, and `updated_at_ms` belongs to slot `k`. The times are
  Inspector's own, in epoch milliseconds. For an image, entry `k` of
  `source_layer_hashes` lists the image layers that hold the finding's packages: a build
  that installs packages writes them into a layer of its own, so the layer stays with
  the image rather than the shared content.

When a fleet replaces an instance, or a repository gets a new build, the sync adds one
findings node and links it to a set that usually exists already. Cleanup deletes the
findings node of a resource that Inspector no longer reports. Sets and contents change
only when the findings themselves change.

### Read one row per finding

The following query returns one row per instance and finding, with the finding's ARN
and times:

```cypher
MATCH (fi:AWSInspectorInstanceFindings)-[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent)
UNWIND c.slots AS k
RETURN fi.instanceid AS instance, f.type AS type, f.name AS title,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn,
       datetime({epochMillis: o.first_observed_at_ms[k]}) AS first_observed_at
```

For images, match `AWSInspectorImageFindings` and return `fi.imagedigest` and
`o.source_layer_hashes[k]`. For functions, match `AWSInspectorFunctionFindings` and
return `fi.functionarn`.

Keep the `s.id = fi.finding_set_id` condition. When a resource's findings change, it
moves to another set. Until cleanup runs, the resource also keeps its previous
`HAS_FINDING_SET` relationship, which still holds the findings that set had.

## Migrate queries from AWSInspectorFinding

Queries that read `AWSInspectorFinding` nodes must change. Apply these rules in order.

1. **Reach the findings through the resource's set.** Replace the finding match. For
   example, for EC2 instances:

   ```cypher
   // Before
   MATCH (f:AWSInspectorFinding)-[:AFFECTS]->(i:AWSEC2Instance)
   // After
   MATCH (i:AWSEC2Instance)<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
         -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
   WHERE s.id = fi.finding_set_id
   MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent)
   UNWIND c.slots AS k
   ```

   For other resources, use the findings node and target from the table in
   [Amazon Inspector](#amazon-inspector). Keep a `type` filter on `f` where the query
   had one. To include resources that Cartography has not synced, start from `fi` and
   leave out the resource match.

2. **Read finding properties from where they are now.**

   | Property on `AWSInspectorFinding` | Read it from |
   |---|---|
   | `name`, `type`, `status`, `severity`, `cvssscore`, `cvssvector`, `vulnerabilityid`, `cve_id`, `vendorseverity`, `vulnerablepackageids`, `fixavailable`, `exploitavailable`, `lastknownexploitat`, `epss_score_inspector`, `protocol`, `portrange`, `portrangebegin`, `portrangeend` | `f`, the `AWSInspectorFindingContent` |
   | `instanceid`, `ecrimageid`, `ecrrepositoryid`, `awsaccount`, `region` | `fi`: `instanceid` on `AWSInspectorInstanceFindings`; `imagedigest` on `AWSInspectorImageFindings`, which also has the image's `repositoryarn`; `ecrrepositoryarn` on the `AWSInspectorResourceFindings` of a repository; `awsaccount` and `region` on every findings node |
   | `id`, `arn` | `o.finding_arn_prefix + o.finding_ids[k]` |
   | `firstobservedat` | `o.first_observed_at_ms[k]`, in epoch milliseconds |
   | `updatedat` | `o.updated_at_ms[k]`, in epoch milliseconds |
   | `description` | Package vulnerabilities: the `AWSInspectorVulnerability`, `(f)-[:HAS_VULNERABILITY]->(v)`. Code vulnerabilities: `f`. Network reachability findings: not stored, because it names the instance; read `f.protocol`, `f.portrange`, and `f.networkpath`. |
   | `referenceurls`, `source`, `sourceurl`, and the vendor CVSS and date properties | The `AWSInspectorVulnerability` |

3. **Keep package joins on the content.** `(f)-[:HAS]->(p:AWSInspectorPackage)` and its
   `fixedinversion`, `remediation`, and `filepath` are unchanged with `f` bound to the
   content. An image package's layer moved from `sourcelayerhash` on that relationship to
   `o.source_layer_hashes[k]`.

4. **Use Inspector's first-observed time for SLAs.** `o.first_observed_at_ms[k]` replaces
   the `firstseen` of the finding's `AFFECTS` relationship. `AFFECTS.firstseen` recorded
   when Cartography created the relationship and restarted whenever the finding node was
   recreated. Inspector's time does not restart, but it can be earlier than the
   Cartography time it replaces, so compare both on a test graph before you switch an
   SLA report.

5. **Find a finding by ARN.** Take the finding ID after `finding/` and match it on the
   current set's relationship. Add the account or region from the ARN to narrow the scan.

   ```cypher
   MATCH (fi)-[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
   WHERE s.id = fi.finding_set_id AND $finding_id IN o.finding_ids
   RETURN fi
   ```

6. **Use the resource's sync time for the scan time.** `AFFECTS.lastupdated` becomes
   `fi.lastupdated`.

7. **Count findings as rows after `UNWIND c.slots`.** A content node can stand for many
   resources and many slots, so count rows, not content nodes.

8. **Count an image once.** An image pushed to two repositories has one
   `AWSInspectorImageFindings` per repository, as it had one finding per repository
   before. To count each image once, count `DISTINCT fi.imagedigest`.

9. **Write your own per-finding properties to a node you own.** A property set on a
   content node applies to every resource and slot that shares the content, and a sync
   that changes the content leaves it behind. Write data that depends only on the
   vulnerability and package to the content, and reapply it after each sync. Key data
   that depends on the resource by finding ARN on a node that you create.

### Example: the CVEs that affect each resource type

```cypher
// Before: EC2 instance
MATCH (f:AWSInspectorFinding)-[:AFFECTS]->(:AWSEC2Instance {id: $instance_id})
MATCH (f)-[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id

// After: EC2 instance
MATCH (:AWSEC2Instance {id: $instance_id})<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
      -[:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[:CONTAINS]->(:AWSInspectorFindingContent)
      -[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id

// Before: ECR image
MATCH (f:AWSInspectorFinding)-[:AFFECTS]->(:AWSECRImage {id: $digest})
MATCH (f)-[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id

// After: ECR image
MATCH (cve:AWSInspectorVulnerability:CVE)-[:AFFECTS]->(:AWSECRImage {id: $digest})
RETURN cve.cve_id

// After: Lambda function. Earlier versions did not link these findings to the function.
MATCH (cve:AWSInspectorVulnerability:CVE)-[:AFFECTS]->(:AWSLambda {id: $function_arn})
RETURN cve.cve_id

// Before: ECR repository
MATCH (f:AWSInspectorFinding)-[:AFFECTS]->(:AWSECRRepository {id: $repository_arn})
MATCH (f)-[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id

// After: ECR repository, its own findings and its images' findings
MATCH (:AWSECRRepository {id: $repository_arn})<-[:AFFECTS]-(fi)
      -[:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[:CONTAINS]->(:AWSInspectorFindingContent)
      -[:HAS_VULNERABILITY]->(cve:AWSInspectorVulnerability:CVE)
RETURN DISTINCT cve.cve_id
```

### Example: open ports on an instance

```cypher
// Before
MATCH (f:AWSInspectorFinding {type: 'NETWORK_REACHABILITY'})
      -[:AFFECTS]->(:AWSEC2Instance {id: $instance_id})
RETURN f.protocol, f.portrange, f.severity, f.arn

// After
MATCH (:AWSEC2Instance {id: $instance_id})<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
      -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {type: 'NETWORK_REACHABILITY'})
UNWIND c.slots AS k
RETURN f.protocol, f.portrange, f.severity, f.networkpath,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn
```

### Example: code findings on a function or code repository

Earlier versions did not link code findings to their function or repository, so a query
reached them only through the account.

```cypher
// Before
MATCH (:AWSAccount {id: $account_id})-[:RESOURCE]->
      (f:AWSInspectorFinding {type: 'CODE_VULNERABILITY'})
RETURN f.name, f.severity, f.description, f.arn

// After: a Lambda function
MATCH (:AWSLambda {id: $function_arn})<-[:AFFECTS]-(fi:AWSInspectorFunctionFindings)
      -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {type: 'CODE_VULNERABILITY'})
UNWIND c.slots AS k
RETURN f.name, f.severity, f.description, f.ruleid, f.cwes, f.filepath, f.startline,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn

// After: every code repository
MATCH (fi:AWSInspectorResourceFindings {resourcetype: 'CODE_REPOSITORY'})
      -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {type: 'CODE_VULNERABILITY'})
UNWIND c.slots AS k
RETURN fi.id AS repository, f.name, f.severity, f.ruleid, f.filepath, f.startline,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn
```

### Example: open findings of every type in an account

Start from the account's finding sets to read every resource type at once. Accounts can
share a set, so also match the findings node to the account. Each slot is one finding, so
`sum(size(c.slots))` counts findings without expanding them:

```cypher
// Before
MATCH (:AWSAccount {id: $account_id})-[:RESOURCE]->(f:AWSInspectorFinding {status: 'ACTIVE'})
RETURN f.type AS type, f.severity AS severity, count(f) AS findings
ORDER BY type, severity

// After
MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(s:AWSInspectorFindingSet)
      <-[:HAS_FINDING_SET]-(fi)<-[:RESOURCE]-(a)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {status: 'ACTIVE'})
RETURN f.type AS type, f.severity AS severity, sum(size(c.slots)) AS findings
ORDER BY type, severity
```

To count each resource's findings, also return `fi.id`, Inspector's ID of the resource,
which every findings node has.

### Example: a remediation SLA report

```cypher
// Before
MATCH (i:AWSEC2Instance {id: $instance_id})
MATCH (f:AWSInspectorFinding {type: 'PACKAGE_VULNERABILITY', status: 'ACTIVE'})-[a:AFFECTS]->(i)
OPTIONAL MATCH (f)-[h:HAS]->(:AWSInspectorPackage)
RETURN f.vulnerabilityid AS vulnerability, f.severity AS severity,
       f.description AS description, f.arn AS finding_arn,
       collect(h.fixedinversion) AS fixed_versions, a.firstseen AS first_seen_ms

// After
MATCH (i:AWSEC2Instance {id: $instance_id})<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
      -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {status: 'ACTIVE'})
      -[:HAS_VULNERABILITY]->(v:AWSInspectorVulnerability)
UNWIND c.slots AS k
OPTIONAL MATCH (f)-[h:HAS]->(:AWSInspectorPackage)
RETURN f.vulnerabilityid AS vulnerability, f.severity AS severity,
       v.description AS description,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn,
       collect(h.fixedinversion) AS fixed_versions,
       o.first_observed_at_ms[k] AS first_seen_ms
```

### Example: CVEs on the nodes of each EKS cluster

Instances that share a set share its findings, so this query groups nodes by set before
it expands the findings:

```cypher
MATCH (eks:AWSEKSCluster)-[:MAPS_TO]->(:KubernetesCluster)-[:RESOURCE]->(n:KubernetesNode)
      -[:IS_INSTANCE]->(:AWSEC2Instance)<-[:AFFECTS]-(fi:AWSInspectorInstanceFindings)
      -[:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
OPTIONAL MATCH (p:KubernetesPod {status_phase: 'Running'})-[:RUNS_ON]->(n)
WITH eks, s, n, count(DISTINCT p) AS pods
WITH eks, s, count(n) AS nodes, sum(pods) AS pods
MATCH (s)-[:CONTAINS]->(f:AWSInspectorFindingContent {status: 'ACTIVE'})
      -[:HAS_VULNERABILITY]->(v:AWSInspectorVulnerability:CVE)
WITH eks, s, v, nodes, pods,
     max(CASE f.severity WHEN 'CRITICAL' THEN 4 WHEN 'HIGH' THEN 3
                         WHEN 'MEDIUM' THEN 2 WHEN 'LOW' THEN 1 ELSE 0 END) AS severity
RETURN eks.arn AS cluster, eks.name AS cluster_name, v.cve_id AS cve,
       max(severity) AS severity, sum(nodes) AS affected_nodes,
       sum(pods) AS running_pods
ORDER BY cluster, severity DESC, running_pods DESC
```

### Example: the CVEs in each repository's images

```cypher
// Before
MATCH (repo:AWSECRRepository {name: $repository})-[:REPO_IMAGE]->(:AWSECRRepositoryImage)
      -[:IMAGE]->(img:AWSECRImage)
MATCH (f:AWSInspectorFinding {type: 'PACKAGE_VULNERABILITY', status: 'ACTIVE'})
      -[:AFFECTS]->(img)
MATCH (f)-[:HAS_VULNERABILITY]->(v:AWSInspectorVulnerability:CVE)
OPTIONAL MATCH (f)-[h:HAS]->(:AWSInspectorPackage)
RETURN img.id AS digest, v.cve_id AS cve, f.severity AS severity, f.arn AS finding_arn,
       f.firstobservedat AS first_observed_at, collect(h.fixedinversion) AS fixed_versions

// After
MATCH (repo:AWSECRRepository {name: $repository})<-[:AFFECTS]-(fi:AWSInspectorImageFindings)
      -[o:HAS_FINDING_SET]->(s:AWSInspectorFindingSet)
WHERE s.id = fi.finding_set_id
MATCH (s)-[c:CONTAINS]->(f:AWSInspectorFindingContent {status: 'ACTIVE'})
      -[:HAS_VULNERABILITY]->(v:AWSInspectorVulnerability:CVE)
UNWIND c.slots AS k
OPTIONAL MATCH (f)-[h:HAS]->(:AWSInspectorPackage)
RETURN fi.imagedigest AS digest, v.cve_id AS cve, f.severity AS severity,
       o.finding_arn_prefix + o.finding_ids[k] AS finding_arn,
       datetime({epochMillis: o.first_observed_at_ms[k]}) AS first_observed_at,
       collect(h.fixedinversion) AS fixed_versions
```

Earlier versions took `ecrimageid` from the third `/`-separated part of Inspector's
resource ID. When a repository name contains `/`, that part is a piece of the repository
name, so those findings never linked to their `AWSECRImage`. `fi.imagedigest` is the
image's digest for every repository.

## Skip findings on images that nobody runs

Inspector reports findings on every ECR image that it monitors, which can include
thousands of old builds that no workload runs. To sync findings on an ECR image only when
an Amazon ECS task or Amazon EKS pod used the image recently, set
`--aws-inspector-ecr-in-use-days`, or `aws_inspector_ecr_in_use_days` in `Config`:

```bash
cartography --neo4j-uri bolt://localhost:7687 --aws-inspector-ecr-in-use-days 30
```

With this option, Cartography skips the findings on an image that ECS or EKS last used
more than that many days ago, or never used. Findings on other resources, such as EC2
instances and Lambda functions, are unaffected. The sync's cleanup deletes the findings
it skipped from the graph.

Keep the following in mind when you choose a window:

- Inspector updates an image's in-use data once a day, and records an image's first
  use up to 36 hours after it, so the window must be at least 2 days.
- Only ECS tasks and EKS pods count as use, including those on AWS Fargate. Inspector
  records no use of an image that runs elsewhere, such as on Kubernetes that you run on
  EC2 yourself, or of a multi-architecture image, so Cartography skips those images'
  findings.
- The findings on a newly pushed image appear after a workload runs it and Inspector
  records the use.

## Upgrade an existing graph

The sync no longer writes `AWSInspectorFinding` nodes. When the Inspector sync of an
account reads every region, it deletes the ones that earlier versions left under that
account. A sync that skips a region keeps them, as cleanup keeps that account's other
nodes, because they can be the only copy of that region's findings. A sync spends at most 30 minutes on these deletes in all, however many of
its accounts hold them. When time runs out, it logs a warning, and the next sync
continues. A graph on Neo4j Aura deletes about 180 of these nodes a second, so a sync
deletes about 320,000. To change the time, set
`cartography.intel.aws.inspector.LEGACY_FINDINGS_DRAIN_SECONDS` before the sync runs.

To delete millions of nodes at once instead, run the following statement with an
implicit transaction, such as `:auto` in Neo4j Browser or `cypher-shell`. It deletes the
nodes of every account, which no version writes anymore:

```cypher
:auto MATCH (f:AWSInspectorFinding)
CALL (f) { DETACH DELETE f } IN TRANSACTIONS OF 5000 ROWS
```
