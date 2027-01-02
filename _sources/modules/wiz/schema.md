<!-- Generated from the data model. Do not edit manually. -->

## Wiz Schema

```mermaid
graph LR
    WizFinding -- HAS_VULNERABILITY --> WizVulnerability
    WizTenant -- RESOURCE --> WizFinding
    WizTenant -- RESOURCE --> WizIssue
    WizTenant -- RESOURCE --> WizVulnerability
```

### WizFinding

A Wiz vulnerability finding, configuration finding, or detection.

Configuration findings, detections, and vulnerability findings without a CVE are labeled `:SecurityIssue`. A vulnerability finding is not itself labeled [`CVE`](#ontology-cve): the `WizVulnerability` it links to carries that label, so each CVE is one node. Earlier versions labeled CVE findings `:CVE`; the next complete, unfiltered sync of the tenant removes that label.

> **Conditional Labels**:
>
> - [`SecurityIssue`](#ontology-securityissue) (ontology label) when `is_security_issue` equals `true`. A cross-provider SecurityIssue resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Wiz finding ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Wiz finding was last seen. |
| actor_ids |  | Wiz actor IDs associated with the finding. |
| actor_names |  | Wiz actor names associated with the finding. |
| cloud_account_ids |  | Wiz cloud account IDs associated with the finding. |
| cloud_account_names |  | Wiz cloud account names associated with the finding. |
| cloud_organization_ids |  | Wiz cloud organization IDs associated with the finding. |
| cloud_organization_names |  | Wiz cloud organization names associated with the finding. |
| created_at |  | Timestamp when Wiz created the finding. |
| cve_description |  | Deprecated and always unset. Read `cve_description` on the finding's `WizVulnerability`. |
| cve_id | Yes | CVE ID of the finding's vulnerability. Unset when the vulnerability has no CVE. |
| cvss_severity |  | Deprecated and always unset. Read `cvss_severity` on the finding's `WizVulnerability`. |
| description |  | Wiz finding description. |
| detailed_name |  | Detailed vulnerability or finding name from Wiz. |
| detection_method |  | Wiz detection method for the finding. |
| exploitability_score |  | Deprecated and always unset. Read `exploitability_score` on the finding's `WizVulnerability`. |
| finding_type | Yes | Wiz finding family. |
| first_detected_at |  | Timestamp when Wiz first detected the finding. |
| first_seen_at |  | Timestamp when Wiz first saw the finding. |
| fixed_version |  | Fixed package or component version. |
| has_cisa_kev_exploit |  | Deprecated and always unset. Read `has_cisa_kev_exploit` on the finding's `WizVulnerability`. |
| has_cve |  | Deprecated and always unset. Read `has_cve` on the finding's `WizVulnerability`. |
| has_exploit |  | Deprecated and always unset. Read `has_exploit` on the finding's `WizVulnerability`. |
| impact_score |  | Deprecated and always unset. Read `impact_score` on the finding's `WizVulnerability`. |
| is_security_issue |  | Whether the finding is a non-CVE security issue. |
| last_detected_at |  | Timestamp when Wiz last detected the finding. |
| link |  | External reference URL for the finding. |
| location_path |  | Affected file or runtime path for the finding. |
| name | Yes | Wiz finding name. |
| origins |  | Wiz origins associated with the finding. |
| portal_url |  | Wiz portal URL for the finding. |
| project_ids | Yes | Wiz project IDs associated with the finding. |
| project_names |  | Wiz project names associated with the finding. |
| remediation |  | Wiz remediation guidance for the finding. |
| resolution_reason |  | Reason Wiz marked the finding resolved. |
| resolved_at |  | Timestamp when Wiz resolved the finding. |
| resource_cloud_platform |  | Cloud platform of the affected resource. |
| resource_external_id | Yes | Provider-native ID of the affected resource. |
| resource_id | Yes | Wiz ID of the affected resource. |
| resource_name |  | Name of the affected Wiz resource. |
| resource_native_type |  | Cloud-native type of the affected resource. |
| resource_region |  | Cloud region of the affected resource. |
| resource_status |  | Wiz status of the affected resource. |
| resource_type | Yes | Wiz type of the affected resource. |
| result | Yes | Wiz finding result. |
| rule_as_control |  | Whether Wiz treats the rule as a control. |
| rule_builtin |  | Whether the Wiz rule is built in. |
| rule_description |  | Wiz rule description associated with the finding. |
| rule_graph_id | Yes | Wiz graph rule ID associated with the finding. |
| rule_id | Yes | Wiz rule ID associated with the finding. |
| rule_name |  | Wiz rule name associated with the finding. |
| score |  | Score that Wiz reports for the finding. |
| severity | Yes | Wiz finding severity. |
| status | Yes | Wiz finding status. |
| subscription_external_id | Yes | Provider-native subscription ID for the affected resource. |
| subscription_id | Yes | Wiz subscription ID for the affected resource. |
| subscription_name |  | Subscription name for the affected resource. |
| target_external_id |  | External ID of the Wiz finding target. |
| target_object_provider_unique_id | Yes | Provider-unique ID of the Wiz finding target. |
| triggering_event_ids |  | Wiz triggering event IDs for the finding. |
| updated_at |  | Timestamp when Wiz last updated the finding. |
| vendor_severity | Yes | Vendor-reported severity for the finding. |
| version |  | Affected package or component version. |
| *_ont_first_seen* | Yes | Normalized field sourced from `first_seen_at`. |
| *_ont_severity* | Yes | Normalized field sourced from `severity`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized field sourced from `status`. |
| *_ont_title* | Yes | Normalized field sourced from `name`. |
| *_ont_type* | Yes | Normalized field sourced from `finding_type`. |

#### Relationships

- `(:WizFinding)-[:AFFECTS]->(:AWSEC2Image)`: Links a Wiz finding to the AMI it affects, matched on the AMI ID and region.

- `(:WizFinding)-[:AFFECTS]->(:AWSEC2Instance)`: Links a Wiz finding to the EC2 instance it affects, matched on the instance ARN.

- `(:WizFinding)-[:AFFECTS]->(:AWSLambda)`: Links a Wiz finding to the Lambda function it affects, matched on the function ARN.

- `(:WizFinding)-[:AFFECTS]->(:GCPInstance)`: Links a Wiz finding to the GCP instance it affects, matched on the instance's partial URI.

- `(:WizFinding)-[:AFFECTS]->(:Image)`: Links a Wiz finding to every synced copy of the container image it affects, matched on the image digest.

- `(:WizFinding)-[:HAS_VULNERABILITY]->(:WizVulnerability)`: Links a vulnerability finding to the vulnerability it reports.

- `(:WizFinding)-[:LINKED_TO]->(:CVE)`: Deprecated: use `HAS_VULNERABILITY`. Links a CVE finding to the `:CVE` node whose `id` is the bare CVE ID, such as a `CVE` node from the NVD module.

- `(:WizTenant)-[:RESOURCE]->(:WizFinding)`

### WizIssue

> **Ontology Mapping**: This node uses the ontology label [`SecurityIssue`](#ontology-securityissue).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Wiz issue ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Wiz issue was last seen. |
| control_description |  | Wiz control description associated with the issue. |
| control_id | Yes | Wiz control ID associated with the issue. |
| control_name |  | Wiz control name associated with the issue. |
| created_at |  | Timestamp when Wiz created the issue. |
| due_at |  | Wiz issue due timestamp. |
| issue_type | Yes | Wiz issue type. |
| name | Yes | Wiz issue name. |
| project_ids | Yes | Wiz project IDs associated with the issue. |
| project_names |  | Wiz project names associated with the issue. |
| resolution_recommendation |  | Wiz remediation guidance for the issue. |
| resolved_at |  | Timestamp when Wiz resolved the issue. |
| resource_cloud_platform |  | Cloud platform of the affected resource. |
| resource_external_id | Yes | Provider-native ID of the affected resource. |
| resource_id | Yes | Wiz ID of the affected resource. |
| resource_name |  | Name of the affected Wiz resource. |
| resource_native_type |  | Cloud-native type of the affected resource. |
| resource_type | Yes | Wiz type of the affected resource. |
| service_ticket_urls |  | Service ticket URLs associated with the issue. |
| severity | Yes | Wiz issue severity. |
| source_rule_id | Yes | Wiz source rule ID for the issue. |
| source_rule_name |  | Wiz source rule name for the issue. |
| status | Yes | Wiz issue status. |
| status_changed_at |  | Timestamp when the Wiz issue status last changed. |
| updated_at |  | Timestamp when Wiz last updated the issue. |
| *_ont_first_seen* | Yes | Normalized field sourced from `created_at`. |
| *_ont_severity* | Yes | Normalized field sourced from `severity`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized field sourced from `status`. |
| *_ont_title* | Yes | Normalized field sourced from `name`. |
| *_ont_type* | Yes | Normalized field sourced from `issue_type`. |

#### Relationships

- `(:WizTenant)-[:RESOURCE]->(:WizIssue)`

### WizTenant

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable Wiz tenant identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Wiz tenant was last seen. |
| graphql_url |  | Wiz GraphQL API endpoint used for this tenant. |

#### Relationships

- `(:WizTenant)-[:RESOURCE]->(:WizFinding)`

- `(:WizTenant)-[:RESOURCE]->(:WizIssue)`

- `(:WizTenant)-[:RESOURCE]->(:WizVulnerability)`: Scopes each vulnerability to the Wiz tenant that synced it.

### WizVulnerability

A vulnerability that Wiz reports in vulnerability findings.

Holds the advisory data that is the same for every finding of the vulnerability, so
each `WizFinding` stores only what is specific to one affected resource.
Labeled [`CVE`](#ontology-cve) when it has a CVE ID, so `CVEMetadata` enriches one node per CVE.

> **Conditional Labels**:
>
> - [`CVE`](#ontology-cve) (ontology label) when `has_cve` equals `true`. A cross-provider CVE resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | `WIZ\|<Wiz tenant ID>\|<vulnerability>`, where the vulnerability is its CVE ID, or its Wiz name when it has no CVE. The prefix keeps this node apart from other sources' `:CVE` nodes, which share the bare CVE ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp when this Wiz vulnerability was last seen. |
| cve_description |  | Description of the vulnerability. |
| cve_id | Yes | CVE ID of the vulnerability. Unset when the vulnerability has no CVE. |
| cvss_severity | Yes | CVSS severity of the vulnerability. |
| exploitability_score |  | CVSS exploitability subscore of the vulnerability. |
| has_cisa_kev_exploit |  | Whether Wiz reports the vulnerability in the CISA KEV catalog. |
| has_cve |  | `true` when the vulnerability has a CVE ID, so the node is labeled `:CVE`. |
| has_exploit |  | Whether Wiz reports a known exploit for the vulnerability. |
| impact_score |  | CVSS impact subscore of the vulnerability. |
| name | Yes | Wiz name of the vulnerability, such as a CVE ID or an advisory ID. |
| *_ont_base_severity* | Yes | Normalized field sourced from `cvss_severity`. |
| *_ont_cve_id* | Yes | Normalized field sourced from `cve_id`. |
| *_ont_description* |  | Normalized field sourced from `cve_description`. |
| *_ont_exploitability_score* | Yes | Normalized field sourced from `exploitability_score`. |
| *_ont_impact_score* | Yes | Normalized field sourced from `impact_score`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:WizVulnerability)-[:AFFECTS]->(:ComputeInstance)`: generated by analysis job `Ontology - WizVulnerability AFFECTS asset linking`.

- `(:WizVulnerability)-[:AFFECTS]->(:Function)`: generated by analysis job `Ontology - WizVulnerability AFFECTS asset linking`.

- `(:WizVulnerability)-[:AFFECTS]->(:Image)`: generated by analysis job `Ontology - WizVulnerability AFFECTS asset linking`.

- `(:WizFinding)-[:HAS_VULNERABILITY]->(:WizVulnerability)`: Links a vulnerability finding to the vulnerability it reports.

- `(:WizFinding)-[:LINKED_TO]->(:WizVulnerability)`: Deprecated: use `HAS_VULNERABILITY`. Links a CVE finding to the `:CVE` node whose `id` is the bare CVE ID, such as a `CVE` node from the NVD module.

- `(:WizTenant)-[:RESOURCE]->(:WizVulnerability)`: Scopes each vulnerability to the Wiz tenant that synced it.
