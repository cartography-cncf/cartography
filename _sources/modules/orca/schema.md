<!-- Generated from the data model. Do not edit manually. -->

## Orca Schema

```mermaid
graph LR
    OrcaOrganization -- RESOURCE --> OrcaAlert
    OrcaOrganization -- RESOURCE --> OrcaPackage
    OrcaOrganization -- RESOURCE --> OrcaVulnerability
    OrcaOrganization -- RESOURCE --> OrcaVulnerabilityFinding
    OrcaVulnerabilityFinding -- AFFECTS --> OrcaPackage
    OrcaVulnerabilityFinding -- HAS_VULNERABILITY --> OrcaVulnerability
```

### OrcaAlert

A security issue reported by Orca, excluding closed and dismissed alerts.

After a complete sync, cleanup removes alerts that were closed or dismissed since
the previous sync. A reopened alert returns on the next sync.

> **Ontology Mapping**: This node uses the ontology label [`SecurityIssue`](#ontology-securityissue).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable organization-scoped identifier for the Orca alert. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Orca alert was last seen. |
| alert_type | Yes | Orca alert type. |
| category | Yes | Orca alert category. |
| console_url |  | URL for the alert in the Orca console. |
| created_at |  | Timestamp when Orca created the alert. |
| cve_ids |  | CVE identifiers referenced by the alert. |
| details |  | Detailed explanation of the security issue from Orca. |
| last_seen |  | Timestamp when Orca most recently observed the alert. |
| orca_id | Yes | Raw Orca AlertId value. |
| orca_score |  | Contextual risk score assigned to the alert by Orca. |
| organization_id | Yes | Identifier of the Orca organization that owns this alert. |
| severity | Yes | Raw Orca alert severity. |
| status | Yes | Raw Orca alert workflow status. |
| target_arn | Yes | Amazon Resource Name associated with the alert target. |
| target_cloud_account_id | Yes | Provider-native account, subscription, or project identifier associated with the alert target. |
| target_cloud_provider | Yes | Cloud provider associated with the alert target. |
| target_name |  | Display name reported for the alert target. |
| target_orca_asset_unique_id | Yes | Orca AssetUniqueId associated with the alert target. |
| target_orca_inventory_id | Yes | Orca inventory identifier associated with the alert target. |
| target_provider_id | Yes | Provider-native identifier associated with the alert target. |
| target_region |  | Cloud region associated with the alert target. |
| target_type |  | Orca resource type reported for the alert target. |
| title |  | Human-readable Orca alert title. |
| *_ont_first_seen* | Yes | Normalized field sourced from `created_at`. |
| *_ont_severity* | Yes | Normalized field sourced from `severity`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized field sourced from `status`. |
| *_ont_title* | Yes | Normalized field sourced from `title`. |
| *_ont_type* | Yes | Normalized field sourced from `alert_type`. |

#### Relationships

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaAlert)`: Links an Orca organization to one of its alerts.

### OrcaOrganization

An Orca organization whose security findings are ingested by Cartography.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable Orca organization identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Orca organization was last seen. |
| api_url |  | Regional Orca API base URL used for this organization. |
| name |  | Display name of the Orca organization. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaAlert)`: Links an Orca organization to one of its alerts.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaPackage)`: Links an Orca organization to a package found on one of its assets.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaVulnerability)`: Links an Orca organization to a vulnerability found on one of its assets.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaVulnerabilityFinding)`: Links an Orca organization to one of its vulnerability findings.

### OrcaPackage

A package version that Orca reports as installed on a vulnerable asset.

Each vulnerable package with a package URL becomes an `OrcaPackage`. The ontology
packages sync maps it to a `PackageVersion`, so the finding also `AFFECTS` the
canonical package version that other scanners report.

> **Ontology Projection**: `OrcaPackage` contributes data to canonical [`PackageVersion`](#ontology-packageversion) nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Organization ID and normalized package ID, joined by `\|`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Package name from the purl. |
| normalized_id | Yes | Normalized package ID, `{type}\|{namespace/}{name}\|{version}`, shared with PackageVersion. |
| purl |  | Package URL that Orca reports for the installed package. |
| type |  | Package ecosystem from the purl, such as npm, maven, or deb. |
| version |  | Package version from the purl. |

#### Relationships

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:OrcaPackage)`: Links an Orca vulnerability finding to the vulnerable package it names.

- `(:PackageVersion)-[:DETECTED_AS]->(:OrcaPackage)`: A canonical package version was detected as an Orca package.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaPackage)`: Links an Orca organization to a package found on one of its assets.

### OrcaVulnerability

A vulnerability that Orca reports in vulnerability findings.

Holds the data that is the same for every finding of the vulnerability, so each
`OrcaVulnerabilityFinding` stores only what is specific to one affected asset and
package. Orca's CVSS score, severity, vector, and source link come from the
affected package's distribution, and its EPSS values can differ between findings,
so those stay on the finding.
Labeled [`CVE`](#ontology-cve) when its identifier is a CVE, so `CVEMetadata`
enriches one node per CVE.

> **Conditional Labels**:
>
> - [`CVE`](#ontology-cve) (ontology label) when `has_cve` equals `true`. A cross-provider CVE resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Organization-scoped identifier of the vulnerability, `orca:<organization id>:cve:<CVE ID>`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Orca vulnerability was last seen. |
| cisa_kev |  | Whether Orca reports the CVE in the CISA KEV catalog. |
| cve_id | Yes | CVE identifier of the vulnerability. |
| description |  | Description of the vulnerability from Orca. |
| has_cve |  | `true` when the identifier is a CVE, so the node is labeled `:CVE`. |
| has_exploit |  | Whether Orca reports a known exploit for the CVE. |
| trending |  | Whether Orca identifies the vulnerability as trending. |
| *_ont_cve_id* | Yes | Normalized field sourced from `cve_id`. |
| *_ont_description* |  | Normalized field sourced from `description`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:OrcaVulnerability)-[:AFFECTS]->(:ComputeInstance)`: generated by analysis job `Ontology - OrcaVulnerability AFFECTS asset linking`.

- `(:OrcaVulnerability)-[:AFFECTS]->(:Function)`: generated by analysis job `Ontology - OrcaVulnerability AFFECTS asset linking`.

- `(:OrcaVulnerability)-[:AFFECTS]->(:PackageVersion)`: generated by analysis job `Ontology - OrcaVulnerability AFFECTS asset linking`.

- `(:OrcaVulnerabilityFinding)-[:HAS_VULNERABILITY]->(:OrcaVulnerability)`: Links an Orca vulnerability finding to the vulnerability it reports.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaVulnerability)`: Links an Orca organization to a vulnerability found on one of its assets.

### OrcaVulnerabilityFinding

A CVE occurrence that Orca reports on one asset and package.

The finding keeps Orca's exact Orca and provider target identifiers, because
Cartography doesn't ingest Orca Inventory. It links with `AFFECTS` to the AWS EC2
instance, Lambda function, or AMI that its provider identifier names exactly, when
Cartography has synced that asset, and to the `OrcaPackage` it names.

The finding is not itself labeled [`CVE`](#ontology-cve): the `OrcaVulnerability`
it links to with `HAS_VULNERABILITY` carries that label, so each CVE is one node
per organization.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable organization-scoped identifier for the vulnerability occurrence. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Orca vulnerability finding was last seen. |
| base_score |  | CVSS base score reported by Orca. |
| base_severity | Yes | Raw CVSS base severity reported by Orca. |
| cisa_kev |  | Deprecated and always unset. Read `cisa_kev` on the finding's `OrcaVulnerability`. |
| cpe | Yes | Common Platform Enumeration identifier for the affected package. |
| cve_id | Yes | CVE identifier of the finding's `OrcaVulnerability`. |
| cvss_source |  | Source authority for the CVSS assessment. |
| description |  | Deprecated and always unset. Read `description` on the finding's `OrcaVulnerability`. |
| epss_percentile |  | EPSS percentile reported by Orca. |
| epss_probability |  | EPSS exploitation probability reported by Orca. |
| first_seen |  | Timestamp when Orca first observed the vulnerability on the asset. |
| has_exploit |  | Deprecated and always unset. Read `has_exploit` on the finding's `OrcaVulnerability`. |
| orca_id | Yes | Raw Orca occurrence identifier, when the API supplies one. |
| organization_id | Yes | Identifier of the Orca organization that owns this vulnerability finding. |
| package_base_id_uuid |  | Raw base_id_uuid supplied on the related package object; retained as provenance but not used as package identity. |
| package_id | Yes | Stable Orca identifier for the installed package, when supplied. |
| package_name | Yes | Name of the affected installed package. |
| package_version |  | Installed version of the affected package. |
| patch_available |  | Whether Orca reports that a patch is available. |
| purl | Yes | Package URL identifying the affected package version. |
| references |  | Reference URLs associated with the vulnerability. |
| source_package |  | Source package from which the installed package was built. |
| target_arn | Yes | Amazon Resource Name associated with the vulnerability target. |
| target_cloud_account_id | Yes | Provider-native account, subscription, or project identifier associated with the vulnerability target. |
| target_cloud_provider | Yes | Cloud provider associated with the vulnerability target. |
| target_name |  | Display name reported for the vulnerability target. |
| target_orca_asset_unique_id | Yes | Orca AssetUniqueId associated with the vulnerability target. |
| target_orca_inventory_id | Yes | Orca inventory identifier associated with the vulnerability target. |
| target_provider_id | Yes | Provider-native identifier associated with the vulnerability target. |
| target_region |  | Cloud region associated with the vulnerability target. |
| target_type |  | Orca resource type reported for the vulnerability target. |
| trending |  | Deprecated and always unset. Read `trending` on the finding's `OrcaVulnerability`. |
| upstream_disposition |  | Upstream package maintainer disposition reported by Orca. |
| vector_string |  | CVSS vector string reported by Orca. |

#### Relationships

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:AWSEC2Image)`: Links an Orca vulnerability finding to the AMI it affects, matched on the AMI ID and region.

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:AWSEC2Instance)`: Links an Orca vulnerability finding to the EC2 instance it affects, matched on the instance ARN.

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:AWSLambda)`: Links an Orca vulnerability finding to the Lambda function it affects, matched on the function ARN.

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:OrcaPackage)`: Links an Orca vulnerability finding to the vulnerable package it names.

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:PackageVersion)`: An Orca vulnerability finding affects a canonical package version.

- `(:OrcaVulnerabilityFinding)-[:HAS_VULNERABILITY]->(:OrcaVulnerability)`: Links an Orca vulnerability finding to the vulnerability it reports.

- `(:OrcaOrganization)-[:RESOURCE]->(:OrcaVulnerabilityFinding)`: Links an Orca organization to one of its vulnerability findings.
