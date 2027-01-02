<!-- Generated from the data model. Do not edit manually. -->

## Ontology Schema

The ontology combines dedicated abstract nodes with semantic labels applied directly to provider-specific nodes.

Canonical relationship constraints validate the names and directions of existing relationships. They do not create relationships and are not inherited onto concrete node schemas.

Expected (materialized) ontology edges are relationships actually produced under ontology labels by models, matchlinks, analysis jobs, or catalogs. Concrete nodes that carry a semantic endpoint inherit those edges in their schema view, with the far endpoint kept semantic.

```mermaid
graph LR
    AIModel -- BASED_ON --> AIModel
    AIModel -- CUSTOM --> AIModel
    AIModel -- DETECTED_IN --> CodeRepository
    AIModel -- DETECTED_IN --> Image
    AIModel -- EXPOSES_TOOL --> AIModel
    AIModel -- HAS_EXECUTION_ROLE --> PermissionRole
    AIModel -- REFERENCES_ARTIFACTS_IN --> ObjectStorage
    AIModel -- STORED_IN --> ObjectStorage
    AIModel -- TRAINED_FROM --> ObjectStorage
    AIModel -- USES_MODEL --> AIModel
    AIModel -- USES_TOOL --> AIModel
    APIKey -- ASSUMES --> PermissionRole
    APIKey -- CAN_ACCESS --> CodeRepository
    APIKey -- OWNED_BY --> ServiceAccount
    APIKey -- OWNED_BY --> UserAccount
    APIKey -- RESTRICTED_TO --> PermissionRole
    APIKey -- SCOPED_TO --> AIModel
    APIKey -- SCOPED_TO --> Tenant
    BbotIPAddress -- MATCHES_PUBLIC_IP --> PublicIP
    BlockStorage -- ATTACHED_TO --> ComputeInstance
    BlockStorage -- HAS --> Snapshot
    BlockStorage -- TAGGED --> Tag
    CICDPipeline -- ASSUMES --> PermissionRole
    CICDPipeline -- REFERENCES_SECRET --> Secret
    CVE -- AFFECTS --> ComputeInstance
    CVE -- AFFECTS --> Device
    CVE -- AFFECTS --> FilesystemSnapshot
    CVE -- AFFECTS --> Function
    CVE -- AFFECTS --> Image
    CVE -- AFFECTS --> PackageVersion
    CVE -- LINKED_TO --> SecurityIssue
    CodeRepository -- ASSUMED_ROLE_WITH_WEB_IDENTITY --> PermissionRole
    CodeRepository -- HAS_PACKAGE --> ContainerRegistry
    CodeRepository -- HAS_SECRET --> Secret
    CodeRepository -- HAS_WORKFLOW --> CICDPipeline
    CodeRepository -- MEMBER_OF --> UserGroup
    CodeRepository -- OWNER --> Tenant
    CodeRepository -- OWNER --> UserAccount
    CodeRepository -- RESOURCE --> CICDPipeline
    ComputeCluster -- HAS_SERVICE --> ComputeService
    ComputeCluster -- HAS_TASK --> ComputePod
    ComputeCluster -- LABELED --> Tag
    ComputeCluster -- MAPS_TO --> ComputeCluster
    ComputeCluster -- RESOURCE --> ComputeNamespace
    ComputeCluster -- RESOURCE --> ComputePod
    ComputeCluster -- RESOURCE --> ComputeService
    ComputeCluster -- RESOURCE --> Container
    ComputeCluster -- RESOURCE --> IdentityProvider
    ComputeCluster -- RESOURCE --> PermissionRole
    ComputeCluster -- RESOURCE --> Secret
    ComputeCluster -- RESOURCE --> ServiceAccount
    ComputeCluster -- RESOURCE --> UserAccount
    ComputeCluster -- RESOURCE --> UserGroup
    ComputeCluster -- TAGGED --> Tag
    ComputeCluster -- TRUSTS --> IdentityProvider
    ComputeInstance -- ASSUMES --> PermissionRole
    ComputeInstance -- LABELED --> Tag
    ComputeInstance -- MEMBER_OF_EC2_SECURITY_GROUP --> NetworkAccessControl
    ComputeInstance -- MEMBER_OF_EKS_CLUSTER --> ComputeCluster
    ComputeInstance -- MEMBER_OF_GCP_VPC --> VirtualNetwork
    ComputeInstance -- MEMBER_OF_SCALEWAY_SECURITY_GROUP --> NetworkAccessControl
    ComputeInstance -- MOUNTS --> BlockStorage
    ComputeInstance -- PART_OF_SUBNET --> Subnet
    ComputeInstance -- RESOURCE --> Tenant
    ComputeInstance -- RUNS_AS --> ServiceAccount
    ComputeInstance -- SCANNED_AS --> FilesystemSnapshot
    ComputeInstance -- STS_ASSUMEROLE_ALLOW --> PermissionRole
    ComputeInstance -- TAGGED --> Tag
    ComputeInstance -- USES_SECRET --> Secret
    ComputeNamespace -- CONTAINS --> ComputePod
    ComputeNamespace -- CONTAINS --> Container
    ComputeNamespace -- CONTAINS --> PermissionRole
    ComputeNamespace -- CONTAINS --> Secret
    ComputeNamespace -- CONTAINS --> ServiceAccount
    ComputeNamespace -- HAS --> ComputeService
    ComputeNamespace -- HAS --> Container
    ComputeNamespace -- HAS --> Function
    ComputeNamespace -- WORKLOAD_PARENT --> ComputeCluster
    ComputePod -- ATTACHED_TO --> Subnet
    ComputePod -- CONTAINS --> Container
    ComputePod -- HAS_CONTAINER --> Container
    ComputePod -- RUNS_AS --> ServiceAccount
    ComputePod -- TAGGED --> Tag
    ComputePod -- USES_SECRET --> Secret
    ComputePod -- USES_SECRET_ENV --> Secret
    ComputePod -- USES_SECRET_VOLUME --> Secret
    ComputePod -- USES_SERVICE_ACCOUNT --> ServiceAccount
    ComputePod -- WORKLOAD_PARENT --> ComputeCluster
    ComputePod -- WORKLOAD_PARENT --> ComputeNamespace
    ComputePod -- WORKLOAD_PARENT --> ComputeService
    ComputeService -- ASSUMES --> PermissionRole
    ComputeService -- CONTAINS --> Container
    ComputeService -- DEPLOYED_FROM --> CodeRepository
    ComputeService -- EXPOSE --> DNSZone
    ComputeService -- HAS_CERTIFICATE --> Certificate
    ComputeService -- HAS_DATABASE_BRANCH --> Database
    ComputeService -- HAS_DEV_SERVER --> ComputeInstance
    ComputeService -- HAS_DNS_ZONE --> DNSZone
    ComputeService -- HAS_ENV_VAR --> Secret
    ComputeService -- HAS_FUNCTION --> Function
    ComputeService -- HAS_IMAGE --> Image
    ComputeService -- HAS_RUNTIME_IMAGE --> Image
    ComputeService -- HAS_SERVICE_INSTANCE --> ThirdPartyApp
    ComputeService -- HAS_TASK --> ComputePod
    ComputeService -- LABELED --> Tag
    ComputeService -- MOUNTS --> BlockStorage
    ComputeService -- RUNS_AS --> ServiceAccount
    ComputeService -- TAGGED --> Tag
    ComputeService -- USES_SECRET --> Secret
    ComputeService -- USES_SERVICE_ACCOUNT --> ServiceAccount
    ComputeService -- USES_WAREHOUSE --> ComputeCluster
    ComputeService -- WORKLOAD_PARENT --> ComputeCluster
    ComputeService -- WORKLOAD_PARENT --> ComputeNamespace
    ComputeService -- WORKLOAD_PARENT --> ComputeService
    Container -- HAS_IMAGE --> Image
    Container -- HAS_IMAGE --> ImageAttestation
    Container -- HAS_IMAGE --> ImageManifestList
    Container -- RESOLVED_IMAGE --> Image
    Container -- SCANNED_AS --> FilesystemSnapshot
    Container -- TAGGED --> Tag
    Container -- WORKLOAD_PARENT --> ComputePod
    Container -- WORKLOAD_PARENT --> ComputeService
    ContainerRegistry -- CONTAINS --> Image
    ContainerRegistry -- CONTAINS --> ImageAttestation
    ContainerRegistry -- CONTAINS --> ImageManifestList
    ContainerRegistry -- CONTAINS --> ImageTag
    ContainerRegistry -- HAS_IMAGE --> Image
    ContainerRegistry -- HAS_IMAGE --> ImageManifestList
    ContainerRegistry -- HAS_TAG --> ImageTag
    ContainerRegistry -- REPO_IMAGE --> ImageTag
    ContainerRegistry -- TAGGED --> Tag
    DNSRecord -- DISCOVERED_FROM --> DNSRecord
    DNSRecord -- DISCOVERED_FROM --> SecurityIssue
    DNSRecord -- DNS_POINTS_TO --> AWSCloudFrontDistribution
    DNSRecord -- DNS_POINTS_TO --> AzureAppService
    DNSRecord -- DNS_POINTS_TO --> ComputeInstance
    DNSRecord -- DNS_POINTS_TO --> ComputeService
    DNSRecord -- DNS_POINTS_TO --> Container
    DNSRecord -- DNS_POINTS_TO --> DNSRecord
    DNSRecord -- DNS_POINTS_TO --> Database
    DNSRecord -- DNS_POINTS_TO --> Function
    DNSRecord -- DNS_POINTS_TO --> KubernetesIngress
    DNSRecord -- DNS_POINTS_TO --> LoadBalancer
    DNSRecord -- DNS_POINTS_TO --> ModalSandboxTunnel
    DNSRecord -- DNS_POINTS_TO --> PublicIP
    DNSRecord -- DNS_POINTS_TO --> RailwayCustomDomain
    DNSRecord -- DNS_POINTS_TO --> RailwayServiceDomain
    DNSRecord -- MATCHES_DNS_RECORD --> DNSRecord
    DNSRecord -- MEMBER_OF_DNS_ZONE --> DNSZone
    DNSRecord -- POINTS_TO --> Tenant
    DNSRecord -- RESOLVES_TO --> DNSRecord
    DNSZone -- HAS_DNS_RECORD --> DNSRecord
    DNSZone -- HAS_R2_CUSTOM_DOMAIN --> ObjectStorage
    DNSZone -- HAS_RECORD --> DNSRecord
    DNSZone -- HAS_RULESET --> NetworkAccessControl
    DNSZone -- LABELED --> Tag
    DNSZone -- RESOURCE --> DNSRecord
    DNSZone -- SUBZONE --> DNSZone
    DNSZone -- TAGGED --> Tag
    Database -- ASSOCIATED_WITH --> VirtualNetwork
    Database -- BACKED_BY --> ObjectStorage
    Database -- CONTAINS --> Database
    Database -- CONTAINS --> ObjectStorage
    Database -- CONTAINS --> PermissionRole
    Database -- ENCRYPTED_BY --> EncryptionKey
    Database -- HAS_SNAPSHOT --> Snapshot
    Database -- IS_READ_REPLICA_OF --> Database
    Database -- LABELED --> Tag
    Database -- MEMBER_OF_AWS_VPC --> VirtualNetwork
    Database -- MEMBER_OF_EC2_SECURITY_GROUP --> NetworkAccessControl
    Database -- PART_OF_SUBNET --> Subnet
    Database -- TAGGED --> Tag
    Database -- USES_SECRET --> Secret
    Database -- USES_SERVICE_ACCOUNT --> ServiceAccount
    Device -- OBSERVED_AS --> ADComputer
    Device -- OBSERVED_AS --> BigfixComputer
    Device -- OBSERVED_AS --> CrowdstrikeHost
    Device -- OBSERVED_AS --> DuoEndpoint
    Device -- OBSERVED_AS --> DuoPhone
    Device -- OBSERVED_AS --> GoogleWorkspaceDevice
    Device -- OBSERVED_AS --> HuntressAgent
    Device -- OBSERVED_AS --> IntuneManagedDevice
    Device -- OBSERVED_AS --> JamfComputer
    Device -- OBSERVED_AS --> JamfMobileDevice
    Device -- OBSERVED_AS --> JumpCloudSystem
    Device -- OBSERVED_AS --> KandjiDevice
    Device -- OBSERVED_AS --> MiradoreDevice
    Device -- OBSERVED_AS --> OktaDevice
    Device -- OBSERVED_AS --> S1Agent
    Device -- OBSERVED_AS --> SnipeitAsset
    Device -- OBSERVED_AS --> TailscaleDevice
    EncryptionKey -- TAGGED --> Tag
    FileStorage -- BACKED_BY --> ObjectStorage
    FileStorage -- CREATED_BY --> UserAccount
    FileStorage -- ENCRYPTED_BY --> EncryptionKey
    FilesystemSnapshot -- SNAPSHOT_OF --> BlockStorage
    FilesystemSnapshot -- SNAPSHOT_OF --> CodeRepository
    Function -- ASSUMES --> PermissionRole
    Function -- HAS --> Image
    Function -- HAS --> ImageAttestation
    Function -- HAS --> ImageManifestList
    Function -- HAS_IMAGE --> Image
    Function -- HAS_IMAGE --> ImageAttestation
    Function -- HAS_IMAGE --> ImageManifestList
    Function -- LABELED --> Tag
    Function -- RESOLVED_IMAGE --> Image
    Function -- RUNS_AS --> ServiceAccount
    Function -- TAGGED --> Tag
    Function -- USES_SECRET --> Secret
    Function -- WORKLOAD_PARENT --> ComputeService
    IdentityProvider -- DEFAULT_ROLE --> PermissionRole
    IdentityProvider -- GOVERNED_BY --> NetworkAccessControl
    IdentityProvider -- PROVISIONS_INTO --> Tenant
    IdentityProvider -- RUNS_AS_ROLE --> PermissionRole
    Image -- ATTESTS --> Image
    Image -- ATTESTS --> ImageAttestation
    Image -- ATTESTS --> ImageManifestList
    Image -- BUILT_FROM --> Image
    Image -- BUILT_FROM --> ImageAttestation
    Image -- BUILT_FROM --> ImageManifestList
    Image -- CONTAINS_IMAGE --> Image
    Image -- CONTAINS_IMAGE --> ImageAttestation
    Image -- CONTAINS_IMAGE --> ImageManifestList
    Image -- HAS_LAYER --> ImageLayer
    Image -- HEAD --> ImageLayer
    Image -- PACKAGED_BY --> CICDPipeline
    Image -- PACKAGED_FROM --> CodeRepository
    Image -- TAIL --> ImageLayer
    ImageAttestation -- ATTESTS --> Image
    ImageAttestation -- ATTESTS --> ImageAttestation
    ImageAttestation -- ATTESTS --> ImageManifestList
    ImageAttestation -- BUILT_FROM --> Image
    ImageAttestation -- BUILT_FROM --> ImageAttestation
    ImageAttestation -- BUILT_FROM --> ImageManifestList
    ImageAttestation -- CONTAINS_IMAGE --> Image
    ImageAttestation -- CONTAINS_IMAGE --> ImageAttestation
    ImageAttestation -- CONTAINS_IMAGE --> ImageManifestList
    ImageAttestation -- HAS_LAYER --> ImageLayer
    ImageAttestation -- HEAD --> ImageLayer
    ImageAttestation -- PACKAGED_BY --> CICDPipeline
    ImageAttestation -- TAIL --> ImageLayer
    ImageLayer -- NEXT --> ImageLayer
    ImageManifestList -- ATTESTS --> Image
    ImageManifestList -- ATTESTS --> ImageAttestation
    ImageManifestList -- ATTESTS --> ImageManifestList
    ImageManifestList -- BUILT_FROM --> Image
    ImageManifestList -- BUILT_FROM --> ImageAttestation
    ImageManifestList -- BUILT_FROM --> ImageManifestList
    ImageManifestList -- CONTAINS_IMAGE --> Image
    ImageManifestList -- CONTAINS_IMAGE --> ImageAttestation
    ImageManifestList -- CONTAINS_IMAGE --> ImageManifestList
    ImageManifestList -- HAS_LAYER --> ImageLayer
    ImageManifestList -- HEAD --> ImageLayer
    ImageManifestList -- PACKAGED_BY --> CICDPipeline
    ImageManifestList -- TAIL --> ImageLayer
    ImageTag -- IMAGE --> Image
    ImageTag -- IMAGE --> ImageAttestation
    ImageTag -- IMAGE --> ImageManifestList
    ImageTag -- REFERENCES --> Image
    ImageTag -- REFERENCES --> ImageManifestList
    KubernetesIngress -- MATCHES_HOSTNAME --> DNSRecord
    LoadBalancer -- EXPOSE --> ComputeInstance
    LoadBalancer -- EXPOSE --> ComputePod
    LoadBalancer -- EXPOSE --> Container
    LoadBalancer -- EXPOSE --> Function
    LoadBalancer -- EXPOSE --> LoadBalancer
    LoadBalancer -- IN_SUBNET --> Subnet
    LoadBalancer -- MEMBER_OF_EC2_SECURITY_GROUP --> NetworkAccessControl
    LoadBalancer -- PART_OF_SUBNET --> Subnet
    LoadBalancer -- SOURCE_SECURITY_GROUP --> NetworkAccessControl
    LoadBalancer -- SUBNET --> Subnet
    LoadBalancer -- TAGGED --> Tag
    NetworkAccessControl -- ALLOWS --> NetworkAccessControl
    NetworkAccessControl -- ALLOWS_TRAFFIC_FROM --> NetworkAccessControl
    NetworkAccessControl -- BLOCKS --> NetworkAccessControl
    NetworkAccessControl -- FIREWALL_INGRESS --> ComputeInstance
    NetworkAccessControl -- MEMBER_OF --> VirtualNetwork
    NetworkAccessControl -- PROTECTS --> ComputeInstance
    NetworkAccessControl -- PROTECTS --> LoadBalancer
    NetworkAccessControl -- TAGGED --> Tag
    ObjectStorage -- BACKED_BY --> ObjectStorage
    ObjectStorage -- ENCRYPTED_BY --> EncryptionKey
    ObjectStorage -- LABELED --> Tag
    ObjectStorage -- TAGGED --> Tag
    OrcaVulnerabilityFinding -- AFFECTS --> PackageVersion
    Package -- HAS_VERSION --> PackageVersion
    PackageVersion -- DEPENDS_ON --> PackageVersion
    PackageVersion -- DEPLOYED --> Device
    PackageVersion -- DEPLOYED --> FilesystemSnapshot
    PackageVersion -- DEPLOYED --> Image
    PackageVersion -- DETECTED_AS --> AWSInspectorPackage
    PackageVersion -- DETECTED_AS --> CrowdstrikeApplication
    PackageVersion -- DETECTED_AS --> GitHubDependency
    PackageVersion -- DETECTED_AS --> GitLabDependency
    PackageVersion -- DETECTED_AS --> OrcaPackage
    PackageVersion -- DETECTED_AS --> SemgrepDependency
    PackageVersion -- DETECTED_AS --> SocketDevDependency
    PackageVersion -- DETECTED_AS --> SyftPackage
    PackageVersion -- DETECTED_AS --> TrivyPackage
    PackageVersion -- SHOULD_UPDATE_TO --> TrivyFix
    PermissionRole -- ALLOWED_BY --> UserAccount
    PermissionRole -- ALLOWED_BY --> UserGroup
    PermissionRole -- ASSIGNED_TO_ROLE --> PermissionRole
    PermissionRole -- INCLUDES --> PermissionRole
    PermissionRole -- MAPS_TO --> UserAccount
    PermissionRole -- MAPS_TO --> UserGroup
    PermissionRole -- OCI_POLICY_REFERENCE --> UserGroup
    PermissionRole -- TAGGED --> Tag
    PublicIP -- POINTS_TO --> ComputeInstance
    PublicIP -- POINTS_TO --> Device
    PublicIP -- POINTS_TO --> LoadBalancer
    PublicIP -- RESERVED_BY --> AWSElasticIPAddress
    PublicIP -- RESERVED_BY --> AzurePublicIPAddress
    PublicIP -- RESERVED_BY --> GCPNicAccessConfig
    PublicIP -- RESERVED_BY --> ScalewayElasticMetalFlexibleIp
    PublicIP -- RESERVED_BY --> ScalewayFlexibleIp
    S1AppFinding -- AFFECTS --> Device
    Secret -- CREATED_BY --> UserAccount
    Secret -- ENCRYPTED_BY --> EncryptionKey
    Secret -- LABELED --> Tag
    Secret -- TAGGED --> Tag
    Secret -- UPDATED_BY --> UserAccount
    Secret -- USES_INTEGRATION --> IdentityProvider
    SecurityIssue -- AFFECTS --> APIKey
    SecurityIssue -- AFFECTS --> CICDPipeline
    SecurityIssue -- AFFECTS --> ComputeCluster
    SecurityIssue -- AFFECTS --> ComputeInstance
    SecurityIssue -- AFFECTS --> DNSRecord
    SecurityIssue -- AFFECTS --> Database
    SecurityIssue -- AFFECTS --> Device
    SecurityIssue -- AFFECTS --> Function
    SecurityIssue -- AFFECTS --> Image
    SecurityIssue -- AFFECTS --> ObjectStorage
    SecurityIssue -- AFFECTS --> PackageVersion
    SecurityIssue -- AFFECTS --> PermissionRole
    SecurityIssue -- AFFECTS --> UserAccount
    SecurityIssue -- ASSIGNED_TO --> UserAccount
    SecurityIssue -- DISCOVERED_FROM --> DNSRecord
    SecurityIssue -- DISCOVERED_FROM --> SecurityIssue
    SecurityIssue -- DISMISSED_BY --> UserAccount
    SecurityIssue -- FOUND_IN --> CodeRepository
    SecurityIssue -- HAS_VULNERABILITY --> CVE
    SecurityIssue -- LINKED_TO --> CVE
    SecurityIssue -- MEMBER_OF --> Tenant
    SecurityIssue -- PART_OF_SEQUENCE --> SecurityIssue
    SecurityIssue -- REMOTE_ACCOUNT --> Tenant
    SecurityIssue -- TAGGED --> Tag
    ServiceAccount -- ANNOTATED_SERVICE_ACCOUNT --> ServiceAccount
    ServiceAccount -- ASSIGNED_TO --> Tenant
    ServiceAccount -- ASSUMES_ROLE --> PermissionRole
    ServiceAccount -- CAN_ACCESS --> Tenant
    ServiceAccount -- CAN_ADMINISTER --> ComputeCluster
    ServiceAccount -- CAN_EXEC --> ComputeCluster
    ServiceAccount -- CAN_EXEC --> ComputeInstance
    ServiceAccount -- CAN_EXEC --> ComputePod
    ServiceAccount -- CAN_EXEC --> ComputeService
    ServiceAccount -- CAN_EXEC --> Function
    ServiceAccount -- CAN_LOGIN --> ComputeInstance
    ServiceAccount -- CREATED --> APIKey
    ServiceAccount -- CREATED_BY --> UserAccount
    ServiceAccount -- DEFAULT_WORKSPACE --> Tenant
    ServiceAccount -- GOVERNED_BY --> NetworkAccessControl
    ServiceAccount -- HAS --> APIKey
    ServiceAccount -- HAS_KEY --> APIKey
    ServiceAccount -- HAS_ROLE --> PermissionRole
    ServiceAccount -- MEMBER_OF --> UserGroup
    ServiceAccount -- OWNS --> APIKey
    ServiceAccount -- WORKLOAD_IDENTITY_BINDING --> ServiceAccount
    Snapshot -- CREATED_FROM --> BlockStorage
    Snapshot -- IS_SNAPSHOT_SOURCE --> Database
    Snapshot -- TAGGED --> Tag
    Subnet -- ASSOCIATED_WITH --> NetworkAccessControl
    Subnet -- MEMBER_OF_AWS_VPC --> VirtualNetwork
    Subnet -- RESOURCE --> LoadBalancer
    Subnet -- TAGGED --> Tag
    TailscaleDevice -- IS_INSTANCE --> ComputeInstance
    Tenant -- ASSOCIATED_WITH --> Tenant
    Tenant -- AUTHORIZED_CREDENTIAL --> APIKey
    Tenant -- CONTAINS --> APIKey
    Tenant -- CROSS_FOREST_TRUST --> Tenant
    Tenant -- GOVERNED_BY --> NetworkAccessControl
    Tenant -- HAS --> PermissionRole
    Tenant -- HAS_ASSESSMENT --> SecurityIssue
    Tenant -- HAS_USER --> UserAccount
    Tenant -- MEMBER --> SecurityIssue
    Tenant -- OWNS --> APIKey
    Tenant -- PARENT --> Tenant
    Tenant -- RESOURCE --> AIModel
    Tenant -- RESOURCE --> APIKey
    Tenant -- RESOURCE --> BlockStorage
    Tenant -- RESOURCE --> CICDPipeline
    Tenant -- RESOURCE --> CVE
    Tenant -- RESOURCE --> Certificate
    Tenant -- RESOURCE --> CodeRepository
    Tenant -- RESOURCE --> ComputeCluster
    Tenant -- RESOURCE --> ComputeInstance
    Tenant -- RESOURCE --> ComputeNamespace
    Tenant -- RESOURCE --> ComputePod
    Tenant -- RESOURCE --> ComputeService
    Tenant -- RESOURCE --> Container
    Tenant -- RESOURCE --> ContainerRegistry
    Tenant -- RESOURCE --> DNSRecord
    Tenant -- RESOURCE --> DNSZone
    Tenant -- RESOURCE --> Database
    Tenant -- RESOURCE --> EncryptionKey
    Tenant -- RESOURCE --> FileStorage
    Tenant -- RESOURCE --> FilesystemSnapshot
    Tenant -- RESOURCE --> Function
    Tenant -- RESOURCE --> IdentityProvider
    Tenant -- RESOURCE --> Image
    Tenant -- RESOURCE --> ImageAttestation
    Tenant -- RESOURCE --> ImageLayer
    Tenant -- RESOURCE --> ImageManifestList
    Tenant -- RESOURCE --> ImageTag
    Tenant -- RESOURCE --> LoadBalancer
    Tenant -- RESOURCE --> NetworkAccessControl
    Tenant -- RESOURCE --> ObjectStorage
    Tenant -- RESOURCE --> PermissionRole
    Tenant -- RESOURCE --> Secret
    Tenant -- RESOURCE --> SecurityIssue
    Tenant -- RESOURCE --> ServiceAccount
    Tenant -- RESOURCE --> Snapshot
    Tenant -- RESOURCE --> Subnet
    Tenant -- RESOURCE --> Tag
    Tenant -- RESOURCE --> Tenant
    Tenant -- RESOURCE --> ThirdPartyApp
    Tenant -- RESOURCE --> UserAccount
    Tenant -- RESOURCE --> UserGroup
    Tenant -- RESOURCE --> VirtualNetwork
    Tenant -- SAME_FOREST_TRUST --> Tenant
    ThirdPartyApp -- BELONGS_TO --> Tenant
    ThirdPartyApp -- CREATED --> UserGroup
    ThirdPartyApp -- DEFINES --> PermissionRole
    ThirdPartyApp -- FEDERATES_TO --> Tenant
    ThirdPartyApp -- HAS_SECRET --> APIKey
    ThirdPartyApp -- HAS_SERVICE_ACCOUNT --> UserAccount
    ThirdPartyApp -- MEMBER_OF --> UserGroup
    ThirdPartyApp -- OWNED_BY --> UserAccount
    ThirdPartyApp -- SERVICE_PRINCIPAL --> ServiceAccount
    User -- AUTHORIZED --> ThirdPartyApp
    User -- HAS_ACCOUNT --> UserAccount
    User -- OWNS --> APIKey
    User -- OWNS --> Device
    UserAccount -- ADMIN_OF --> Tenant
    UserAccount -- ADMIN_OF --> UserGroup
    UserAccount -- APPLICATION --> ThirdPartyApp
    UserAccount -- ASSIGNED_TO --> Tenant
    UserAccount -- ASSUMED_ROLE_WITH_SAML --> PermissionRole
    UserAccount -- ASSUME_ROLE --> PermissionRole
    UserAccount -- AUTHORIZED --> ThirdPartyApp
    UserAccount -- AWS_ACCESS_KEY --> APIKey
    UserAccount -- BELONGS_TO --> Tenant
    UserAccount -- CAN_ACCESS --> Tenant
    UserAccount -- CAN_ADMINISTER --> ComputeCluster
    UserAccount -- CAN_ASSUME_IDENTITY --> UserAccount
    UserAccount -- CAN_EXEC --> ComputeCluster
    UserAccount -- CAN_EXEC --> ComputeInstance
    UserAccount -- CAN_EXEC --> ComputePod
    UserAccount -- CAN_EXEC --> ComputeService
    UserAccount -- CAN_EXEC --> Function
    UserAccount -- CAN_LOGIN --> ComputeInstance
    UserAccount -- CAN_SIGN_ON_TO --> UserAccount
    UserAccount -- COMMITTED_TO --> CodeRepository
    UserAccount -- CREATED --> APIKey
    UserAccount -- CREATED --> UserGroup
    UserAccount -- DIRECT_COLLAB_ADMIN --> CodeRepository
    UserAccount -- DIRECT_COLLAB_MAINTAIN --> CodeRepository
    UserAccount -- DIRECT_COLLAB_MODERATE --> CodeRepository
    UserAccount -- DIRECT_COLLAB_READ --> CodeRepository
    UserAccount -- DIRECT_COLLAB_TRIAGE --> CodeRepository
    UserAccount -- DIRECT_COLLAB_WRITE --> CodeRepository
    UserAccount -- GOVERNED_BY --> NetworkAccessControl
    UserAccount -- HAS --> APIKey
    UserAccount -- HAS_IDENTITY --> IdentityProvider
    UserAccount -- HAS_PERMISSION_SET --> PermissionRole
    UserAccount -- HAS_ROLE --> PermissionRole
    UserAccount -- INHERITED_MEMBER_OF --> UserGroup
    UserAccount -- INHERITED_OWNER_OF --> UserGroup
    UserAccount -- MAINTAINER --> UserGroup
    UserAccount -- MAPS_TO --> UserAccount
    UserAccount -- MAPS_TO --> UserGroup
    UserAccount -- MEMBER --> UserGroup
    UserAccount -- MEMBER_AWS_GROUP --> UserGroup
    UserAccount -- MEMBER_GSUITE_GROUP --> UserGroup
    UserAccount -- MEMBER_OCID_GROUP --> UserGroup
    UserAccount -- MEMBER_OF --> Tenant
    UserAccount -- MEMBER_OF --> UserGroup
    UserAccount -- MEMBER_OF_DUO_GROUP --> UserGroup
    UserAccount -- MEMBER_OF_OKTA_GROUP --> UserGroup
    UserAccount -- MEMBER_OF_SSO_GROUP --> UserGroup
    UserAccount -- OUTSIDE_COLLAB_ADMIN --> CodeRepository
    UserAccount -- OUTSIDE_COLLAB_MAINTAIN --> CodeRepository
    UserAccount -- OUTSIDE_COLLAB_MODERATE --> CodeRepository
    UserAccount -- OUTSIDE_COLLAB_READ --> CodeRepository
    UserAccount -- OUTSIDE_COLLAB_TRIAGE --> CodeRepository
    UserAccount -- OUTSIDE_COLLAB_WRITE --> CodeRepository
    UserAccount -- OWNER_GSUITE_GROUP --> UserGroup
    UserAccount -- OWNER_OF --> UserGroup
    UserAccount -- OWNS --> APIKey
    UserAccount -- REPORTS_TO --> UserAccount
    UserAccount -- RESOURCE --> Tenant
    UserAccount -- TAGGED --> Tag
    UserAccount -- UNAFFILIATED --> Tenant
    UserAccount -- USES --> ThirdPartyApp
    UserGroup -- ADMIN --> CodeRepository
    UserGroup -- ALLOWED_BY --> PermissionRole
    UserGroup -- APPLICATION --> ThirdPartyApp
    UserGroup -- ASSIGNED_TO --> Tenant
    UserGroup -- CAN_ACCESS --> CodeRepository
    UserGroup -- CAN_ACCESS --> Tenant
    UserGroup -- CAN_ADMINISTER --> ComputeCluster
    UserGroup -- CAN_EXEC --> ComputeCluster
    UserGroup -- CAN_EXEC --> ComputeInstance
    UserGroup -- CAN_EXEC --> ComputePod
    UserGroup -- CAN_EXEC --> ComputeService
    UserGroup -- CAN_EXEC --> Function
    UserGroup -- CAN_LOGIN --> ComputeInstance
    UserGroup -- EXTENDS --> UserGroup
    UserGroup -- GRANTS --> PermissionRole
    UserGroup -- HAS_MEMBER --> UserAccount
    UserGroup -- HAS_PERMISSION_SET --> PermissionRole
    UserGroup -- HAS_ROLE --> PermissionRole
    UserGroup -- INHERITED_MEMBER_OF --> UserGroup
    UserGroup -- INHERITED_OWNER_OF --> UserGroup
    UserGroup -- IN_WORKSPACE --> Tenant
    UserGroup -- MAINTAIN --> CodeRepository
    UserGroup -- MEMBER_GSUITE_GROUP --> UserGroup
    UserGroup -- MEMBER_OF --> UserGroup
    UserGroup -- MEMBER_OF_TEAM --> UserGroup
    UserGroup -- OWNER_GSUITE_GROUP --> UserGroup
    UserGroup -- OWNER_OF --> UserGroup
    UserGroup -- READ --> CodeRepository
    UserGroup -- SUBGROUP_OF --> UserGroup
    UserGroup -- TRIAGE --> CodeRepository
    UserGroup -- WRITE --> CodeRepository
    VirtualNetwork -- CONTAINS --> Subnet
    VirtualNetwork -- HAS --> Subnet
    VirtualNetwork -- MEMBER_OF_EC2_SECURITY_GROUP --> NetworkAccessControl
    VirtualNetwork -- RESOURCE --> LoadBalancer
    VirtualNetwork -- RESOURCE --> NetworkAccessControl
    VirtualNetwork -- TAGGED --> Tag
```

(ontology-aimodel)=
### AIModel

A cross-provider AIModel resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AIBOMComponent`, `AWSBedrockCustomModel`, `AWSBedrockFoundationModel`, `AWSSageMakerModel`, `BasetenModel`, `FireworksModel`, `GCPVertexAIModel`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `AIModel`. |
| *_ont_provider* | Yes | Normalized provider for nodes carrying `AIModel`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `AIModel`. |
| *_ont_type* | Yes | Normalized type for nodes carrying `AIModel`. |

#### Relationships

- `(:AIModel)-[:BASED_ON]->(:AIModel)`

- `(:AIModel)-[:CUSTOM]->(:AIModel)`

- `(:AIModel)-[:DETECTED_IN]->(:CodeRepository)`

- `(:AIModel)-[:DETECTED_IN]->(:Image)`

- `(:AIModel)-[:EXPOSES_TOOL]->(:AIModel)`

- `(:AIModel)-[:HAS_EXECUTION_ROLE]->(:PermissionRole)`

- `(:AIModel)-[:REFERENCES_ARTIFACTS_IN]->(:ObjectStorage)`

- `(:AIModel)-[:STORED_IN]->(:ObjectStorage)`

- `(:AIModel)-[:TRAINED_FROM]->(:ObjectStorage)`

- `(:AIModel)-[:USES_MODEL]->(:AIModel)`

- `(:AIModel)-[:USES_TOOL]->(:AIModel)`

- `(:APIKey)-[:SCOPED_TO]->(:AIModel)`

- `(:Tenant)-[:RESOURCE]->(:AIModel)`

(ontology-apikey)=
### APIKey

A cross-provider APIKey resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSAccountAccessKey`, `AnthropicApiKey`, `BasetenApiKey`, `DatadogAPIKey`, `DatadogAccessToken`, `DatadogApplicationKey`, `FireworksApiKey`, `GCPApiKey`, `GCPServiceAccountKey`, `GitHubPersonalAccessToken`, `LangSmithApiKey`, `ModalApiToken`, `ModalProxyToken`, `NeonApiKey`, `NeonCredential`, `OktaApiToken`, `OpenAIAdminApiKey`, `OpenAIApiKey`, `RailwayApiToken`, `RailwayProjectToken`, `ScalewayApiKey`, `SnowflakeProgrammaticAccessToken`, `SubImageAPIKey`, `SupabaseApiKey`, `WorkOSAPIKey`, `WorkOSApplicationClientSecret`, `ZendeskAPIToken`, `ZitadelMachineKey`, `ZitadelPersonalAccessToken`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_created_at* | Yes | Normalized created at for nodes carrying `APIKey`. |
| *_ont_expires_at* | Yes | Normalized expires at for nodes carrying `APIKey`. |
| *_ont_last_used_at* | Yes | Normalized last used at for nodes carrying `APIKey`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `APIKey`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Normalized type for nodes carrying `APIKey`. |
| *_ont_updated_at* | Yes | Normalized updated at for nodes carrying `APIKey`. |

#### Relationships

- `(:APIKey)-[:ASSUMES]->(:PermissionRole)`

- `(:APIKey)-[:CAN_ACCESS]->(:CodeRepository)`

- `(:APIKey)-[:OWNED_BY]->(:ServiceAccount)`: `OWNED_BY` is the canonical relationship name from `APIKey` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:APIKey)-[:OWNED_BY]->(:UserAccount)`: `OWNED_BY` is the canonical relationship name from `APIKey` to `UserAccount`. This constraint validates existing relationships and does not create them.

- `(:APIKey)-[:RESTRICTED_TO]->(:PermissionRole)`

- `(:APIKey)-[:SCOPED_TO]->(:AIModel)`

- `(:APIKey)-[:SCOPED_TO]->(:Tenant)`

- `(:SecurityIssue)-[:AFFECTS]->(:APIKey)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `APIKey`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:CREATED]->(:APIKey)`

- `(:ServiceAccount)-[:HAS]->(:APIKey)`

- `(:ServiceAccount)-[:HAS_KEY]->(:APIKey)`

- `(:ServiceAccount)-[:OWNS]->(:APIKey)`

- `(:Tenant)-[:AUTHORIZED_CREDENTIAL]->(:APIKey)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | credential_accessed_at | Timestamp of the latest access event for this authorization. |
    | credential_authorized_at | Timestamp when the token was authorized for this organization. |
    | credential_id | ID of this organization's SAML SSO authorization of the token. Revoke the token's access to the organization with `DELETE /orgs/{org}/credential-authorizations/{credential_id}`. Unset on GitHub Enterprise Server. |

- `(:Tenant)-[:CONTAINS]->(:APIKey)`

- `(:Tenant)-[:OWNS]->(:APIKey)`

- `(:Tenant)-[:RESOURCE]->(:APIKey)`

- `(:ThirdPartyApp)-[:HAS_SECRET]->(:APIKey)`

- `(:User)-[:OWNS]->(:APIKey)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:UserAccount)-[:AWS_ACCESS_KEY]->(:APIKey)`

- `(:UserAccount)-[:CREATED]->(:APIKey)`

- `(:UserAccount)-[:HAS]->(:APIKey)`

- `(:UserAccount)-[:OWNS]->(:APIKey)`

(ontology-blockstorage)=
### BlockStorage

A cross-provider BlockStorage resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEBSVolume`, `AzureDisk`, `RailwayVolumeInstance`, `ScalewayVolume`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_encrypted* | Yes | Normalized encrypted for nodes carrying `BlockStorage`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `BlockStorage`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `BlockStorage`. |
| *_ont_size_gb* | Yes | Normalized size gb for nodes carrying `BlockStorage`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_state* | Yes | Normalized state for nodes carrying `BlockStorage`. |

#### Relationships

- `(:BlockStorage)-[:ATTACHED_TO]->(:ComputeInstance)`

- `(:BlockStorage)-[:HAS]->(:Snapshot)`

- `(:BlockStorage)-[:TAGGED]->(:Tag)`

- `(:ComputeInstance)-[:MOUNTS]->(:BlockStorage)`

- `(:ComputeService)-[:MOUNTS]->(:BlockStorage)`

- `(:FilesystemSnapshot)-[:SNAPSHOT_OF]->(:BlockStorage)`: `SNAPSHOT_OF` is the canonical relationship name from `FilesystemSnapshot` to `BlockStorage`. This constraint validates existing relationships and does not create them.

- `(:Snapshot)-[:CREATED_FROM]->(:BlockStorage)`

- `(:Tenant)-[:RESOURCE]->(:BlockStorage)`

(ontology-certificate)=
### Certificate

A cross-provider Certificate resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSACMCertificate`, `AWSServerCertificate`, `AzureKeyVaultCertificate`, `NetlifyCertificate`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_domain* | Yes | Normalized domain for nodes carrying `Certificate`. |
| *_ont_expiry* | Yes | Normalized expiry for nodes carrying `Certificate`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeService)-[:HAS_CERTIFICATE]->(:Certificate)`

- `(:Tenant)-[:RESOURCE]->(:Certificate)`

(ontology-cicdpipeline)=
### CICDPipeline

A cross-provider CICDPipeline resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSCodeBuildProject`, `CircleCIPipeline`, `GitHubWorkflow`, `GitLabCIConfig`, `SpaceliftStack`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `CICDPipeline`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `CICDPipeline`. |
| *_ont_type* | Yes | Normalized type for nodes carrying `CICDPipeline`. |

#### Relationships

- `(:CICDPipeline)-[:ASSUMES]->(:PermissionRole)`

- `(:CICDPipeline)-[:REFERENCES_SECRET]->(:Secret)`

- `(:CodeRepository)-[:HAS_WORKFLOW]->(:CICDPipeline)`

- `(:CodeRepository)-[:RESOURCE]->(:CICDPipeline)`

- `(:Image)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:ImageAttestation)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:ImageManifestList)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:SecurityIssue)-[:AFFECTS]->(:CICDPipeline)`

- `(:Tenant)-[:RESOURCE]->(:CICDPipeline)`

(ontology-coderepository)=
### CodeRepository

A cross-provider CodeRepository resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `BitbucketRepository`, `GitHubRepository`, `GitLabProject`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_archived* | Yes | Normalized archived for nodes carrying `CodeRepository`. |
| *_ont_default_branch* | Yes | Normalized default branch for nodes carrying `CodeRepository`. |
| *_ont_description* |  | Normalized description for nodes carrying `CodeRepository`. |
| *_ont_fork* | Yes | Normalized fork for nodes carrying `CodeRepository`. |
| *_ont_fullname* | Yes | Normalized fullname for nodes carrying `CodeRepository`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `CodeRepository`. |
| *_ont_public* | Yes | Normalized public for nodes carrying `CodeRepository`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_url* | Yes | Normalized url for nodes carrying `CodeRepository`. |

#### Relationships

- `(:AIModel)-[:DETECTED_IN]->(:CodeRepository)`

- `(:APIKey)-[:CAN_ACCESS]->(:CodeRepository)`

- `(:CodeRepository)-[:ASSUMED_ROLE_WITH_WEB_IDENTITY]->(:PermissionRole)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | first_seen_in_time_window | Timestamp when this relationship was first observed in the current time window. |
    | last_event_id | ID of the CloudTrail event at `last_used`. |
    | last_used | Timestamp when this relationship was last observed in use. |
    | times_used | Number of times this relationship was observed in use. |

- `(:CodeRepository)-[:HAS_PACKAGE]->(:ContainerRegistry)`

- `(:CodeRepository)-[:HAS_SECRET]->(:Secret)`

- `(:CodeRepository)-[:HAS_WORKFLOW]->(:CICDPipeline)`

- `(:CodeRepository)-[:MEMBER_OF]->(:UserGroup)`

- `(:CodeRepository)-[:OWNER]->(:Tenant)`

- `(:CodeRepository)-[:OWNER]->(:UserAccount)`

- `(:CodeRepository)-[:RESOURCE]->(:CICDPipeline)`

- `(:ComputeService)-[:DEPLOYED_FROM]->(:CodeRepository)`

- `(:FilesystemSnapshot)-[:SNAPSHOT_OF]->(:CodeRepository)`: `SNAPSHOT_OF` is the canonical relationship name from `FilesystemSnapshot` to `CodeRepository`. This constraint validates existing relationships and does not create them.

- `(:Image)-[:PACKAGED_FROM]->(:CodeRepository)`: `PACKAGED_FROM` is the canonical relationship name from `Image` to `CodeRepository`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | command_similarity | Similarity score between image build commands and Dockerfile commands. |
    | confidence | Confidence score for the image-to-project match. |
    | dockerfile_path | Path of the Dockerfile associated with the image. |
    | match_method | Matching method: provenance, dockerfile_analysis, or dockerfile_singleton_fallback. |
    | matched_commands | Number of image build commands matched to Dockerfile commands. |
    | source_revision | Property generated by analysis job: `Image PACKAGED_FROM repository via AWS CodeBuild`. |
    | total_commands | Command count used to normalize the Dockerfile comparison. |

- `(:SecurityIssue)-[:FOUND_IN]->(:CodeRepository)`

- `(:Tenant)-[:RESOURCE]->(:CodeRepository)`

- `(:UserAccount)-[:COMMITTED_TO]->(:CodeRepository)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | commit_count | Number of commits made by the user to the project. |
    | first_commit_date | Timestamp of the user's oldest commit to the project. |
    | last_commit_date | Timestamp of the user's most recent commit to the project. |

- `(:UserAccount)-[:DIRECT_COLLAB_ADMIN]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_MAINTAIN]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_MODERATE]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_READ]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_TRIAGE]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_WRITE]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_ADMIN]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_MAINTAIN]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_MODERATE]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_READ]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_TRIAGE]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_WRITE]->(:CodeRepository)`

- `(:UserGroup)-[:ADMIN]->(:CodeRepository)`

- `(:UserGroup)-[:CAN_ACCESS]->(:CodeRepository)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | access_level | Numeric GitLab access level granted to the group. |

- `(:UserGroup)-[:MAINTAIN]->(:CodeRepository)`

- `(:UserGroup)-[:READ]->(:CodeRepository)`

- `(:UserGroup)-[:TRIAGE]->(:CodeRepository)`

- `(:UserGroup)-[:WRITE]->(:CodeRepository)`

(ontology-computecluster)=
### ComputeCluster

A cross-provider ComputeCluster resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECSCluster`, `AWSEKSCluster`, `AWSEMRCluster`, `AzureKubernetesCluster`, `GKECluster`, `KubernetesCluster`, `ScalewayKapsuleCluster`, `SnowflakeComputePool`, `SnowflakeWarehouse`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_control_plane_public_access* | Yes | Normalized control plane public access for nodes carrying `ComputeCluster`. |
| *_ont_endpoint* | Yes | Normalized endpoint for nodes carrying `ComputeCluster`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ComputeCluster`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `ComputeCluster`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `ComputeCluster`. |
| *_ont_version* | Yes | Normalized version for nodes carrying `ComputeCluster`. |

#### Relationships

- `(:ComputeCluster)-[:HAS_SERVICE]->(:ComputeService)`

- `(:ComputeCluster)-[:HAS_TASK]->(:ComputePod)`

- `(:ComputeCluster)-[:LABELED]->(:Tag)`

- `(:ComputeCluster)-[:MAPS_TO]->(:ComputeCluster)`

- `(:ComputeCluster)-[:RESOURCE]->(:ComputeNamespace)`

- `(:ComputeCluster)-[:RESOURCE]->(:ComputePod)`

- `(:ComputeCluster)-[:RESOURCE]->(:ComputeService)`

- `(:ComputeCluster)-[:RESOURCE]->(:Container)`

- `(:ComputeCluster)-[:RESOURCE]->(:IdentityProvider)`

- `(:ComputeCluster)-[:RESOURCE]->(:PermissionRole)`

- `(:ComputeCluster)-[:RESOURCE]->(:Secret)`

- `(:ComputeCluster)-[:RESOURCE]->(:ServiceAccount)`

- `(:ComputeCluster)-[:RESOURCE]->(:UserAccount)`

- `(:ComputeCluster)-[:RESOURCE]->(:UserGroup)`

- `(:ComputeCluster)-[:TAGGED]->(:Tag)`

- `(:ComputeCluster)-[:TRUSTS]->(:IdentityProvider)`

- `(:ComputeInstance)-[:MEMBER_OF_EKS_CLUSTER]->(:ComputeCluster)`

- `(:ComputeNamespace)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputeNamespace` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:USES_WAREHOUSE]->(:ComputeCluster)`

- `(:ComputeService)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputeService` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:ComputeCluster)`

- `(:ServiceAccount)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:Tenant)-[:RESOURCE]->(:ComputeCluster)`

- `(:UserAccount)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

(ontology-computeinstance)=
### ComputeInstance

A cross-provider ComputeInstance resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEC2Instance`, `AzureVirtualMachine`, `DODroplet`, `GCPInstance`, `NetlifyDevServer`, `ScalewayAppleSiliconServer`, `ScalewayDediboxServer`, `ScalewayElasticMetalServer`, `ScalewayInstance`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_created_at* | Yes | Normalized created at for nodes carrying `ComputeInstance`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ComputeInstance`. |
| *_ont_private_ip_address* | Yes | Normalized private ip address for nodes carrying `ComputeInstance`. |
| *_ont_public_ip_address* | Yes | Normalized public ip address for nodes carrying `ComputeInstance`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `ComputeInstance`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_state* | Yes | Normalized state for nodes carrying `ComputeInstance`. |
| *_ont_type* | Yes | Normalized type for nodes carrying `ComputeInstance`. |

#### Relationships

- `(:BlockStorage)-[:ATTACHED_TO]->(:ComputeInstance)`

- `(:CVE)-[:AFFECTS]->(:ComputeInstance)`: `AFFECTS` is the canonical relationship name from `CVE` to `ComputeInstance`. This constraint validates existing relationships and does not create them.

- `(:ComputeInstance)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `ComputeInstance` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:ComputeInstance)-[:LABELED]->(:Tag)`

- `(:ComputeInstance)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:ComputeInstance)-[:MEMBER_OF_EKS_CLUSTER]->(:ComputeCluster)`

- `(:ComputeInstance)-[:MEMBER_OF_GCP_VPC]->(:VirtualNetwork)`: generated by analysis job `GCP Instance to VPC derived relationship analysis`.

- `(:ComputeInstance)-[:MEMBER_OF_SCALEWAY_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:ComputeInstance)-[:MOUNTS]->(:BlockStorage)`

- `(:ComputeInstance)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:ComputeInstance)-[:RESOURCE]->(:Tenant)`

- `(:ComputeInstance)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputeInstance` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputeInstance)-[:SCANNED_AS]->(:FilesystemSnapshot)`: `SCANNED_AS` is the canonical relationship name from `ComputeInstance` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:ComputeInstance)-[:STS_ASSUMEROLE_ALLOW]->(:PermissionRole)`: generated by analysis job `EC2 Instances assume IAM roles`.

- `(:ComputeInstance)-[:TAGGED]->(:Tag)`

- `(:ComputeInstance)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `ComputeInstance` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:HAS_DEV_SERVER]->(:ComputeInstance)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:ComputeInstance)`: generated by analysis job `Ontology - DNSRecord to AWSEC2Instance linking`, `Ontology - DNSRecord to GCPInstance linking`.

- `(:LoadBalancer)-[:EXPOSE]->(:ComputeInstance)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `ComputeInstance`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Scaleway Load Balancer EXPOSE relationships`. |
    | port | Port on which the listener or target group receives traffic. |
    | protocol | Protocol used by the listener or target group. |
    | target_group_arn | ARN of the Elastic Load Balancing target group represented by this relationship. |

- `(:NetworkAccessControl)-[:FIREWALL_INGRESS]->(:ComputeInstance)`: generated by analysis job `GCP firewall ingress to instance analysis`.

- `(:NetworkAccessControl)-[:PROTECTS]->(:ComputeInstance)`

- `(:PublicIP)-[:POINTS_TO]->(:ComputeInstance)`

- `(:SecurityIssue)-[:AFFECTS]->(:ComputeInstance)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `ComputeInstance`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:TailscaleDevice)-[:IS_INSTANCE]->(:ComputeInstance)`: generated by analysis job `Tailscale device to cloud instance linking`.

- `(:Tenant)-[:RESOURCE]->(:ComputeInstance)`

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

(ontology-computenamespace)=
### ComputeNamespace

A cross-provider ComputeNamespace resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `KubernetesNamespace`, `ScalewayServerlessContainerNamespace`, `ScalewayServerlessFunctionNamespace`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `ComputeNamespace`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `ComputeNamespace`. |

#### Relationships

- `(:ComputeCluster)-[:RESOURCE]->(:ComputeNamespace)`

- `(:ComputeNamespace)-[:CONTAINS]->(:ComputePod)`

- `(:ComputeNamespace)-[:CONTAINS]->(:Container)`

- `(:ComputeNamespace)-[:CONTAINS]->(:PermissionRole)`

- `(:ComputeNamespace)-[:CONTAINS]->(:Secret)`

- `(:ComputeNamespace)-[:CONTAINS]->(:ServiceAccount)`

- `(:ComputeNamespace)-[:HAS]->(:ComputeService)`

- `(:ComputeNamespace)-[:HAS]->(:Container)`

- `(:ComputeNamespace)-[:HAS]->(:Function)`

- `(:ComputeNamespace)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputeNamespace` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeNamespace)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeNamespace`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:WORKLOAD_PARENT]->(:ComputeNamespace)`

- `(:Tenant)-[:RESOURCE]->(:ComputeNamespace)`

(ontology-computepod)=
### ComputePod

A cross-provider ComputePod resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECSTask`, `AzureGroupContainer`, `KubernetesPod`, `ModalTask`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `ComputePod`. |
| *_ont_namespace* | Yes | Normalized namespace for nodes carrying `ComputePod`. |
| *_ont_node* | Yes | Normalized node for nodes carrying `ComputePod`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `ComputePod`. |

#### Relationships

- `(:ComputeCluster)-[:HAS_TASK]->(:ComputePod)`

- `(:ComputeCluster)-[:RESOURCE]->(:ComputePod)`

- `(:ComputeNamespace)-[:CONTAINS]->(:ComputePod)`

- `(:ComputePod)-[:ATTACHED_TO]->(:Subnet)`

- `(:ComputePod)-[:CONTAINS]->(:Container)`

- `(:ComputePod)-[:HAS_CONTAINER]->(:Container)`

- `(:ComputePod)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputePod` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:TAGGED]->(:Tag)`

- `(:ComputePod)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `ComputePod` to `Secret`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | mount_method | How the pod consumes the secret: volume, environment, or both. |

- `(:ComputePod)-[:USES_SECRET_ENV]->(:Secret)`

- `(:ComputePod)-[:USES_SECRET_VOLUME]->(:Secret)`

- `(:ComputePod)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeNamespace)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeNamespace`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeService)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeService`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:HAS_TASK]->(:ComputePod)`

- `(:Container)-[:WORKLOAD_PARENT]->(:ComputePod)`: `WORKLOAD_PARENT` is the canonical relationship name from `Container` to `ComputePod`. This constraint validates existing relationships and does not create them.

- `(:LoadBalancer)-[:EXPOSE]->(:ComputePod)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `ComputePod`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Kubernetes LoadBalancer to pod EXPOSE relationships`. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:Tenant)-[:RESOURCE]->(:ComputePod)`

- `(:UserAccount)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

(ontology-computeservice)=
### ComputeService

A cross-provider ComputeService resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECSService`, `AzureContainerApp`, `GCPCloudRunJob`, `GCPCloudRunService`, `KubernetesCronJob`, `KubernetesDaemonSet`, `KubernetesDeployment`, `KubernetesJob`, `KubernetesStatefulSet`, `ModalApp`, `NetlifySite`, `RailwayServiceInstance`, `ScalewayServerlessContainer`, `ScalewayWebHosting`, `SnowflakeService`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `ComputeService`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `ComputeService`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `ComputeService`. |

#### Relationships

- `(:ComputeCluster)-[:HAS_SERVICE]->(:ComputeService)`

- `(:ComputeCluster)-[:RESOURCE]->(:ComputeService)`

- `(:ComputeNamespace)-[:HAS]->(:ComputeService)`

- `(:ComputePod)-[:WORKLOAD_PARENT]->(:ComputeService)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputePod` to `ComputeService`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `ComputeService` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:CONTAINS]->(:Container)`

- `(:ComputeService)-[:DEPLOYED_FROM]->(:CodeRepository)`

- `(:ComputeService)-[:EXPOSE]->(:DNSZone)`

- `(:ComputeService)-[:HAS_CERTIFICATE]->(:Certificate)`

- `(:ComputeService)-[:HAS_DATABASE_BRANCH]->(:Database)`

- `(:ComputeService)-[:HAS_DEV_SERVER]->(:ComputeInstance)`

- `(:ComputeService)-[:HAS_DNS_ZONE]->(:DNSZone)`

- `(:ComputeService)-[:HAS_ENV_VAR]->(:Secret)`

- `(:ComputeService)-[:HAS_FUNCTION]->(:Function)`

- `(:ComputeService)-[:HAS_IMAGE]->(:Image)`

- `(:ComputeService)-[:HAS_RUNTIME_IMAGE]->(:Image)`: generated by analysis job `Workload HAS_RUNTIME_IMAGE inventory analysis`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposed_internet | Property generated by analysis job: `Workload HAS_RUNTIME_IMAGE inventory analysis`. |

- `(:ComputeService)-[:HAS_SERVICE_INSTANCE]->(:ThirdPartyApp)`

- `(:ComputeService)-[:HAS_TASK]->(:ComputePod)`

- `(:ComputeService)-[:LABELED]->(:Tag)`

- `(:ComputeService)-[:MOUNTS]->(:BlockStorage)`

- `(:ComputeService)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputeService` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:TAGGED]->(:Tag)`

- `(:ComputeService)-[:USES_SECRET]->(:Secret)`

- `(:ComputeService)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:ComputeService)-[:USES_WAREHOUSE]->(:ComputeCluster)`

- `(:ComputeService)-[:WORKLOAD_PARENT]->(:ComputeCluster)`: `WORKLOAD_PARENT` is the canonical relationship name from `ComputeService` to `ComputeCluster`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:WORKLOAD_PARENT]->(:ComputeNamespace)`

- `(:ComputeService)-[:WORKLOAD_PARENT]->(:ComputeService)`

- `(:Container)-[:WORKLOAD_PARENT]->(:ComputeService)`: `WORKLOAD_PARENT` is the canonical relationship name from `Container` to `ComputeService`. This constraint validates existing relationships and does not create them.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:ComputeService)`: generated by analysis job `Ontology - DNSRecord to AzureContainerApp linking`, `Ontology - DNSRecord to GCPCloudRunService linking`, `Ontology - DNSRecord to NetlifySite linking`, `Ontology - DNSRecord to ScalewayServerlessContainer linking`.

- `(:Function)-[:WORKLOAD_PARENT]->(:ComputeService)`

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:Tenant)-[:RESOURCE]->(:ComputeService)`

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

(ontology-container)=
### Container

A cross-provider Container resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECSContainer`, `AzureContainerAppContainer`, `AzureContainerInstance`, `GCPCloudRunJobContainer`, `GCPCloudRunServiceContainer`, `KubernetesContainer`, `ModalSandbox`, `RailwayDeployment`, `ScalewayServerlessContainer`, `SnowflakeServiceContainer`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_cpu* | Yes | Normalized cpu for nodes carrying `Container`. |
| *_ont_health_status* | Yes | Normalized health status for nodes carrying `Container`. |
| *_ont_image* | Yes | Normalized image for nodes carrying `Container`. |
| *_ont_image_digest* | Yes | Normalized image digest for nodes carrying `Container`. |
| *_ont_memory* | Yes | Normalized memory for nodes carrying `Container`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Container`. |
| *_ont_namespace* | Yes | Normalized namespace for nodes carrying `Container`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `Container`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_state* | Yes | Normalized state for nodes carrying `Container`. |

#### Relationships

- `(:ComputeCluster)-[:RESOURCE]->(:Container)`

- `(:ComputeNamespace)-[:CONTAINS]->(:Container)`

- `(:ComputeNamespace)-[:HAS]->(:Container)`

- `(:ComputePod)-[:CONTAINS]->(:Container)`

- `(:ComputePod)-[:HAS_CONTAINER]->(:Container)`

- `(:ComputeService)-[:CONTAINS]->(:Container)`

- `(:Container)-[:HAS_IMAGE]->(:Image)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Container)-[:HAS_IMAGE]->(:ImageAttestation)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Container)-[:HAS_IMAGE]->(:ImageManifestList)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Container)-[:RESOLVED_IMAGE]->(:Image)`: `RESOLVED_IMAGE` is the canonical relationship name from `Container` to `Image`. This constraint validates existing relationships and does not create them.

- `(:Container)-[:SCANNED_AS]->(:FilesystemSnapshot)`: `SCANNED_AS` is the canonical relationship name from `Container` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:Container)-[:TAGGED]->(:Tag)`

- `(:Container)-[:WORKLOAD_PARENT]->(:ComputePod)`: `WORKLOAD_PARENT` is the canonical relationship name from `Container` to `ComputePod`. This constraint validates existing relationships and does not create them.

- `(:Container)-[:WORKLOAD_PARENT]->(:ComputeService)`: `WORKLOAD_PARENT` is the canonical relationship name from `Container` to `ComputeService`. This constraint validates existing relationships and does not create them.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Container)`: generated by analysis job `Ontology - DNSRecord to ScalewayServerlessContainer linking`.

- `(:LoadBalancer)-[:EXPOSE]->(:Container)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `Container`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Kubernetes LoadBalancer to container EXPOSE relationships`. |

- `(:Tenant)-[:RESOURCE]->(:Container)`

(ontology-containerregistry)=
### ContainerRegistry

A cross-provider ContainerRegistry resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRRepository`, `AzureContainerRegistryRepository`, `GCPArtifactRegistryRepository`, `GitHubPackage`, `GitLabContainerRepository`, `OCIRegistryRepository`, `ScalewayContainerRegistryNamespace`, `SnowflakeImageRepository`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_created_at* | Yes | Normalized created at for nodes carrying `ContainerRegistry`. |
| *_ont_location* | Yes | Normalized location for nodes carrying `ContainerRegistry`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ContainerRegistry`. |
| *_ont_size_bytes* | Yes | Normalized size bytes for nodes carrying `ContainerRegistry`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_uri* | Yes | Normalized uri for nodes carrying `ContainerRegistry`. |

#### Relationships

- `(:CodeRepository)-[:HAS_PACKAGE]->(:ContainerRegistry)`

- `(:ContainerRegistry)-[:CONTAINS]->(:Image)`

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageAttestation)`

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageManifestList)`

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageTag)`

- `(:ContainerRegistry)-[:HAS_IMAGE]->(:Image)`

- `(:ContainerRegistry)-[:HAS_IMAGE]->(:ImageManifestList)`

- `(:ContainerRegistry)-[:HAS_TAG]->(:ImageTag)`

- `(:ContainerRegistry)-[:REPO_IMAGE]->(:ImageTag)`

- `(:ContainerRegistry)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:ContainerRegistry)`

(ontology-cve)=
### CVE

A cross-provider CVE resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSInspectorVulnerability`, `CVE`, `CrowdstrikeFinding`, `GitHubSecurityAdvisory`, `OrcaVulnerability`, `S1Vulnerability`, `SemgrepSCAVulnerability`, `SweetVulnerability`, `TenableCve`, `TrivyImageFinding`, `UbuntuCVE`, `WizVulnerability`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_assigner* | Yes | Normalized assigner for nodes carrying `CVE`. |
| *_ont_attack_complexity* | Yes | Normalized attack complexity for nodes carrying `CVE`. |
| *_ont_attack_vector* | Yes | Normalized attack vector for nodes carrying `CVE`. |
| *_ont_availability_impact* | Yes | Normalized availability impact for nodes carrying `CVE`. |
| *_ont_base_score* | Yes | Normalized base score for nodes carrying `CVE`. |
| *_ont_base_severity* | Yes | Normalized base severity for nodes carrying `CVE`. |
| *_ont_confidentiality_impact* | Yes | Normalized confidentiality impact for nodes carrying `CVE`. |
| *_ont_cve_id* | Yes | Normalized cve id for nodes carrying `CVE`. |
| *_ont_description* |  | Normalized description for nodes carrying `CVE`. |
| *_ont_exploitability_score* | Yes | Normalized exploitability score for nodes carrying `CVE`. |
| *_ont_impact_score* | Yes | Normalized impact score for nodes carrying `CVE`. |
| *_ont_integrity_impact* | Yes | Normalized integrity impact for nodes carrying `CVE`. |
| *_ont_last_modified_date* | Yes | Normalized last modified date for nodes carrying `CVE`. |
| *_ont_privileges_required* | Yes | Normalized privileges required for nodes carrying `CVE`. |
| *_ont_problem_types* |  | Normalized problem types for nodes carrying `CVE`. |
| *_ont_published_date* | Yes | Normalized published date for nodes carrying `CVE`. |
| *_ont_references* |  | Normalized references for nodes carrying `CVE`. |
| *_ont_scope* | Yes | Normalized scope for nodes carrying `CVE`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_user_interaction* | Yes | Normalized user interaction for nodes carrying `CVE`. |
| *_ont_vector_string* | Yes | Normalized vector string for nodes carrying `CVE`. |
| *_ont_vuln_status* | Yes | Normalized vuln status for nodes carrying `CVE`. |

#### Relationships

- `(:CVE)-[:AFFECTS]->(:ComputeInstance)`: `AFFECTS` is the canonical relationship name from `CVE` to `ComputeInstance`. This constraint validates existing relationships and does not create them.

- `(:CVE)-[:AFFECTS]->(:Device)`: `AFFECTS` is the canonical relationship name from `CVE` to `Device`. This constraint validates existing relationships and does not create them.

- `(:CVE)-[:AFFECTS]->(:FilesystemSnapshot)`: `AFFECTS` is the canonical relationship name from `CVE` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | data_source_id | ID of the Trivy advisory database that matched the package behind that rating. |
    | severity | Highest severity Trivy reported for this finding in this scan target, across every package in the target that carries it. Raw Trivy value (uppercase). |
    | severity_source | Source Trivy named for that severity: a distribution or ecosystem advisory database such as debian, ubuntu or ghsa, or nvd for its NVD fallback. Null when Trivy used its default severity without naming a source. |
    | status | Fix status Trivy reported with that rating, in Trivy's vocabulary (affected, fixed, will_not_fix, fix_deferred, ...). fixed means a fixed version exists; the installed package is still vulnerable. When packages tie, no fix available (affected, will_not_fix, ...) is preferred over fix available (fixed), and fixed over not_affected. |

- `(:CVE)-[:AFFECTS]->(:Function)`: `AFFECTS` is the canonical relationship name from `CVE` to `Function`. This constraint validates existing relationships and does not create them.

- `(:CVE)-[:AFFECTS]->(:Image)`: `AFFECTS` is the canonical relationship name from `CVE` to `Image`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | data_source_id | ID of the Trivy advisory database that matched the package behind that rating. |
    | severity | Highest severity Trivy reported for this finding in this scan target, across every package in the target that carries it. Raw Trivy value (uppercase). |
    | severity_source | Source Trivy named for that severity: a distribution or ecosystem advisory database such as debian, ubuntu or ghsa, or nvd for its NVD fallback. Null when Trivy used its default severity without naming a source. |
    | status | Fix status Trivy reported with that rating, in Trivy's vocabulary (affected, fixed, will_not_fix, fix_deferred, ...). fixed means a fixed version exists; the installed package is still vulnerable. When packages tie, no fix available (affected, will_not_fix, ...) is preferred over fix available (fixed), and fixed over not_affected. |

- `(:CVE)-[:AFFECTS]->(:PackageVersion)`: `AFFECTS` is the canonical relationship name from `CVE` to `PackageVersion`. This constraint validates existing relationships and does not create them.

- `(:CVE)-[:LINKED_TO]->(:SecurityIssue)`

- `(:SecurityIssue)-[:HAS_VULNERABILITY]->(:CVE)`

- `(:SecurityIssue)-[:LINKED_TO]->(:CVE)`

- `(:Tenant)-[:RESOURCE]->(:CVE)`

(ontology-database)=
### Database

A cross-provider Database resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSDynamoDBTable`, `AWSESDomain`, `AWSRDSInstance`, `AWSRedshiftCluster`, `AzureCosmosDBCassandraKeyspace`, `AzureCosmosDBMongoDBDatabase`, `AzureCosmosDBSqlDatabase`, `AzureSQLDatabase`, `DatabricksCatalog`, `DatabricksSchema`, `DatabricksTable`, `GCPBigQueryDataset`, `GCPBigtableInstance`, `GCPCloudSQLInstance`, `NeonDatabase`, `NetlifyDatabaseBranch`, `ScalewayDataWarehouseDeployment`, `ScalewayMongoDBInstance`, `ScalewayRdbInstance`, `ScalewayRedisCluster`, `ScalewaySearchDeployment`, `ScalewayServerlessSQLDatabase`, `SnowflakeDatabase`, `SupabaseDatabase`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_encrypted* | Yes | Normalized encrypted for nodes carrying `Database`. |
| *_ont_endpoint* | Yes | Normalized endpoint for nodes carrying `Database`. |
| *_ont_location* | Yes | Normalized location for nodes carrying `Database`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Database`. |
| *_ont_port* | Yes | Normalized port for nodes carrying `Database`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Normalized type for nodes carrying `Database`. |
| *_ont_version* | Yes | Normalized version for nodes carrying `Database`. |

#### Relationships

- `(:ComputeService)-[:HAS_DATABASE_BRANCH]->(:Database)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Database)`

- `(:Database)-[:ASSOCIATED_WITH]->(:VirtualNetwork)`

- `(:Database)-[:BACKED_BY]->(:ObjectStorage)`

- `(:Database)-[:CONTAINS]->(:Database)`

- `(:Database)-[:CONTAINS]->(:ObjectStorage)`

- `(:Database)-[:CONTAINS]->(:PermissionRole)`

- `(:Database)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `Database` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:Database)-[:HAS_SNAPSHOT]->(:Snapshot)`

- `(:Database)-[:IS_READ_REPLICA_OF]->(:Database)`

- `(:Database)-[:LABELED]->(:Tag)`

- `(:Database)-[:MEMBER_OF_AWS_VPC]->(:VirtualNetwork)`

- `(:Database)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:Database)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:Database)-[:TAGGED]->(:Tag)`

- `(:Database)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `Database` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:Database)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:SecurityIssue)-[:AFFECTS]->(:Database)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Database`. This constraint validates existing relationships and does not create them.

- `(:Snapshot)-[:IS_SNAPSHOT_SOURCE]->(:Database)`

- `(:Tenant)-[:RESOURCE]->(:Database)`

(ontology-device)=
### Device

A canonical physical or virtual device aggregated across providers.

> **Abstract Ontology Node**: This is a dedicated canonical node created separately from provider-specific nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Canonical device identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| hostname | Yes | Device hostname. |
| instance_id |  | Provider-specific instance identifier when available. |
| manufacturer |  | Device manufacturer. |
| model |  | Device model. |
| os |  | Operating system name. |
| os_version |  | Operating system version. |
| platform |  | Platform or device family reported by the source. |
| serial_number | Yes | Device serial number. |

#### Relationships

- `(:CVE)-[:AFFECTS]->(:Device)`: `AFFECTS` is the canonical relationship name from `CVE` to `Device`. This constraint validates existing relationships and does not create them.

- `(:Device)-[:OBSERVED_AS]->(:ADComputer)`

- `(:Device)-[:OBSERVED_AS]->(:BigfixComputer)`

- `(:Device)-[:OBSERVED_AS]->(:CrowdstrikeHost)`

- `(:Device)-[:OBSERVED_AS]->(:DuoEndpoint)`

- `(:Device)-[:OBSERVED_AS]->(:DuoPhone)`

- `(:Device)-[:OBSERVED_AS]->(:GoogleWorkspaceDevice)`

- `(:Device)-[:OBSERVED_AS]->(:HuntressAgent)`: Links a canonical device to its Huntress agent, matched on hostname when no serial number is available. Links a canonical device to its Huntress agent, matched on serial number.

- `(:Device)-[:OBSERVED_AS]->(:IntuneManagedDevice)`

- `(:Device)-[:OBSERVED_AS]->(:JamfComputer)`

- `(:Device)-[:OBSERVED_AS]->(:JamfMobileDevice)`

- `(:Device)-[:OBSERVED_AS]->(:JumpCloudSystem)`

- `(:Device)-[:OBSERVED_AS]->(:KandjiDevice)`

- `(:Device)-[:OBSERVED_AS]->(:MiradoreDevice)`

- `(:Device)-[:OBSERVED_AS]->(:OktaDevice)`

- `(:Device)-[:OBSERVED_AS]->(:S1Agent)`: Links a canonical device to its SentinelOne agent, matched on hostname when no serial number is available. Links a canonical device to its SentinelOne agent, matched on serial number.

- `(:Device)-[:OBSERVED_AS]->(:SnipeitAsset)`

- `(:Device)-[:OBSERVED_AS]->(:TailscaleDevice)`

- `(:PackageVersion)-[:DEPLOYED]->(:Device)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `Device`. This constraint validates existing relationships and does not create them.

- `(:PublicIP)-[:POINTS_TO]->(:Device)`: generated by analysis job `Ontology - PublicIP POINTS_TO Device linking`.

- `(:S1AppFinding)-[:AFFECTS]->(:Device)`: Links a SentinelOne finding to the canonical device it affects.

- `(:SecurityIssue)-[:AFFECTS]->(:Device)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Device`. This constraint validates existing relationships and does not create them.

- `(:User)-[:OWNS]->(:Device)`: generated by analysis job `Ontology - Devices OWNS relationship linking`.

(ontology-dnsrecord)=
### DNSRecord

A cross-provider DNSRecord resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSDNSRecord`, `BbotDNSName`, `CloudflareDNSRecord`, `GCPRecordSet`, `NetlifyDNSRecord`, `ScalewayDnsRecord`, `SupabaseCustomHostname`, `VercelDNSRecord`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `DNSRecord`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_target_hostname* | Yes | Normalized target hostname for nodes carrying `DNSRecord`. |
| *_ont_target_hostnames* |  | Normalized target hostnames for nodes carrying `DNSRecord`. |
| *_ont_type* | Yes | Normalized type for nodes carrying `DNSRecord`. |
| *_ont_value* | Yes | Normalized value for nodes carrying `DNSRecord`. |

#### Relationships

- `(:DNSRecord)-[:DISCOVERED_FROM]->(:DNSRecord)`

- `(:DNSRecord)-[:DISCOVERED_FROM]->(:SecurityIssue)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:AWSCloudFrontDistribution)`: generated by analysis job `Ontology - DNSRecord to AWSCloudFrontDistribution linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:AzureAppService)`: generated by analysis job `Ontology - DNSRecord to AzureAppService linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:ComputeInstance)`: generated by analysis job `Ontology - DNSRecord to AWSEC2Instance linking`, `Ontology - DNSRecord to GCPInstance linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:ComputeService)`: generated by analysis job `Ontology - DNSRecord to AzureContainerApp linking`, `Ontology - DNSRecord to GCPCloudRunService linking`, `Ontology - DNSRecord to NetlifySite linking`, `Ontology - DNSRecord to ScalewayServerlessContainer linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Container)`: generated by analysis job `Ontology - DNSRecord to ScalewayServerlessContainer linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:DNSRecord)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Database)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Function)`: generated by analysis job `Ontology - DNSRecord to AzureFunctionApp linking`, `Ontology - DNSRecord to ModalFunction linking`, `Ontology - DNSRecord to ScalewayServerlessFunction linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:KubernetesIngress)`: generated by analysis job `Ontology - DNSRecord to KubernetesIngress linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:LoadBalancer)`: generated by analysis job `Ontology - DNSRecord to AWSLoadBalancer linking`, `Ontology - DNSRecord to AWSLoadBalancerV2 linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:ModalSandboxTunnel)`: generated by analysis job `Ontology - DNSRecord to ModalSandboxTunnel linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:PublicIP)`: generated by analysis job `Ontology - DNSRecord to PublicIP linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:RailwayCustomDomain)`: generated by analysis job `Ontology - DNSRecord to RailwayCustomDomain linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:RailwayServiceDomain)`: generated by analysis job `Ontology - DNSRecord to RailwayServiceDomain linking`.

- `(:DNSRecord)-[:MATCHES_DNS_RECORD]->(:DNSRecord)`: generated by analysis job `Ontology - BbotDNSName to provider DNSRecord linking`.

- `(:DNSRecord)-[:MEMBER_OF_DNS_ZONE]->(:DNSZone)`

- `(:DNSRecord)-[:POINTS_TO]->(:Tenant)`

- `(:DNSRecord)-[:RESOLVES_TO]->(:DNSRecord)`

- `(:DNSZone)-[:HAS_DNS_RECORD]->(:DNSRecord)`

- `(:DNSZone)-[:HAS_RECORD]->(:DNSRecord)`

- `(:DNSZone)-[:RESOURCE]->(:DNSRecord)`

- `(:KubernetesIngress)-[:MATCHES_HOSTNAME]->(:DNSRecord)`: generated by analysis job `Ontology - DNSRecord to KubernetesIngress linking`.

- `(:SecurityIssue)-[:AFFECTS]->(:DNSRecord)`

- `(:SecurityIssue)-[:DISCOVERED_FROM]->(:DNSRecord)`

- `(:Tenant)-[:RESOURCE]->(:DNSRecord)`

(ontology-dnszone)=
### DNSZone

A cross-provider DNSZone resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSDNSZone`, `CloudflareZone`, `GCPDNSZone`, `NetlifyDNSZone`, `ScalewayDnsZone`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `DNSZone`. |
| *_ont_public* | Yes | Normalized public for nodes carrying `DNSZone`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeService)-[:EXPOSE]->(:DNSZone)`

- `(:ComputeService)-[:HAS_DNS_ZONE]->(:DNSZone)`

- `(:DNSRecord)-[:MEMBER_OF_DNS_ZONE]->(:DNSZone)`

- `(:DNSZone)-[:HAS_DNS_RECORD]->(:DNSRecord)`

- `(:DNSZone)-[:HAS_R2_CUSTOM_DOMAIN]->(:ObjectStorage)`

- `(:DNSZone)-[:HAS_RECORD]->(:DNSRecord)`

- `(:DNSZone)-[:HAS_RULESET]->(:NetworkAccessControl)`

- `(:DNSZone)-[:LABELED]->(:Tag)`

- `(:DNSZone)-[:RESOURCE]->(:DNSRecord)`

- `(:DNSZone)-[:SUBZONE]->(:DNSZone)`

- `(:DNSZone)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:DNSZone)`

(ontology-encryptionkey)=
### EncryptionKey

A cross-provider EncryptionKey resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSKMSKey`, `AzureKeyVaultKey`, `GCPCryptoKey`, `ScalewayKey`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_enabled* | Yes | Normalized enabled for nodes carrying `EncryptionKey`. |
| *_ont_key_type* | Yes | Normalized key type for nodes carrying `EncryptionKey`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `EncryptionKey`. |
| *_ont_rotation_enabled* | Yes | Normalized rotation enabled for nodes carrying `EncryptionKey`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:Database)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `Database` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:EncryptionKey)-[:TAGGED]->(:Tag)`

- `(:FileStorage)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `FileStorage` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:ObjectStorage)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `ObjectStorage` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:Secret)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `Secret` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:EncryptionKey)`

(ontology-filestorage)=
### FileStorage

A cross-provider FileStorage resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEfsFileSystem`, `AzureStorageFileShare`, `ModalNetworkFileSystem`, `ModalVolume`, `ScalewayFileSystem`, `SnowflakeStage`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_encrypted* | Yes | Normalized encrypted for nodes carrying `FileStorage`. |
| *_ont_location* | Yes | Normalized location for nodes carrying `FileStorage`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `FileStorage`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:FileStorage)-[:BACKED_BY]->(:ObjectStorage)`

- `(:FileStorage)-[:CREATED_BY]->(:UserAccount)`

- `(:FileStorage)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `FileStorage` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:FileStorage)`

(ontology-filesystemsnapshot)=
### FilesystemSnapshot

An immutable filesystem view used as a software scan target.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEC2FilesystemSnapshot`, `RailwayFilesystemSnapshot`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_kind* | Yes | Normalized kind for nodes carrying `FilesystemSnapshot`. |
| *_ont_root_directory* | Yes | Normalized root directory for nodes carrying `FilesystemSnapshot`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_source_revision* | Yes | Normalized source revision for nodes carrying `FilesystemSnapshot`. |

#### Relationships

- `(:CVE)-[:AFFECTS]->(:FilesystemSnapshot)`: `AFFECTS` is the canonical relationship name from `CVE` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | data_source_id | ID of the Trivy advisory database that matched the package behind that rating. |
    | severity | Highest severity Trivy reported for this finding in this scan target, across every package in the target that carries it. Raw Trivy value (uppercase). |
    | severity_source | Source Trivy named for that severity: a distribution or ecosystem advisory database such as debian, ubuntu or ghsa, or nvd for its NVD fallback. Null when Trivy used its default severity without naming a source. |
    | status | Fix status Trivy reported with that rating, in Trivy's vocabulary (affected, fixed, will_not_fix, fix_deferred, ...). fixed means a fixed version exists; the installed package is still vulnerable. When packages tie, no fix available (affected, will_not_fix, ...) is preferred over fix available (fixed), and fixed over not_affected. |

- `(:ComputeInstance)-[:SCANNED_AS]->(:FilesystemSnapshot)`: `SCANNED_AS` is the canonical relationship name from `ComputeInstance` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:Container)-[:SCANNED_AS]->(:FilesystemSnapshot)`: `SCANNED_AS` is the canonical relationship name from `Container` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:FilesystemSnapshot)-[:SNAPSHOT_OF]->(:BlockStorage)`: `SNAPSHOT_OF` is the canonical relationship name from `FilesystemSnapshot` to `BlockStorage`. This constraint validates existing relationships and does not create them.

- `(:FilesystemSnapshot)-[:SNAPSHOT_OF]->(:CodeRepository)`: `SNAPSHOT_OF` is the canonical relationship name from `FilesystemSnapshot` to `CodeRepository`. This constraint validates existing relationships and does not create them.

- `(:PackageVersion)-[:DEPLOYED]->(:FilesystemSnapshot)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:FilesystemSnapshot)`

(ontology-function)=
### Function

A cross-provider Function resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSLambda`, `AzureFunctionApp`, `CloudflareWorkerScript`, `GCPCloudFunction`, `ModalFunction`, `NetlifyFunction`, `ScalewayServerlessFunction`, `SnowflakeFunction`, `SnowflakeProcedure`, `SupabaseEdgeFunction`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_deployment_type* | Yes | Normalized deployment type for nodes carrying `Function`. |
| *_ont_image* | Yes | Normalized image for nodes carrying `Function`. |
| *_ont_image_digest* | Yes | Normalized image digest for nodes carrying `Function`. |
| *_ont_memory* | Yes | Normalized memory for nodes carrying `Function`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Function`. |
| *_ont_runtime* | Yes | Normalized runtime for nodes carrying `Function`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_timeout* | Yes | Normalized timeout for nodes carrying `Function`. |

#### Relationships

- `(:CVE)-[:AFFECTS]->(:Function)`: `AFFECTS` is the canonical relationship name from `CVE` to `Function`. This constraint validates existing relationships and does not create them.

- `(:ComputeNamespace)-[:HAS]->(:Function)`

- `(:ComputeService)-[:HAS_FUNCTION]->(:Function)`

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:Function)`: generated by analysis job `Ontology - DNSRecord to AzureFunctionApp linking`, `Ontology - DNSRecord to ModalFunction linking`, `Ontology - DNSRecord to ScalewayServerlessFunction linking`.

- `(:Function)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `Function` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:Function)-[:HAS]->(:Image)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS]->(:ImageAttestation)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS]->(:ImageManifestList)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS_IMAGE]->(:Image)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Function)-[:HAS_IMAGE]->(:ImageAttestation)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Function)-[:HAS_IMAGE]->(:ImageManifestList)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Function)-[:LABELED]->(:Tag)`

- `(:Function)-[:RESOLVED_IMAGE]->(:Image)`: `RESOLVED_IMAGE` is the canonical relationship name from `Function` to `Image`. This constraint validates existing relationships and does not create them.

- `(:Function)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `Function` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:Function)-[:TAGGED]->(:Tag)`

- `(:Function)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `Function` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:Function)-[:WORKLOAD_PARENT]->(:ComputeService)`

- `(:LoadBalancer)-[:EXPOSE]->(:Function)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `Function`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | port | Port on which the listener or target group receives traffic. |
    | protocol | Protocol used by the listener or target group. |
    | target_group_arn | ARN of the Elastic Load Balancing target group represented by this relationship. |

- `(:SecurityIssue)-[:AFFECTS]->(:Function)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Function`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:Tenant)-[:RESOURCE]->(:Function)`

- `(:UserAccount)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

(ontology-identityprovider)=
### IdentityProvider

A cross-provider IdentityProvider resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSSAMLProvider`, `GCPWorkloadIdentityProvider`, `KeycloakIdentityProvider`, `KubernetesOIDCProvider`, `LangSmithSSOProvider`, `SnowflakeSecurityIntegration`, `SupabaseSSOProvider`, `SupabaseThirdPartyAuthIntegration`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_enabled* | Yes | Normalized enabled for nodes carrying `IdentityProvider`. |
| *_ont_issuer* | Yes | Normalized issuer for nodes carrying `IdentityProvider`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `IdentityProvider`. |
| *_ont_protocol* | Yes | Normalized protocol for nodes carrying `IdentityProvider`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeCluster)-[:RESOURCE]->(:IdentityProvider)`

- `(:ComputeCluster)-[:TRUSTS]->(:IdentityProvider)`

- `(:IdentityProvider)-[:DEFAULT_ROLE]->(:PermissionRole)`

- `(:IdentityProvider)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:IdentityProvider)-[:PROVISIONS_INTO]->(:Tenant)`

- `(:IdentityProvider)-[:RUNS_AS_ROLE]->(:PermissionRole)`

- `(:Secret)-[:USES_INTEGRATION]->(:IdentityProvider)`

- `(:Tenant)-[:RESOURCE]->(:IdentityProvider)`

- `(:UserAccount)-[:HAS_IDENTITY]->(:IdentityProvider)`

(ontology-image)=
### Image

A concrete single-platform container image.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRImage`, `AzureContainerRegistryImage`, `GCPArtifactRegistryImage`, `GitHubContainerImage`, `GitLabContainerImage`, `OCIRegistryImage`, `ScalewayContainerRegistryImage`, `SnowflakeImage`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_architecture* | Yes | Normalized architecture for nodes carrying `Image`. |
| *_ont_digest* | Yes | Normalized digest for nodes carrying `Image`. |
| *_ont_os* | Yes | Normalized os for nodes carrying `Image`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_source_revision* | Yes | Normalized source revision for nodes carrying `Image`. |
| *_ont_source_uri* | Yes | Normalized source uri for nodes carrying `Image`. |
| *_ont_uri* | Yes | Normalized uri for nodes carrying `Image`. |
| *_ont_variant* | Yes | Normalized variant for nodes carrying `Image`. |

#### Relationships

- `(:AIModel)-[:DETECTED_IN]->(:Image)`

- `(:CVE)-[:AFFECTS]->(:Image)`: `AFFECTS` is the canonical relationship name from `CVE` to `Image`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | data_source_id | ID of the Trivy advisory database that matched the package behind that rating. |
    | severity | Highest severity Trivy reported for this finding in this scan target, across every package in the target that carries it. Raw Trivy value (uppercase). |
    | severity_source | Source Trivy named for that severity: a distribution or ecosystem advisory database such as debian, ubuntu or ghsa, or nvd for its NVD fallback. Null when Trivy used its default severity without naming a source. |
    | status | Fix status Trivy reported with that rating, in Trivy's vocabulary (affected, fixed, will_not_fix, fix_deferred, ...). fixed means a fixed version exists; the installed package is still vulnerable. When packages tie, no fix available (affected, will_not_fix, ...) is preferred over fix available (fixed), and fixed over not_affected. |

- `(:ComputeService)-[:HAS_IMAGE]->(:Image)`

- `(:ComputeService)-[:HAS_RUNTIME_IMAGE]->(:Image)`: generated by analysis job `Workload HAS_RUNTIME_IMAGE inventory analysis`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposed_internet | Property generated by analysis job: `Workload HAS_RUNTIME_IMAGE inventory analysis`. |

- `(:Container)-[:HAS_IMAGE]->(:Image)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Container)-[:RESOLVED_IMAGE]->(:Image)`: `RESOLVED_IMAGE` is the canonical relationship name from `Container` to `Image`. This constraint validates existing relationships and does not create them.

- `(:ContainerRegistry)-[:CONTAINS]->(:Image)`

- `(:ContainerRegistry)-[:HAS_IMAGE]->(:Image)`

- `(:Function)-[:HAS]->(:Image)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS_IMAGE]->(:Image)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Function)-[:RESOLVED_IMAGE]->(:Image)`: `RESOLVED_IMAGE` is the canonical relationship name from `Function` to `Image`. This constraint validates existing relationships and does not create them.

- `(:Image)-[:ATTESTS]->(:Image)`

- `(:Image)-[:ATTESTS]->(:ImageAttestation)`

- `(:Image)-[:ATTESTS]->(:ImageManifestList)`

- `(:Image)-[:BUILT_FROM]->(:Image)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:Image)-[:BUILT_FROM]->(:ImageAttestation)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:Image)-[:BUILT_FROM]->(:ImageManifestList)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:Image)-[:CONTAINS_IMAGE]->(:Image)`

- `(:Image)-[:CONTAINS_IMAGE]->(:ImageAttestation)`

- `(:Image)-[:CONTAINS_IMAGE]->(:ImageManifestList)`

- `(:Image)-[:HAS_LAYER]->(:ImageLayer)`

- `(:Image)-[:HEAD]->(:ImageLayer)`

- `(:Image)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:Image)-[:PACKAGED_FROM]->(:CodeRepository)`: `PACKAGED_FROM` is the canonical relationship name from `Image` to `CodeRepository`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | command_similarity | Similarity score between image build commands and Dockerfile commands. |
    | confidence | Confidence score for the image-to-project match. |
    | dockerfile_path | Path of the Dockerfile associated with the image. |
    | match_method | Matching method: provenance, dockerfile_analysis, or dockerfile_singleton_fallback. |
    | matched_commands | Number of image build commands matched to Dockerfile commands. |
    | source_revision | Property generated by analysis job: `Image PACKAGED_FROM repository via AWS CodeBuild`. |
    | total_commands | Command count used to normalize the Dockerfile comparison. |

- `(:Image)-[:TAIL]->(:ImageLayer)`

- `(:ImageAttestation)-[:ATTESTS]->(:Image)`

- `(:ImageAttestation)-[:BUILT_FROM]->(:Image)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageAttestation)-[:CONTAINS_IMAGE]->(:Image)`

- `(:ImageManifestList)-[:ATTESTS]->(:Image)`

- `(:ImageManifestList)-[:BUILT_FROM]->(:Image)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:ImageManifestList)-[:CONTAINS_IMAGE]->(:Image)`

- `(:ImageTag)-[:IMAGE]->(:Image)`

- `(:ImageTag)-[:REFERENCES]->(:Image)`

- `(:PackageVersion)-[:DEPLOYED]->(:Image)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `Image`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:Image)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Image`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:Image)`

(ontology-imageattestation)=
### ImageAttestation

A cross-provider ImageAttestation resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRImage`, `AzureContainerRegistryImage`, `GCPArtifactRegistryImage`.

#### Properties

No normalized properties are defined for this semantic label.


#### Relationships

- `(:Container)-[:HAS_IMAGE]->(:ImageAttestation)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageAttestation)`

- `(:Function)-[:HAS]->(:ImageAttestation)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS_IMAGE]->(:ImageAttestation)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Image)-[:ATTESTS]->(:ImageAttestation)`

- `(:Image)-[:BUILT_FROM]->(:ImageAttestation)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:Image)-[:CONTAINS_IMAGE]->(:ImageAttestation)`

- `(:ImageAttestation)-[:ATTESTS]->(:Image)`

- `(:ImageAttestation)-[:ATTESTS]->(:ImageAttestation)`

- `(:ImageAttestation)-[:ATTESTS]->(:ImageManifestList)`

- `(:ImageAttestation)-[:BUILT_FROM]->(:Image)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageAttestation)-[:BUILT_FROM]->(:ImageAttestation)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageAttestation)-[:BUILT_FROM]->(:ImageManifestList)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageAttestation)-[:CONTAINS_IMAGE]->(:Image)`

- `(:ImageAttestation)-[:CONTAINS_IMAGE]->(:ImageAttestation)`

- `(:ImageAttestation)-[:CONTAINS_IMAGE]->(:ImageManifestList)`

- `(:ImageAttestation)-[:HAS_LAYER]->(:ImageLayer)`

- `(:ImageAttestation)-[:HEAD]->(:ImageLayer)`

- `(:ImageAttestation)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:ImageAttestation)-[:TAIL]->(:ImageLayer)`

- `(:ImageManifestList)-[:ATTESTS]->(:ImageAttestation)`

- `(:ImageManifestList)-[:BUILT_FROM]->(:ImageAttestation)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageManifestList)-[:CONTAINS_IMAGE]->(:ImageAttestation)`

- `(:ImageTag)-[:IMAGE]->(:ImageAttestation)`

- `(:Tenant)-[:RESOURCE]->(:ImageAttestation)`

(ontology-imagelayer)=
### ImageLayer

A cross-provider ImageLayer resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRImageLayer`, `AzureContainerRegistryImageLayer`, `GCPArtifactRegistryImageLayer`, `GitHubContainerImageLayer`, `GitLabContainerImageLayer`, `OCIRegistryImageLayer`, `ScalewayContainerRegistryImageLayer`.

#### Properties

No normalized properties are defined for this semantic label.


#### Relationships

- `(:Image)-[:HAS_LAYER]->(:ImageLayer)`

- `(:Image)-[:HEAD]->(:ImageLayer)`

- `(:Image)-[:TAIL]->(:ImageLayer)`

- `(:ImageAttestation)-[:HAS_LAYER]->(:ImageLayer)`

- `(:ImageAttestation)-[:HEAD]->(:ImageLayer)`

- `(:ImageAttestation)-[:TAIL]->(:ImageLayer)`

- `(:ImageLayer)-[:NEXT]->(:ImageLayer)`

- `(:ImageManifestList)-[:HAS_LAYER]->(:ImageLayer)`

- `(:ImageManifestList)-[:HEAD]->(:ImageLayer)`

- `(:ImageManifestList)-[:TAIL]->(:ImageLayer)`

- `(:Tenant)-[:RESOURCE]->(:ImageLayer)`

(ontology-imagemanifestlist)=
### ImageManifestList

A cross-provider ImageManifestList resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRImage`, `AzureContainerRegistryImage`, `GCPArtifactRegistryImage`, `GitHubContainerImage`, `GitLabContainerImage`, `OCIRegistryImage`.

#### Properties

No normalized properties are defined for this semantic label.


#### Relationships

- `(:Container)-[:HAS_IMAGE]->(:ImageManifestList)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageManifestList)`

- `(:ContainerRegistry)-[:HAS_IMAGE]->(:ImageManifestList)`

- `(:Function)-[:HAS]->(:ImageManifestList)`: generated by analysis job `Lambda functions with ECR images`.

- `(:Function)-[:HAS_IMAGE]->(:ImageManifestList)`: generated by analysis job `Azure tag-referenced container images`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_method | Property generated by analysis job: `Azure tag-referenced container images`. |

- `(:Image)-[:ATTESTS]->(:ImageManifestList)`

- `(:Image)-[:BUILT_FROM]->(:ImageManifestList)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:Image)-[:CONTAINS_IMAGE]->(:ImageManifestList)`

- `(:ImageAttestation)-[:ATTESTS]->(:ImageManifestList)`

- `(:ImageAttestation)-[:BUILT_FROM]->(:ImageManifestList)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageAttestation)-[:CONTAINS_IMAGE]->(:ImageManifestList)`

- `(:ImageManifestList)-[:ATTESTS]->(:Image)`

- `(:ImageManifestList)-[:ATTESTS]->(:ImageAttestation)`

- `(:ImageManifestList)-[:ATTESTS]->(:ImageManifestList)`

- `(:ImageManifestList)-[:BUILT_FROM]->(:Image)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:ImageManifestList)-[:BUILT_FROM]->(:ImageAttestation)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent-image evidence strength; digest-verified SBOM matches use `explicit`. |
    | from_attestation | Whether the parent image came from a provenance attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image URI extracted from a digest-verified SPDX SBOM relationship. |

- `(:ImageManifestList)-[:BUILT_FROM]->(:ImageManifestList)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Confidence score for the parent image match. |
    | from_attestation | Whether the parent image was identified from an attestation. |
    | from_sbom | Match-method flag set when parent-image evidence comes from a digest-verified SPDX SBOM relationship. |
    | parent_image_uri | Parent image reference reported by provenance. |

- `(:ImageManifestList)-[:CONTAINS_IMAGE]->(:Image)`

- `(:ImageManifestList)-[:CONTAINS_IMAGE]->(:ImageAttestation)`

- `(:ImageManifestList)-[:CONTAINS_IMAGE]->(:ImageManifestList)`

- `(:ImageManifestList)-[:HAS_LAYER]->(:ImageLayer)`

- `(:ImageManifestList)-[:HEAD]->(:ImageLayer)`

- `(:ImageManifestList)-[:PACKAGED_BY]->(:CICDPipeline)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | build_id | ID of the CodeBuild build that pushed the image. |
    | confidence | Confidence of the match, from 0 to 1. |
    | match_method | How the image was tied to the build: `codebuild_build_id_tag`. |
    | source_provider | Code host of `source_uri`: `github` or `gitlab`. |
    | source_revision | Commit the build resolved its source to (`resolvedSourceVersion`). |
    | source_uri | Canonical HTTPS URL of the repository the build checked out. |

- `(:ImageManifestList)-[:TAIL]->(:ImageLayer)`

- `(:ImageTag)-[:IMAGE]->(:ImageManifestList)`

- `(:ImageTag)-[:REFERENCES]->(:ImageManifestList)`

- `(:Tenant)-[:RESOURCE]->(:ImageManifestList)`

(ontology-imagetag)=
### ImageTag

A cross-provider ImageTag resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSECRRepositoryImage`, `AzureContainerRegistryImageTag`, `GCPArtifactRegistryRepositoryImage`, `GitHubContainerImageTag`, `GitLabContainerRepositoryTag`, `OCIRegistryImageTag`, `ScalewayContainerRegistryImageTag`.

#### Properties

No normalized properties are defined for this semantic label.


#### Relationships

- `(:ContainerRegistry)-[:CONTAINS]->(:ImageTag)`

- `(:ContainerRegistry)-[:HAS_TAG]->(:ImageTag)`

- `(:ContainerRegistry)-[:REPO_IMAGE]->(:ImageTag)`

- `(:ImageTag)-[:IMAGE]->(:Image)`

- `(:ImageTag)-[:IMAGE]->(:ImageAttestation)`

- `(:ImageTag)-[:IMAGE]->(:ImageManifestList)`

- `(:ImageTag)-[:REFERENCES]->(:Image)`

- `(:ImageTag)-[:REFERENCES]->(:ImageManifestList)`

- `(:Tenant)-[:RESOURCE]->(:ImageTag)`

(ontology-loadbalancer)=
### LoadBalancer

A cross-provider LoadBalancer resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSLoadBalancer`, `AWSLoadBalancerV2`, `AzureApplicationGateway`, `AzureLoadBalancer`, `GCPForwardingRule`, `ScalewayLoadBalancer`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_dns_name* | Yes | Normalized dns name for nodes carrying `LoadBalancer`. |
| *_ont_ip_address* | Yes | Normalized ip address for nodes carrying `LoadBalancer`. |
| *_ont_lb_type* | Yes | Normalized lb type for nodes carrying `LoadBalancer`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `LoadBalancer`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `LoadBalancer`. |
| *_ont_scheme* | Yes | Normalized scheme for nodes carrying `LoadBalancer`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:LoadBalancer)`: generated by analysis job `Ontology - DNSRecord to AWSLoadBalancer linking`, `Ontology - DNSRecord to AWSLoadBalancerV2 linking`.

- `(:LoadBalancer)-[:EXPOSE]->(:ComputeInstance)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `ComputeInstance`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Scaleway Load Balancer EXPOSE relationships`. |
    | port | Port on which the listener or target group receives traffic. |
    | protocol | Protocol used by the listener or target group. |
    | target_group_arn | ARN of the Elastic Load Balancing target group represented by this relationship. |

- `(:LoadBalancer)-[:EXPOSE]->(:ComputePod)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `ComputePod`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Kubernetes LoadBalancer to pod EXPOSE relationships`. |

- `(:LoadBalancer)-[:EXPOSE]->(:Container)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `Container`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposure_type | Property generated by analysis job: `Kubernetes LoadBalancer to container EXPOSE relationships`. |

- `(:LoadBalancer)-[:EXPOSE]->(:Function)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `Function`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | port | Port on which the listener or target group receives traffic. |
    | protocol | Protocol used by the listener or target group. |
    | target_group_arn | ARN of the Elastic Load Balancing target group represented by this relationship. |

- `(:LoadBalancer)-[:EXPOSE]->(:LoadBalancer)`: `EXPOSE` is the canonical relationship name from `LoadBalancer` to `LoadBalancer`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | port | Port on which the listener or target group receives traffic. |
    | protocol | Protocol used by the listener or target group. |
    | target_group_arn | ARN of the Elastic Load Balancing target group represented by this relationship. |

- `(:LoadBalancer)-[:IN_SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:LoadBalancer)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:SOURCE_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:LoadBalancer)-[:SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:TAGGED]->(:Tag)`

- `(:NetworkAccessControl)-[:PROTECTS]->(:LoadBalancer)`: generated by analysis job `Azure Firewall PROTECTS LB relationships`.

- `(:PublicIP)-[:POINTS_TO]->(:LoadBalancer)`

- `(:Subnet)-[:RESOURCE]->(:LoadBalancer)`

- `(:Tenant)-[:RESOURCE]->(:LoadBalancer)`

- `(:VirtualNetwork)-[:RESOURCE]->(:LoadBalancer)`

(ontology-networkaccesscontrol)=
### NetworkAccessControl

A cross-provider NetworkAccessControl resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEC2SecurityGroup`, `AWSWebACL`, `AzureFirewall`, `AzureNetworkSecurityGroup`, `CloudflareRuleset`, `DOFirewall`, `DatabricksIpAccessList`, `GCPCloudArmorPolicy`, `GCPFirewall`, `GCPSslPolicy`, `ScalewaySecurityGroup`, `SnowflakeNetworkPolicy`, `SnowflakeNetworkRule`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_direction* | Yes | Normalized direction for nodes carrying `NetworkAccessControl`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `NetworkAccessControl`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeInstance)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:ComputeInstance)-[:MEMBER_OF_SCALEWAY_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:DNSZone)-[:HAS_RULESET]->(:NetworkAccessControl)`

- `(:Database)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:IdentityProvider)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:LoadBalancer)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:LoadBalancer)-[:SOURCE_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:NetworkAccessControl)-[:ALLOWS]->(:NetworkAccessControl)`

- `(:NetworkAccessControl)-[:ALLOWS_TRAFFIC_FROM]->(:NetworkAccessControl)`

- `(:NetworkAccessControl)-[:BLOCKS]->(:NetworkAccessControl)`

- `(:NetworkAccessControl)-[:FIREWALL_INGRESS]->(:ComputeInstance)`: generated by analysis job `GCP firewall ingress to instance analysis`.

- `(:NetworkAccessControl)-[:MEMBER_OF]->(:VirtualNetwork)`

- `(:NetworkAccessControl)-[:PROTECTS]->(:ComputeInstance)`

- `(:NetworkAccessControl)-[:PROTECTS]->(:LoadBalancer)`: generated by analysis job `Azure Firewall PROTECTS LB relationships`.

- `(:NetworkAccessControl)-[:TAGGED]->(:Tag)`

- `(:ServiceAccount)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:Subnet)-[:ASSOCIATED_WITH]->(:NetworkAccessControl)`

- `(:Tenant)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:Tenant)-[:RESOURCE]->(:NetworkAccessControl)`

- `(:UserAccount)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:VirtualNetwork)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:VirtualNetwork)-[:RESOURCE]->(:NetworkAccessControl)`

(ontology-objectstorage)=
### ObjectStorage

A cross-provider ObjectStorage resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSS3Bucket`, `AzureStorageBlobContainer`, `CloudflareR2Bucket`, `DatabricksExternalLocation`, `DatabricksVolume`, `GCPBucket`, `NeonStorageBucket`, `ScalewayObjectStorageBucket`, `SnowflakeExternalVolumeStorageLocation`, `SnowflakeStage`, `SupabaseStorageBucket`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_encrypted* | Yes | Normalized encrypted for nodes carrying `ObjectStorage`. |
| *_ont_location* | Yes | Normalized location for nodes carrying `ObjectStorage`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ObjectStorage`. |
| *_ont_public* | Yes | Normalized public for nodes carrying `ObjectStorage`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_versioning* | Yes | Normalized versioning for nodes carrying `ObjectStorage`. |

#### Relationships

- `(:AIModel)-[:REFERENCES_ARTIFACTS_IN]->(:ObjectStorage)`

- `(:AIModel)-[:STORED_IN]->(:ObjectStorage)`

- `(:AIModel)-[:TRAINED_FROM]->(:ObjectStorage)`

- `(:DNSZone)-[:HAS_R2_CUSTOM_DOMAIN]->(:ObjectStorage)`

- `(:Database)-[:BACKED_BY]->(:ObjectStorage)`

- `(:Database)-[:CONTAINS]->(:ObjectStorage)`

- `(:FileStorage)-[:BACKED_BY]->(:ObjectStorage)`

- `(:ObjectStorage)-[:BACKED_BY]->(:ObjectStorage)`

- `(:ObjectStorage)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `ObjectStorage` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:ObjectStorage)-[:LABELED]->(:Tag)`

- `(:ObjectStorage)-[:TAGGED]->(:Tag)`

- `(:SecurityIssue)-[:AFFECTS]->(:ObjectStorage)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `ObjectStorage`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:ObjectStorage)`

(ontology-package)=
### Package

A canonical, version-independent software package aggregated across inventory sources.

> **Abstract Ontology Node**: This is a dedicated canonical node created separately from provider-specific nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Version-independent normalized identifier in `{type}\|{namespace/}{name}` format. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Normalized package name, including its namespace prefix when present. |
| namespace |  | Package URL namespace when present. |
| type |  | Package ecosystem or type. |

#### Relationships

- `(:Package)-[:HAS_VERSION]->(:PackageVersion)`: `HAS_VERSION` is the canonical relationship name from `Package` to `PackageVersion`. This constraint validates existing relationships and does not create them.

(ontology-packageversion)=
### PackageVersion

A canonical versioned software package aggregated across inventory sources.

> **Abstract Ontology Node**: This is a dedicated canonical node created separately from provider-specific nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Normalized identifier for this specific package version. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name | Yes | Package name. |
| purl |  | Package URL identifying this package version. |
| type |  | Package ecosystem or type. |
| version |  | Package version. |

#### Relationships

- `(:CVE)-[:AFFECTS]->(:PackageVersion)`: `AFFECTS` is the canonical relationship name from `CVE` to `PackageVersion`. This constraint validates existing relationships and does not create them.

- `(:OrcaVulnerabilityFinding)-[:AFFECTS]->(:PackageVersion)`: An Orca vulnerability finding affects a canonical package version.

- `(:Package)-[:HAS_VERSION]->(:PackageVersion)`: `HAS_VERSION` is the canonical relationship name from `Package` to `PackageVersion`. This constraint validates existing relationships and does not create them.

- `(:PackageVersion)-[:DEPENDS_ON]->(:PackageVersion)`: generated by analysis job `Ontology - PackageVersion DEPENDS_ON PackageVersion linking`.

- `(:PackageVersion)-[:DEPLOYED]->(:Device)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `Device`. This constraint validates existing relationships and does not create them.

- `(:PackageVersion)-[:DEPLOYED]->(:FilesystemSnapshot)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `FilesystemSnapshot`. This constraint validates existing relationships and does not create them.

- `(:PackageVersion)-[:DEPLOYED]->(:Image)`: `DEPLOYED` is the canonical relationship name from `PackageVersion` to `Image`. This constraint validates existing relationships and does not create them.

- `(:PackageVersion)-[:DETECTED_AS]->(:AWSInspectorPackage)`: A canonical package version was detected as an AWS Inspector package.

- `(:PackageVersion)-[:DETECTED_AS]->(:CrowdstrikeApplication)`: A canonical package version was detected as a CrowdStrike application.

- `(:PackageVersion)-[:DETECTED_AS]->(:GitHubDependency)`: A canonical package version was detected as a GitHub dependency.

- `(:PackageVersion)-[:DETECTED_AS]->(:GitLabDependency)`: A canonical package version was detected as a GitLab dependency.

- `(:PackageVersion)-[:DETECTED_AS]->(:OrcaPackage)`: A canonical package version was detected as an Orca package.

- `(:PackageVersion)-[:DETECTED_AS]->(:SemgrepDependency)`: A canonical package version was detected as a Semgrep dependency.

- `(:PackageVersion)-[:DETECTED_AS]->(:SocketDevDependency)`: A canonical package version was detected as a Socket.dev dependency.

- `(:PackageVersion)-[:DETECTED_AS]->(:SyftPackage)`: A canonical package version was detected as a Syft package.

- `(:PackageVersion)-[:DETECTED_AS]->(:TrivyPackage)`: A canonical package version was detected as a Trivy package.

- `(:PackageVersion)-[:SHOULD_UPDATE_TO]->(:TrivyFix)`: A canonical package version should be updated to an available Trivy fix.

- `(:SecurityIssue)-[:AFFECTS]->(:PackageVersion)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `PackageVersion`. This constraint validates existing relationships and does not create them.

(ontology-permissionrole)=
### PermissionRole

A cross-provider PermissionRole resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSPermissionSet`, `AWSRole`, `AzureRoleDefinition`, `CloudflareRole`, `DatadogRole`, `GCPRole`, `HuntressRole`, `KeycloakRole`, `KubernetesClusterRole`, `KubernetesRole`, `LangSmithRole`, `ModalEnvironmentRole`, `ModalWorkspaceRole`, `OCIPolicy`, `OktaGroupRole`, `OktaUserRole`, `PylonRole`, `SalesforcePermissionSet`, `SalesforceProfile`, `ScalewayPermissionSet`, `SnowflakeDatabaseRole`, `SnowflakeRole`, `WorkOSRole`, `ZitadelProjectRole`, `ZoomRole`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_name* | Yes | Normalized name for nodes carrying `PermissionRole`. |
| *_ont_scope* | Yes | Normalized scope for nodes carrying `PermissionRole`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Normalized type for nodes carrying `PermissionRole`. |

#### Relationships

- `(:AIModel)-[:HAS_EXECUTION_ROLE]->(:PermissionRole)`

- `(:APIKey)-[:ASSUMES]->(:PermissionRole)`

- `(:APIKey)-[:RESTRICTED_TO]->(:PermissionRole)`

- `(:CICDPipeline)-[:ASSUMES]->(:PermissionRole)`

- `(:CodeRepository)-[:ASSUMED_ROLE_WITH_WEB_IDENTITY]->(:PermissionRole)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | first_seen_in_time_window | Timestamp when this relationship was first observed in the current time window. |
    | last_event_id | ID of the CloudTrail event at `last_used`. |
    | last_used | Timestamp when this relationship was last observed in use. |
    | times_used | Number of times this relationship was observed in use. |

- `(:ComputeCluster)-[:RESOURCE]->(:PermissionRole)`

- `(:ComputeInstance)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `ComputeInstance` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:ComputeInstance)-[:STS_ASSUMEROLE_ALLOW]->(:PermissionRole)`: generated by analysis job `EC2 Instances assume IAM roles`.

- `(:ComputeNamespace)-[:CONTAINS]->(:PermissionRole)`

- `(:ComputeService)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `ComputeService` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:Database)-[:CONTAINS]->(:PermissionRole)`

- `(:Function)-[:ASSUMES]->(:PermissionRole)`: `ASSUMES` is the canonical relationship name from `Function` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:IdentityProvider)-[:DEFAULT_ROLE]->(:PermissionRole)`

- `(:IdentityProvider)-[:RUNS_AS_ROLE]->(:PermissionRole)`

- `(:PermissionRole)-[:ALLOWED_BY]->(:UserAccount)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permission_set_arn | ARN of the IAM Identity Center permission set that grants this relationship. |

- `(:PermissionRole)-[:ALLOWED_BY]->(:UserGroup)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permission_set_arn | ARN of the IAM Identity Center permission set that grants this relationship. |

- `(:PermissionRole)-[:ASSIGNED_TO_ROLE]->(:PermissionRole)`

- `(:PermissionRole)-[:INCLUDES]->(:PermissionRole)`: `INCLUDES` is the canonical relationship name from `PermissionRole` to `PermissionRole`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | created_on | When the role was granted. |
    | granted_by | Name of the role that created the grant. |

- `(:PermissionRole)-[:MAPS_TO]->(:UserAccount)`

- `(:PermissionRole)-[:MAPS_TO]->(:UserGroup)`

- `(:PermissionRole)-[:OCI_POLICY_REFERENCE]->(:UserGroup)`

- `(:PermissionRole)-[:TAGGED]->(:Tag)`

- `(:SecurityIssue)-[:AFFECTS]->(:PermissionRole)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:ASSUMES_ROLE]->(:PermissionRole)`

- `(:ServiceAccount)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `ServiceAccount` to `PermissionRole`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | created_on | When the role was granted. |
    | granted_by | Name of the role that created the grant. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:Tenant)-[:HAS]->(:PermissionRole)`

- `(:Tenant)-[:RESOURCE]->(:PermissionRole)`

- `(:ThirdPartyApp)-[:DEFINES]->(:PermissionRole)`

- `(:UserAccount)-[:ASSUMED_ROLE_WITH_SAML]->(:PermissionRole)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | first_seen_in_time_window | Timestamp when this relationship was first observed in the current time window. |
    | last_event_id | ID of the CloudTrail event at `last_used`. |
    | last_used | Timestamp when this relationship was last observed in use. |
    | times_used | Number of times this relationship was observed in use. |

- `(:UserAccount)-[:ASSUME_ROLE]->(:PermissionRole)`

- `(:UserAccount)-[:HAS_PERMISSION_SET]->(:PermissionRole)`

- `(:UserAccount)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `UserAccount` to `PermissionRole`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | created_on | When the role was granted. |
    | granted_by | Name of the role that created the grant. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:UserGroup)-[:ALLOWED_BY]->(:PermissionRole)`

- `(:UserGroup)-[:GRANTS]->(:PermissionRole)`

- `(:UserGroup)-[:HAS_PERMISSION_SET]->(:PermissionRole)`

- `(:UserGroup)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `UserGroup` to `PermissionRole`. This constraint validates existing relationships and does not create them.

(ontology-publicip)=
### PublicIP

A canonical public IP address linked to provider network resources.

> **Abstract Ontology Node**: This is a dedicated canonical node created separately from provider-specific nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Canonical public IP address identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| ip_address | Yes | Public IP address. |
| ip_version |  | IP protocol version. |

#### Relationships

- `(:BbotIPAddress)-[:MATCHES_PUBLIC_IP]->(:PublicIP)`: generated by analysis job `Ontology - BbotIPAddress to PublicIP linking`.

- `(:DNSRecord)-[:DNS_POINTS_TO]->(:PublicIP)`: generated by analysis job `Ontology - DNSRecord to PublicIP linking`.

- `(:PublicIP)-[:POINTS_TO]->(:ComputeInstance)`

- `(:PublicIP)-[:POINTS_TO]->(:Device)`: generated by analysis job `Ontology - PublicIP POINTS_TO Device linking`.

- `(:PublicIP)-[:POINTS_TO]->(:LoadBalancer)`

- `(:PublicIP)-[:RESERVED_BY]->(:AWSElasticIPAddress)`

- `(:PublicIP)-[:RESERVED_BY]->(:AzurePublicIPAddress)`

- `(:PublicIP)-[:RESERVED_BY]->(:GCPNicAccessConfig)`

- `(:PublicIP)-[:RESERVED_BY]->(:ScalewayElasticMetalFlexibleIp)`

- `(:PublicIP)-[:RESERVED_BY]->(:ScalewayFlexibleIp)`

(ontology-secret)=
### Secret

A cross-provider Secret resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSSSMParameter`, `AWSSecretsManagerSecret`, `AzureKeyVaultSecret`, `BasetenSecret`, `GCPSecretManagerSecret`, `GitHubActionsSecret`, `KubernetesSecret`, `LangSmithSecret`, `ModalSecret`, `NetlifyEnvVar`, `OnePasswordItem`, `RailwayVariable`, `ScalewaySecret`, `SnowflakeSecret`, `SupabaseSecret`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_created_at* | Yes | Normalized created at for nodes carrying `Secret`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Secret`. |
| *_ont_rotation_enabled* | Yes | Normalized rotation enabled for nodes carrying `Secret`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_updated_at* | Yes | Normalized updated at for nodes carrying `Secret`. |

#### Relationships

- `(:CICDPipeline)-[:REFERENCES_SECRET]->(:Secret)`

- `(:CodeRepository)-[:HAS_SECRET]->(:Secret)`

- `(:ComputeCluster)-[:RESOURCE]->(:Secret)`

- `(:ComputeInstance)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `ComputeInstance` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:ComputeNamespace)-[:CONTAINS]->(:Secret)`

- `(:ComputePod)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `ComputePod` to `Secret`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | mount_method | How the pod consumes the secret: volume, environment, or both. |

- `(:ComputePod)-[:USES_SECRET_ENV]->(:Secret)`

- `(:ComputePod)-[:USES_SECRET_VOLUME]->(:Secret)`

- `(:ComputeService)-[:HAS_ENV_VAR]->(:Secret)`

- `(:ComputeService)-[:USES_SECRET]->(:Secret)`

- `(:Database)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `Database` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:Function)-[:USES_SECRET]->(:Secret)`: `USES_SECRET` is the canonical relationship name from `Function` to `Secret`. This constraint validates existing relationships and does not create them.

- `(:Secret)-[:CREATED_BY]->(:UserAccount)`

- `(:Secret)-[:ENCRYPTED_BY]->(:EncryptionKey)`: `ENCRYPTED_BY` is the canonical relationship name from `Secret` to `EncryptionKey`. This constraint validates existing relationships and does not create them.

- `(:Secret)-[:LABELED]->(:Tag)`

- `(:Secret)-[:TAGGED]->(:Tag)`

- `(:Secret)-[:UPDATED_BY]->(:UserAccount)`

- `(:Secret)-[:USES_INTEGRATION]->(:IdentityProvider)`

- `(:Tenant)-[:RESOURCE]->(:Secret)`

(ontology-securityissue)=
### SecurityIssue

A cross-provider SecurityIssue resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSGuardDutyFinding`, `AWSInspectorFindingContent`, `AzureSecurityAssessment`, `BbotFinding`, `DefenderAlert`, `GitHubDependabotAlert`, `HuntressIncidentReport`, `OrcaAlert`, `SemgrepAISASTFinding`, `SemgrepSASTFinding`, `SemgrepSCAFinding`, `SemgrepSecretsFinding`, `SentraAlert`, `SocketDevAlert`, `SupabaseSecurityAdvisorFinding`, `SweetAttackChain`, `TruffleHogFinding`, `WizFinding`, `WizIssue`, `ZizmorFinding`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_first_seen* | Yes | Normalized first seen for nodes carrying `SecurityIssue`. |
| *_ont_severity* | Yes | Normalized severity for nodes carrying `SecurityIssue`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `SecurityIssue`. |
| *_ont_title* | Yes | Normalized title for nodes carrying `SecurityIssue`. |
| *_ont_type* | Yes | Normalized type for nodes carrying `SecurityIssue`. |

#### Relationships

- `(:CVE)-[:LINKED_TO]->(:SecurityIssue)`

- `(:DNSRecord)-[:DISCOVERED_FROM]->(:SecurityIssue)`

- `(:SecurityIssue)-[:AFFECTS]->(:APIKey)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `APIKey`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:CICDPipeline)`

- `(:SecurityIssue)-[:AFFECTS]->(:ComputeCluster)`

- `(:SecurityIssue)-[:AFFECTS]->(:ComputeInstance)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `ComputeInstance`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:DNSRecord)`

- `(:SecurityIssue)-[:AFFECTS]->(:Database)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Database`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:Device)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Device`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:Function)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Function`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:Image)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `Image`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:ObjectStorage)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `ObjectStorage`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:PackageVersion)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `PackageVersion`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:PermissionRole)`: `AFFECTS` is the canonical relationship name from `SecurityIssue` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:SecurityIssue)-[:AFFECTS]->(:UserAccount)`

- `(:SecurityIssue)-[:ASSIGNED_TO]->(:UserAccount)`

- `(:SecurityIssue)-[:DISCOVERED_FROM]->(:DNSRecord)`

- `(:SecurityIssue)-[:DISCOVERED_FROM]->(:SecurityIssue)`

- `(:SecurityIssue)-[:DISMISSED_BY]->(:UserAccount)`

- `(:SecurityIssue)-[:FOUND_IN]->(:CodeRepository)`

- `(:SecurityIssue)-[:HAS_VULNERABILITY]->(:CVE)`

- `(:SecurityIssue)-[:LINKED_TO]->(:CVE)`

- `(:SecurityIssue)-[:MEMBER_OF]->(:Tenant)`

- `(:SecurityIssue)-[:PART_OF_SEQUENCE]->(:SecurityIssue)`

- `(:SecurityIssue)-[:REMOTE_ACCOUNT]->(:Tenant)`

- `(:SecurityIssue)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:HAS_ASSESSMENT]->(:SecurityIssue)`

- `(:Tenant)-[:MEMBER]->(:SecurityIssue)`

- `(:Tenant)-[:RESOURCE]->(:SecurityIssue)`

(ontology-serviceaccount)=
### ServiceAccount

A cross-provider ServiceAccount resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSServicePrincipal`, `DatabricksAccountServicePrincipal`, `DatabricksServicePrincipal`, `DatadogServiceAccount`, `DevinServiceUser`, `EntraServicePrincipal`, `FireworksServiceAccount`, `GCPServiceAccount`, `KubernetesServiceAccount`, `LangSmithServiceAccount`, `ModalServiceUser`, `OnePasswordServiceAccount`, `OpenAIServiceAccount`, `PylonServiceAccount`, `ScalewayApplication`, `SnowflakeServiceUser`, `ZitadelServiceUser`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_active* | Yes | Normalized active for nodes carrying `ServiceAccount`. |
| *_ont_email* | Yes | Normalized email for nodes carrying `ServiceAccount`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ServiceAccount`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:APIKey)-[:OWNED_BY]->(:ServiceAccount)`: `OWNED_BY` is the canonical relationship name from `APIKey` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputeCluster)-[:RESOURCE]->(:ServiceAccount)`

- `(:ComputeInstance)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputeInstance` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputeNamespace)-[:CONTAINS]->(:ServiceAccount)`

- `(:ComputePod)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputePod` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputePod)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:ComputeService)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `ComputeService` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ComputeService)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:Database)-[:USES_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:Function)-[:RUNS_AS]->(:ServiceAccount)`: `RUNS_AS` is the canonical relationship name from `Function` to `ServiceAccount`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:ANNOTATED_SERVICE_ACCOUNT]->(:ServiceAccount)`

- `(:ServiceAccount)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:ServiceAccount)-[:ASSUMES_ROLE]->(:PermissionRole)`

- `(:ServiceAccount)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:ServiceAccount)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:ServiceAccount)-[:CREATED]->(:APIKey)`

- `(:ServiceAccount)-[:CREATED_BY]->(:UserAccount)`

- `(:ServiceAccount)-[:DEFAULT_WORKSPACE]->(:Tenant)`

- `(:ServiceAccount)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:ServiceAccount)-[:HAS]->(:APIKey)`

- `(:ServiceAccount)-[:HAS_KEY]->(:APIKey)`

- `(:ServiceAccount)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `ServiceAccount` to `PermissionRole`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | created_on | When the role was granted. |
    | granted_by | Name of the role that created the grant. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:ServiceAccount)-[:MEMBER_OF]->(:UserGroup)`: `MEMBER_OF` is the canonical relationship name from `ServiceAccount` to `UserGroup`. This constraint validates existing relationships and does not create them.

- `(:ServiceAccount)-[:OWNS]->(:APIKey)`

- `(:ServiceAccount)-[:WORKLOAD_IDENTITY_BINDING]->(:ServiceAccount)`: generated by analysis job `GKE Kubernetes service account Google service account impersonation`.

- `(:Tenant)-[:RESOURCE]->(:ServiceAccount)`

- `(:ThirdPartyApp)-[:SERVICE_PRINCIPAL]->(:ServiceAccount)`

(ontology-snapshot)=
### Snapshot

A cross-provider Snapshot resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEBSSnapshot`, `AWSRDSSnapshot`, `AzureSnapshot`, `NetlifyDatabaseSnapshot`, `ScalewayVolumeSnapshot`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_created_at* | Yes | Normalized created at for nodes carrying `Snapshot`. |
| *_ont_encrypted* | Yes | Normalized encrypted for nodes carrying `Snapshot`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Snapshot`. |
| *_ont_public* | Yes | Normalized public for nodes carrying `Snapshot`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `Snapshot`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_source_id* | Yes | Normalized source id for nodes carrying `Snapshot`. |

#### Relationships

- `(:BlockStorage)-[:HAS]->(:Snapshot)`

- `(:Database)-[:HAS_SNAPSHOT]->(:Snapshot)`

- `(:Snapshot)-[:CREATED_FROM]->(:BlockStorage)`

- `(:Snapshot)-[:IS_SNAPSHOT_SOURCE]->(:Database)`

- `(:Snapshot)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:Snapshot)`

(ontology-subnet)=
### Subnet

A cross-provider Subnet resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSEC2Subnet`, `AzureSubnet`, `GCPSubnet`, `ScalewaySubnet`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_availability_zone* | Yes | Normalized availability zone for nodes carrying `Subnet`. |
| *_ont_cidr_block* | Yes | Normalized cidr block for nodes carrying `Subnet`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Subnet`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `Subnet`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeInstance)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:ComputePod)-[:ATTACHED_TO]->(:Subnet)`

- `(:Database)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:IN_SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:PART_OF_SUBNET]->(:Subnet)`

- `(:LoadBalancer)-[:SUBNET]->(:Subnet)`

- `(:Subnet)-[:ASSOCIATED_WITH]->(:NetworkAccessControl)`

- `(:Subnet)-[:MEMBER_OF_AWS_VPC]->(:VirtualNetwork)`

- `(:Subnet)-[:RESOURCE]->(:LoadBalancer)`

- `(:Subnet)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:Subnet)`

- `(:VirtualNetwork)-[:CONTAINS]->(:Subnet)`

- `(:VirtualNetwork)-[:HAS]->(:Subnet)`

(ontology-tag)=
### Tag

A cross-provider Tag resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSTag`, `AzureTag`, `GCPLabel`, `LangSmithResourceTag`, `TenableAssetTag`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:BlockStorage)-[:TAGGED]->(:Tag)`

- `(:ComputeCluster)-[:LABELED]->(:Tag)`

- `(:ComputeCluster)-[:TAGGED]->(:Tag)`

- `(:ComputeInstance)-[:LABELED]->(:Tag)`

- `(:ComputeInstance)-[:TAGGED]->(:Tag)`

- `(:ComputePod)-[:TAGGED]->(:Tag)`

- `(:ComputeService)-[:LABELED]->(:Tag)`

- `(:ComputeService)-[:TAGGED]->(:Tag)`

- `(:Container)-[:TAGGED]->(:Tag)`

- `(:ContainerRegistry)-[:TAGGED]->(:Tag)`

- `(:DNSZone)-[:LABELED]->(:Tag)`

- `(:DNSZone)-[:TAGGED]->(:Tag)`

- `(:Database)-[:LABELED]->(:Tag)`

- `(:Database)-[:TAGGED]->(:Tag)`

- `(:EncryptionKey)-[:TAGGED]->(:Tag)`

- `(:Function)-[:LABELED]->(:Tag)`

- `(:Function)-[:TAGGED]->(:Tag)`

- `(:LoadBalancer)-[:TAGGED]->(:Tag)`

- `(:NetworkAccessControl)-[:TAGGED]->(:Tag)`

- `(:ObjectStorage)-[:LABELED]->(:Tag)`

- `(:ObjectStorage)-[:TAGGED]->(:Tag)`

- `(:PermissionRole)-[:TAGGED]->(:Tag)`

- `(:Secret)-[:LABELED]->(:Tag)`

- `(:Secret)-[:TAGGED]->(:Tag)`

- `(:SecurityIssue)-[:TAGGED]->(:Tag)`

- `(:Snapshot)-[:TAGGED]->(:Tag)`

- `(:Subnet)-[:TAGGED]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:Tag)`

- `(:UserAccount)-[:TAGGED]->(:Tag)`

- `(:VirtualNetwork)-[:TAGGED]->(:Tag)`

(ontology-tenant)=
### Tenant

A cross-provider Tenant resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `ADDomain`, `AWSAccount`, `AWSOrganization`, `AirbyteOrganization`, `AnthropicOrganization`, `AzureSubscription`, `AzureTenant`, `BasetenOrganization`, `BasetenTeam`, `BitbucketWorkspace`, `CircleCIOrganization`, `CloudflareAccount`, `CrowdstrikeTenant`, `DOAccount`, `DOProject`, `DatabricksAccount`, `DatabricksWorkspace`, `DatadogOrganization`, `DuoApiHost`, `FireworksAccount`, `FivetranAccount`, `GCPOrganization`, `GCPProject`, `GSuiteTenant`, `GitHubOrganization`, `GoogleWorkspaceTenant`, `HexWorkspace`, `HuntressAccount`, `HuntressOrganization`, `JamfTenant`, `JiraTenant`, `JumpCloudTenant`, `KandjiTenant`, `KeycloakRealm`, `LangSmithOrganization`, `LangSmithWorkspace`, `LastpassTenant`, `MiradoreTenant`, `ModalEnvironment`, `ModalWorkspace`, `NeonOrganization`, `NeonProject`, `NetlifyAccount`, `NotionWorkspace`, `OktaOrganization`, `OnePasswordAccount`, `OpenAIOrganization`, `OpenAIProject`, `OpsgenieAccount`, `OrcaOrganization`, `PylonOrganization`, `RailwayProject`, `RailwayWorkspace`, `S1Account`, `SalesforceOrganization`, `ScalewayOrganization`, `ScalewayProject`, `SentraTenant`, `SentryOrganization`, `SlackTeam`, `SnipeitTenant`, `SnowflakeAccount`, `SnowflakeManagedAccount`, `SnowflakeOrganization`, `SocketDevOrganization`, `SpaceliftAccount`, `SubImageTenant`, `SupabaseOrganization`, `SupabaseProject`, `SweetTenant`, `TailscaleTailnet`, `TenableTenant`, `VercelTeam`, `WizTenant`, `WorkOSOrganization`, `ZendeskTenant`, `ZitadelInstance`, `ZoomAccount`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_domain* | Yes | Normalized domain for nodes carrying `Tenant`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `Tenant`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized status for nodes carrying `Tenant`. |

#### Relationships

- `(:APIKey)-[:SCOPED_TO]->(:Tenant)`

- `(:CodeRepository)-[:OWNER]->(:Tenant)`

- `(:ComputeInstance)-[:RESOURCE]->(:Tenant)`

- `(:DNSRecord)-[:POINTS_TO]->(:Tenant)`

- `(:IdentityProvider)-[:PROVISIONS_INTO]->(:Tenant)`

- `(:SecurityIssue)-[:MEMBER_OF]->(:Tenant)`

- `(:SecurityIssue)-[:REMOTE_ACCOUNT]->(:Tenant)`

- `(:ServiceAccount)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:ServiceAccount)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:ServiceAccount)-[:DEFAULT_WORKSPACE]->(:Tenant)`

- `(:Tenant)-[:ASSOCIATED_WITH]->(:Tenant)`

- `(:Tenant)-[:AUTHORIZED_CREDENTIAL]->(:APIKey)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | credential_accessed_at | Timestamp of the latest access event for this authorization. |
    | credential_authorized_at | Timestamp when the token was authorized for this organization. |
    | credential_id | ID of this organization's SAML SSO authorization of the token. Revoke the token's access to the organization with `DELETE /orgs/{org}/credential-authorizations/{credential_id}`. Unset on GitHub Enterprise Server. |

- `(:Tenant)-[:CONTAINS]->(:APIKey)`

- `(:Tenant)-[:CROSS_FOREST_TRUST]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | collected_at | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
    | collector_version | Version of the collector that produced the output. |
    | sid_filtering_enabled | Whether the trusting domain filters security identifiers (SIDs) in authorization data from the trusted domain to guard against spoofed SID history. If the trusting domain has not reported this setting, its value is unknown. |
    | source_uri | URI of the collector output file the edge was read from. |
    | spoof_sid_history_blocked | BloodHound alias for `sid_filtering_enabled`. Both are true when the trusting domain enables SID filtering. |
    | tgt_delegation | Whether the trusted domain allows its users’ Kerberos ticket-granting tickets (TGTs) to be forwarded to services in the trusting domain for unconstrained delegation. Only the trusted domain reports this setting. |
    | transitive | Whether the trust is transitive. |
    | trust_attributes_inbound | Raw AD `trustAttributes` flags from the trusted domain’s inbound record. Each bit represents a trust setting and can differ from the corresponding outbound bit. |
    | trust_attributes_outbound | Raw AD `trustAttributes` flags from the trusting domain’s outbound record. Each bit represents a trust setting and can differ from the corresponding inbound bit. |
    | trust_type | Trust type as SharpHound reports it, such as `ParentChild`, `TreeRoot`, `Shortcut`, `External`, `Forest`, `Realm` or `Unknown`. |

- `(:Tenant)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:Tenant)-[:HAS]->(:PermissionRole)`

- `(:Tenant)-[:HAS_ASSESSMENT]->(:SecurityIssue)`

- `(:Tenant)-[:HAS_USER]->(:UserAccount)`

- `(:Tenant)-[:MEMBER]->(:SecurityIssue)`

- `(:Tenant)-[:OWNS]->(:APIKey)`

- `(:Tenant)-[:PARENT]->(:Tenant)`

- `(:Tenant)-[:RESOURCE]->(:AIModel)`

- `(:Tenant)-[:RESOURCE]->(:APIKey)`

- `(:Tenant)-[:RESOURCE]->(:BlockStorage)`

- `(:Tenant)-[:RESOURCE]->(:CICDPipeline)`

- `(:Tenant)-[:RESOURCE]->(:CVE)`

- `(:Tenant)-[:RESOURCE]->(:Certificate)`

- `(:Tenant)-[:RESOURCE]->(:CodeRepository)`

- `(:Tenant)-[:RESOURCE]->(:ComputeCluster)`

- `(:Tenant)-[:RESOURCE]->(:ComputeInstance)`

- `(:Tenant)-[:RESOURCE]->(:ComputeNamespace)`

- `(:Tenant)-[:RESOURCE]->(:ComputePod)`

- `(:Tenant)-[:RESOURCE]->(:ComputeService)`

- `(:Tenant)-[:RESOURCE]->(:Container)`

- `(:Tenant)-[:RESOURCE]->(:ContainerRegistry)`

- `(:Tenant)-[:RESOURCE]->(:DNSRecord)`

- `(:Tenant)-[:RESOURCE]->(:DNSZone)`

- `(:Tenant)-[:RESOURCE]->(:Database)`

- `(:Tenant)-[:RESOURCE]->(:EncryptionKey)`

- `(:Tenant)-[:RESOURCE]->(:FileStorage)`

- `(:Tenant)-[:RESOURCE]->(:FilesystemSnapshot)`

- `(:Tenant)-[:RESOURCE]->(:Function)`

- `(:Tenant)-[:RESOURCE]->(:IdentityProvider)`

- `(:Tenant)-[:RESOURCE]->(:Image)`

- `(:Tenant)-[:RESOURCE]->(:ImageAttestation)`

- `(:Tenant)-[:RESOURCE]->(:ImageLayer)`

- `(:Tenant)-[:RESOURCE]->(:ImageManifestList)`

- `(:Tenant)-[:RESOURCE]->(:ImageTag)`

- `(:Tenant)-[:RESOURCE]->(:LoadBalancer)`

- `(:Tenant)-[:RESOURCE]->(:NetworkAccessControl)`

- `(:Tenant)-[:RESOURCE]->(:ObjectStorage)`

- `(:Tenant)-[:RESOURCE]->(:PermissionRole)`

- `(:Tenant)-[:RESOURCE]->(:Secret)`

- `(:Tenant)-[:RESOURCE]->(:SecurityIssue)`

- `(:Tenant)-[:RESOURCE]->(:ServiceAccount)`

- `(:Tenant)-[:RESOURCE]->(:Snapshot)`

- `(:Tenant)-[:RESOURCE]->(:Subnet)`

- `(:Tenant)-[:RESOURCE]->(:Tag)`

- `(:Tenant)-[:RESOURCE]->(:Tenant)`

- `(:Tenant)-[:RESOURCE]->(:ThirdPartyApp)`

- `(:Tenant)-[:RESOURCE]->(:UserAccount)`

- `(:Tenant)-[:RESOURCE]->(:UserGroup)`

- `(:Tenant)-[:RESOURCE]->(:VirtualNetwork)`

- `(:Tenant)-[:SAME_FOREST_TRUST]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | collected_at | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
    | collector_version | Version of the collector that produced the output. |
    | sid_filtering_enabled | Whether the trusting domain filters security identifiers (SIDs) in authorization data from the trusted domain to guard against spoofed SID history. If the trusting domain has not reported this setting, its value is unknown. |
    | source_uri | URI of the collector output file the edge was read from. |
    | spoof_sid_history_blocked | BloodHound alias for `sid_filtering_enabled`. Both are true when the trusting domain enables SID filtering. |
    | tgt_delegation | Whether the trusted domain allows its users’ Kerberos ticket-granting tickets (TGTs) to be forwarded to services in the trusting domain for unconstrained delegation. Only the trusted domain reports this setting. |
    | transitive | Whether the trust is transitive. |
    | trust_attributes_inbound | Raw AD `trustAttributes` flags from the trusted domain’s inbound record. Each bit represents a trust setting and can differ from the corresponding outbound bit. |
    | trust_attributes_outbound | Raw AD `trustAttributes` flags from the trusting domain’s outbound record. Each bit represents a trust setting and can differ from the corresponding inbound bit. |
    | trust_type | Trust type as SharpHound reports it, such as `ParentChild`, `TreeRoot`, `Shortcut`, `External`, `Forest`, `Realm` or `Unknown`. |

- `(:ThirdPartyApp)-[:BELONGS_TO]->(:Tenant)`

- `(:ThirdPartyApp)-[:FEDERATES_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_on | Okta app setting that names the tenant, such as settings.app.domain. |
    | sign_on_mode | Okta sign-on mode of the app, such as SAML_2_0 or BROWSER_PLUGIN. |

- `(:UserAccount)-[:ADMIN_OF]->(:Tenant)`

- `(:UserAccount)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:UserAccount)-[:BELONGS_TO]->(:Tenant)`

- `(:UserAccount)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:UserAccount)-[:MEMBER_OF]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confirmed | Value sourced from `confirmed`. |
    | created_at | When the membership was created. |
    | deleted_at | Value sourced from `deleted_at`. |
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | invite_id | Id of the outstanding invitation, when there is one. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | joined_at | Value sourced from `joined_at`. |
    | joined_from | Value sourced from `joinedFrom`. |
    | last_active_at | Value sourced from `last_active_at`. |
    | managed_by_directory_sync | Whether this membership is provisioned by directory sync. |
    | member_id | Value sourced from `member_id`. |
    | member_role | Value sourced from `member_role`. |
    | membership_id | Id of the membership row in this team. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |
    | pending | Whether an invitation to this team is still outstanding. |
    | role | Value sourced from `role`. |
    | site_access | Which of the team's sites this member can reach (`all`, `none`, ...). |
    | updated_at | When the membership was last modified. |

- `(:UserAccount)-[:RESOURCE]->(:Tenant)`

- `(:UserAccount)-[:UNAFFILIATED]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

- `(:UserGroup)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:UserGroup)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:UserGroup)-[:IN_WORKSPACE]->(:Tenant)`

(ontology-thirdpartyapp)=
### ThirdPartyApp

A cross-provider ThirdPartyApp resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `EntraApplication`, `GitHubAppInstallation`, `GoogleWorkspaceOAuthApp`, `JumpCloudSaaSApplication`, `KeycloakClient`, `LangSmithOAuthClient`, `LangSmithOAuthProvider`, `NetlifyServiceInstance`, `NotionBot`, `OktaApplication`, `SalesforceConnectedApp`, `SlackBot`, `WorkOSApplication`, `ZitadelApplication`, `ZoomApp`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_client_id* | Yes | Normalized client id for nodes carrying `ThirdPartyApp`. |
| *_ont_enabled* | Yes | Normalized enabled for nodes carrying `ThirdPartyApp`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `ThirdPartyApp`. |
| *_ont_native_app* | Yes | Normalized native app for nodes carrying `ThirdPartyApp`. |
| *_ont_protocol* | Yes | Normalized protocol for nodes carrying `ThirdPartyApp`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeService)-[:HAS_SERVICE_INSTANCE]->(:ThirdPartyApp)`

- `(:Tenant)-[:RESOURCE]->(:ThirdPartyApp)`

- `(:ThirdPartyApp)-[:BELONGS_TO]->(:Tenant)`

- `(:ThirdPartyApp)-[:CREATED]->(:UserGroup)`

- `(:ThirdPartyApp)-[:DEFINES]->(:PermissionRole)`

- `(:ThirdPartyApp)-[:FEDERATES_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_on | Okta app setting that names the tenant, such as settings.app.domain. |
    | sign_on_mode | Okta sign-on mode of the app, such as SAML_2_0 or BROWSER_PLUGIN. |

- `(:ThirdPartyApp)-[:HAS_SECRET]->(:APIKey)`

- `(:ThirdPartyApp)-[:HAS_SERVICE_ACCOUNT]->(:UserAccount)`

- `(:ThirdPartyApp)-[:MEMBER_OF]->(:UserGroup)`

- `(:ThirdPartyApp)-[:OWNED_BY]->(:UserAccount)`

- `(:ThirdPartyApp)-[:SERVICE_PRINCIPAL]->(:ServiceAccount)`

- `(:User)-[:AUTHORIZED]->(:ThirdPartyApp)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:UserAccount)-[:APPLICATION]->(:ThirdPartyApp)`

- `(:UserAccount)-[:AUTHORIZED]->(:ThirdPartyApp)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Value sourced from `scopes`. |

- `(:UserAccount)-[:USES]->(:ThirdPartyApp)`

- `(:UserGroup)-[:APPLICATION]->(:ThirdPartyApp)`

(ontology-user)=
### User

A canonical person or agent aggregated across provider user accounts.

> **Abstract Ontology Node**: This is a dedicated canonical node created separately from provider-specific nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Canonical user identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| active |  | Whether the user is active, or null when unknown. |
| email | Yes | User's primary email address. |
| firstname |  | User's first name. |
| fullname |  | User's full name. |
| lastname |  | User's last name. |
| normalized_email | Yes | Trimmed, lowercase primary email for indexed case-insensitive identity matching; not a unique identifier. |

#### Relationships

- `(:User)-[:AUTHORIZED]->(:ThirdPartyApp)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:User)-[:HAS_ACCOUNT]->(:UserAccount)`: `HAS_ACCOUNT` is the canonical relationship name from `User` to `UserAccount`. This constraint validates existing relationships and does not create them.

- `(:User)-[:OWNS]->(:APIKey)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:User)-[:OWNS]->(:Device)`: generated by analysis job `Ontology - Devices OWNS relationship linking`.

(ontology-useraccount)=
### UserAccount

An identity on a specific system or service.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `ADUser`, `AWSSSOUser`, `AWSUser`, `AirbyteUser`, `AnthropicUser`, `BasetenUser`, `BitbucketUser`, `CloudflareMember`, `DatabricksAccountUser`, `DatabricksUser`, `DevinUser`, `DuoUser`, `EntraUser`, `FireworksUser`, `FivetranUser`, `GSuiteUser`, `GitHubUser`, `GitLabUser`, `GoogleWorkspaceUser`, `HexUser`, `HuntressUser`, `JiraUser`, `JumpCloudUser`, `KeycloakUser`, `KubernetesUser`, `LangSmithUser`, `LastpassUser`, `MiradoreUser`, `ModalUser`, `NeonOrganizationMember`, `NetlifyUser`, `NotionUser`, `OCIUser`, `OktaUser`, `OnePasswordUser`, `OpenAIUser`, `OpsgenieUser`, `PagerDutyUser`, `PylonUser`, `RailwayUser`, `SalesforceUser`, `ScalewayUser`, `SentryUser`, `SlackUser`, `SnipeitUser`, `SnowflakeUser`, `SpaceliftUser`, `SubImageTeamMember`, `SupabaseOrganizationMember`, `TailscaleUser`, `VercelUser`, `WorkOSDirectoryUser`, `WorkOSUser`, `ZendeskUser`, `ZitadelUser`, `ZoomUser`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_active* | Yes | Normalized active for nodes carrying `UserAccount`. |
| *_ont_email* | Yes | Normalized email for nodes carrying `UserAccount`. |
| *_ont_firstname* | Yes | Normalized firstname for nodes carrying `UserAccount`. |
| *_ont_fullname* | Yes | Normalized fullname for nodes carrying `UserAccount`. |
| *_ont_has_mfa* | Yes | Normalized has mfa for nodes carrying `UserAccount`. |
| *_ont_inactive* | Yes | Normalized inactive for nodes carrying `UserAccount`. |
| *_ont_lastactivity* | Yes | Normalized lastactivity for nodes carrying `UserAccount`. |
| *_ont_lastname* | Yes | Normalized lastname for nodes carrying `UserAccount`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_username* | Yes | Normalized username for nodes carrying `UserAccount`. |

#### Relationships

- `(:APIKey)-[:OWNED_BY]->(:UserAccount)`: `OWNED_BY` is the canonical relationship name from `APIKey` to `UserAccount`. This constraint validates existing relationships and does not create them.

- `(:CodeRepository)-[:OWNER]->(:UserAccount)`

- `(:ComputeCluster)-[:RESOURCE]->(:UserAccount)`

- `(:FileStorage)-[:CREATED_BY]->(:UserAccount)`

- `(:PermissionRole)-[:ALLOWED_BY]->(:UserAccount)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permission_set_arn | ARN of the IAM Identity Center permission set that grants this relationship. |

- `(:PermissionRole)-[:MAPS_TO]->(:UserAccount)`

- `(:Secret)-[:CREATED_BY]->(:UserAccount)`

- `(:Secret)-[:UPDATED_BY]->(:UserAccount)`

- `(:SecurityIssue)-[:AFFECTS]->(:UserAccount)`

- `(:SecurityIssue)-[:ASSIGNED_TO]->(:UserAccount)`

- `(:SecurityIssue)-[:DISMISSED_BY]->(:UserAccount)`

- `(:ServiceAccount)-[:CREATED_BY]->(:UserAccount)`

- `(:Tenant)-[:HAS_USER]->(:UserAccount)`

- `(:Tenant)-[:RESOURCE]->(:UserAccount)`

- `(:ThirdPartyApp)-[:HAS_SERVICE_ACCOUNT]->(:UserAccount)`

- `(:ThirdPartyApp)-[:OWNED_BY]->(:UserAccount)`

- `(:User)-[:HAS_ACCOUNT]->(:UserAccount)`: `HAS_ACCOUNT` is the canonical relationship name from `User` to `UserAccount`. This constraint validates existing relationships and does not create them.

- `(:UserAccount)-[:ADMIN_OF]->(:Tenant)`

- `(:UserAccount)-[:ADMIN_OF]->(:UserGroup)`

- `(:UserAccount)-[:APPLICATION]->(:ThirdPartyApp)`

- `(:UserAccount)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:UserAccount)-[:ASSUMED_ROLE_WITH_SAML]->(:PermissionRole)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | first_seen_in_time_window | Timestamp when this relationship was first observed in the current time window. |
    | last_event_id | ID of the CloudTrail event at `last_used`. |
    | last_used | Timestamp when this relationship was last observed in use. |
    | times_used | Number of times this relationship was observed in use. |

- `(:UserAccount)-[:ASSUME_ROLE]->(:PermissionRole)`

- `(:UserAccount)-[:AUTHORIZED]->(:ThirdPartyApp)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Value sourced from `scopes`. |

- `(:UserAccount)-[:AWS_ACCESS_KEY]->(:APIKey)`

- `(:UserAccount)-[:BELONGS_TO]->(:Tenant)`

- `(:UserAccount)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:UserAccount)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_ASSUME_IDENTITY]->(:UserAccount)`

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserAccount)-[:CAN_SIGN_ON_TO]->(:UserAccount)`

- `(:UserAccount)-[:COMMITTED_TO]->(:CodeRepository)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | commit_count | Number of commits made by the user to the project. |
    | first_commit_date | Timestamp of the user's oldest commit to the project. |
    | last_commit_date | Timestamp of the user's most recent commit to the project. |

- `(:UserAccount)-[:CREATED]->(:APIKey)`

- `(:UserAccount)-[:CREATED]->(:UserGroup)`

- `(:UserAccount)-[:DIRECT_COLLAB_ADMIN]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_MAINTAIN]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_MODERATE]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_READ]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_TRIAGE]->(:CodeRepository)`

- `(:UserAccount)-[:DIRECT_COLLAB_WRITE]->(:CodeRepository)`

- `(:UserAccount)-[:GOVERNED_BY]->(:NetworkAccessControl)`

- `(:UserAccount)-[:HAS]->(:APIKey)`

- `(:UserAccount)-[:HAS_IDENTITY]->(:IdentityProvider)`

- `(:UserAccount)-[:HAS_PERMISSION_SET]->(:PermissionRole)`

- `(:UserAccount)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `UserAccount` to `PermissionRole`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | authorization_id | ZITADEL authorization ID. |
    | created_on | When the role was granted. |
    | granted_by | Name of the role that created the grant. |
    | organization_id | ID of the organization that the authorization was granted in. |

- `(:UserAccount)-[:INHERITED_MEMBER_OF]->(:UserGroup)`

- `(:UserAccount)-[:INHERITED_OWNER_OF]->(:UserGroup)`

- `(:UserAccount)-[:MAINTAINER]->(:UserGroup)`

- `(:UserAccount)-[:MAPS_TO]->(:UserAccount)`

- `(:UserAccount)-[:MAPS_TO]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_AWS_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_GSUITE_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OCID_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confirmed | Value sourced from `confirmed`. |
    | created_at | When the membership was created. |
    | deleted_at | Value sourced from `deleted_at`. |
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | invite_id | Id of the outstanding invitation, when there is one. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | joined_at | Value sourced from `joined_at`. |
    | joined_from | Value sourced from `joinedFrom`. |
    | last_active_at | Value sourced from `last_active_at`. |
    | managed_by_directory_sync | Whether this membership is provisioned by directory sync. |
    | member_id | Value sourced from `member_id`. |
    | member_role | Value sourced from `member_role`. |
    | membership_id | Id of the membership row in this team. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |
    | pending | Whether an invitation to this team is still outstanding. |
    | role | Value sourced from `role`. |
    | site_access | Which of the team's sites this member can reach (`all`, `none`, ...). |
    | updated_at | When the membership was last modified. |

- `(:UserAccount)-[:MEMBER_OF]->(:UserGroup)`: `MEMBER_OF` is the canonical relationship name from `UserAccount` to `UserGroup`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | access_level | Numeric GitLab access level for the group membership. |
    | role | Value sourced from `role`. |

- `(:UserAccount)-[:MEMBER_OF_DUO_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF_OKTA_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF_SSO_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_ADMIN]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_MAINTAIN]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_MODERATE]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_READ]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_TRIAGE]->(:CodeRepository)`

- `(:UserAccount)-[:OUTSIDE_COLLAB_WRITE]->(:CodeRepository)`

- `(:UserAccount)-[:OWNER_GSUITE_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:OWNER_OF]->(:UserGroup)`

- `(:UserAccount)-[:OWNS]->(:APIKey)`

- `(:UserAccount)-[:REPORTS_TO]->(:UserAccount)`

- `(:UserAccount)-[:RESOURCE]->(:Tenant)`

- `(:UserAccount)-[:TAGGED]->(:Tag)`

- `(:UserAccount)-[:UNAFFILIATED]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

- `(:UserAccount)-[:USES]->(:ThirdPartyApp)`

- `(:UserGroup)-[:HAS_MEMBER]->(:UserAccount)`

(ontology-usergroup)=
### UserGroup

A cross-provider UserGroup resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `ADGroup`, `AWSGroup`, `AWSSSOGroup`, `CircleCIGroup`, `DatabricksAccountGroup`, `DatabricksGroup`, `DuoGroup`, `EntraGroup`, `GSuiteGroup`, `GitHubTeam`, `GitLabGroup`, `GoogleWorkspaceGroup`, `HexGroup`, `KeycloakGroup`, `KubernetesGroup`, `LangSmithUserGroup`, `OCIGroup`, `OktaGroup`, `OnePasswordGroup`, `OpsgenieTeam`, `PagerDutyTeam`, `PylonTeam`, `SalesforceGroup`, `ScalewayGroup`, `SentryTeam`, `SlackGroup`, `TailscaleGroup`, `VercelAccessGroup`, `ZoomGroup`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_description* |  | Normalized description for nodes carrying `UserGroup`. |
| *_ont_email* | Yes | Normalized email for nodes carrying `UserGroup`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `UserGroup`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:CodeRepository)-[:MEMBER_OF]->(:UserGroup)`

- `(:ComputeCluster)-[:RESOURCE]->(:UserGroup)`

- `(:PermissionRole)-[:ALLOWED_BY]->(:UserGroup)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permission_set_arn | ARN of the IAM Identity Center permission set that grants this relationship. |

- `(:PermissionRole)-[:MAPS_TO]->(:UserGroup)`

- `(:PermissionRole)-[:OCI_POLICY_REFERENCE]->(:UserGroup)`

- `(:ServiceAccount)-[:MEMBER_OF]->(:UserGroup)`: `MEMBER_OF` is the canonical relationship name from `ServiceAccount` to `UserGroup`. This constraint validates existing relationships and does not create them.

- `(:Tenant)-[:RESOURCE]->(:UserGroup)`

- `(:ThirdPartyApp)-[:CREATED]->(:UserGroup)`

- `(:ThirdPartyApp)-[:MEMBER_OF]->(:UserGroup)`

- `(:UserAccount)-[:ADMIN_OF]->(:UserGroup)`

- `(:UserAccount)-[:CREATED]->(:UserGroup)`

- `(:UserAccount)-[:INHERITED_MEMBER_OF]->(:UserGroup)`

- `(:UserAccount)-[:INHERITED_OWNER_OF]->(:UserGroup)`

- `(:UserAccount)-[:MAINTAINER]->(:UserGroup)`

- `(:UserAccount)-[:MAPS_TO]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_AWS_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_GSUITE_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OCID_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF]->(:UserGroup)`: `MEMBER_OF` is the canonical relationship name from `UserAccount` to `UserGroup`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | access_level | Numeric GitLab access level for the group membership. |
    | role | Value sourced from `role`. |

- `(:UserAccount)-[:MEMBER_OF_DUO_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF_OKTA_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:MEMBER_OF_SSO_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:OWNER_GSUITE_GROUP]->(:UserGroup)`

- `(:UserAccount)-[:OWNER_OF]->(:UserGroup)`

- `(:UserGroup)-[:ADMIN]->(:CodeRepository)`

- `(:UserGroup)-[:ALLOWED_BY]->(:PermissionRole)`

- `(:UserGroup)-[:APPLICATION]->(:ThirdPartyApp)`

- `(:UserGroup)-[:ASSIGNED_TO]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | permissions | Workspace permissions granted to the account principal. |

- `(:UserGroup)-[:CAN_ACCESS]->(:CodeRepository)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | access_level | Numeric GitLab access level granted to the group. |

- `(:UserGroup)-[:CAN_ACCESS]->(:Tenant)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_condition | Whether every grant path to the project is gated by an IAM rule condition. |

- `(:UserGroup)-[:CAN_ADMINISTER]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/listClusterAdminCredential/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeCluster)`
  - Evaluated permissions: `Microsoft.ContainerService/managedClusters/runCommand/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeInstance)`
  - Evaluated permissions: `Microsoft.Compute/virtualMachines/extensions/write`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/runCommands/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputePod)`
  - Evaluated permissions: `Microsoft.ContainerInstance/containerGroups/containers/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:ComputeService)`
  - Evaluated permissions: `Microsoft.App/containerApps/getAuthtoken/action`, `Microsoft.App/containerApps/write`; data plane only: `Microsoft.App/containerApps/exec/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_EXEC]->(:Function)`
  - Evaluated permissions: `Microsoft.Web/sites/extensions/write`, `Microsoft.Web/sites/publishxml/action`, `Microsoft.Web/sites/write`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:CAN_LOGIN]->(:ComputeInstance)`
  - Evaluated permissions: data plane only: `Microsoft.Compute/virtualMachines/login/action`, `Microsoft.Compute/virtualMachines/loginAsAdmin/action`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_permissions | Permissions from the permission relationship file that the role assignments grant on the target. |
    | role_assignment_ids | Ids of the `AzureRoleAssignment` nodes whose role and scope grant this permission. |

- `(:UserGroup)-[:EXTENDS]->(:UserGroup)`

- `(:UserGroup)-[:GRANTS]->(:PermissionRole)`

- `(:UserGroup)-[:HAS_MEMBER]->(:UserAccount)`

- `(:UserGroup)-[:HAS_PERMISSION_SET]->(:PermissionRole)`

- `(:UserGroup)-[:HAS_ROLE]->(:PermissionRole)`: `HAS_ROLE` is the canonical relationship name from `UserGroup` to `PermissionRole`. This constraint validates existing relationships and does not create them.

- `(:UserGroup)-[:INHERITED_MEMBER_OF]->(:UserGroup)`

- `(:UserGroup)-[:INHERITED_OWNER_OF]->(:UserGroup)`

- `(:UserGroup)-[:IN_WORKSPACE]->(:Tenant)`

- `(:UserGroup)-[:MAINTAIN]->(:CodeRepository)`

- `(:UserGroup)-[:MEMBER_GSUITE_GROUP]->(:UserGroup)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Value sourced from `role`. |

- `(:UserGroup)-[:MEMBER_OF]->(:UserGroup)`: `MEMBER_OF` is the canonical relationship name from `UserGroup` to `UserGroup`. This constraint validates existing relationships and does not create them.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Value sourced from `role`. |

- `(:UserGroup)-[:MEMBER_OF_TEAM]->(:UserGroup)`

- `(:UserGroup)-[:OWNER_GSUITE_GROUP]->(:UserGroup)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Value sourced from `role`. |

- `(:UserGroup)-[:OWNER_OF]->(:UserGroup)`
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Value sourced from `role`. |

- `(:UserGroup)-[:READ]->(:CodeRepository)`

- `(:UserGroup)-[:SUBGROUP_OF]->(:UserGroup)`

- `(:UserGroup)-[:TRIAGE]->(:CodeRepository)`

- `(:UserGroup)-[:WRITE]->(:CodeRepository)`

(ontology-virtualnetwork)=
### VirtualNetwork

A cross-provider VirtualNetwork resource in Cartography's ontology.

> **Semantic Label**: This label is applied directly to provider-specific nodes; it does not create a separate node.

> **Implementations**: `AWSVpc`, `AzureVirtualNetwork`, `GCPVpc`, `ScalewayVpc`.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| *_ont_cidr* | Yes | Normalized cidr for nodes carrying `VirtualNetwork`. |
| *_ont_name* | Yes | Normalized name for nodes carrying `VirtualNetwork`. |
| *_ont_region* | Yes | Normalized region for nodes carrying `VirtualNetwork`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ComputeInstance)-[:MEMBER_OF_GCP_VPC]->(:VirtualNetwork)`: generated by analysis job `GCP Instance to VPC derived relationship analysis`.

- `(:Database)-[:ASSOCIATED_WITH]->(:VirtualNetwork)`

- `(:Database)-[:MEMBER_OF_AWS_VPC]->(:VirtualNetwork)`

- `(:NetworkAccessControl)-[:MEMBER_OF]->(:VirtualNetwork)`

- `(:Subnet)-[:MEMBER_OF_AWS_VPC]->(:VirtualNetwork)`

- `(:Tenant)-[:RESOURCE]->(:VirtualNetwork)`

- `(:VirtualNetwork)-[:CONTAINS]->(:Subnet)`

- `(:VirtualNetwork)-[:HAS]->(:Subnet)`

- `(:VirtualNetwork)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(:NetworkAccessControl)`

- `(:VirtualNetwork)-[:RESOURCE]->(:LoadBalancer)`

- `(:VirtualNetwork)-[:RESOURCE]->(:NetworkAccessControl)`

- `(:VirtualNetwork)-[:TAGGED]->(:Tag)`
