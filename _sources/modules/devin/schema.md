<!-- Generated from the data model. Do not edit manually. -->

## Devin Schema

```mermaid
graph LR
    DevinEnterprise -- RESOURCE --> DevinGitConnection
    DevinEnterprise -- RESOURCE --> DevinIdpGroup
    DevinEnterprise -- RESOURCE --> DevinMembership
    DevinEnterprise -- RESOURCE --> DevinOrganization
    DevinEnterprise -- RESOURCE --> DevinRepository
    DevinEnterprise -- RESOURCE --> DevinRepositoryGrant
    DevinEnterprise -- RESOURCE --> DevinRole
    DevinEnterprise -- RESOURCE --> DevinServiceUser
    DevinEnterprise -- RESOURCE --> DevinUser
    DevinIdpGroup -- HAS_ROLE --> DevinRole
    DevinMembership -- HAS_ROLE --> DevinRole
    DevinMembership -- VIA_IDP_GROUP --> DevinIdpGroup
    DevinOrganization -- RESOURCE --> DevinIdpGroup
    DevinOrganization -- RESOURCE --> DevinMembership
    DevinOrganization -- RESOURCE --> DevinRepositoryGrant
    DevinRepository -- USES_GIT_CONNECTION --> DevinGitConnection
    DevinRepositoryGrant -- GRANTS_REPOSITORY --> DevinRepository
    DevinRepositoryGrant -- USES_GIT_CONNECTION --> DevinGitConnection
    DevinServiceUser -- HAS_MEMBERSHIP --> DevinMembership
    DevinUser -- HAS_MEMBERSHIP --> DevinMembership
```

### DevinEnterprise

A configured Devin enterprise; upserted each run and never removed by cleanup.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise ID set with `--devin-enterprise-id`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |

#### Relationships

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinGitConnection)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinIdpGroup)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinMembership)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinOrganization)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRepository)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRepositoryGrant)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRole)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinServiceUser)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinUser)`: The enterprise owns this record and scopes its cleanup.

### DevinGitConnection

A Git connection in the Devin enterprise.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| git_connection_id | Yes | Devin Git connection ID. |
| git_provider_type |  | Provider and connection type. |
| host |  | Git provider host. |
| name |  | Connection display name. |

#### Relationships

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinGitConnection)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinRepository)-[:USES_GIT_CONNECTION]->(:DevinGitConnection)`: The repository or grant belongs to this Git connection.

- `(:DevinRepositoryGrant)-[:USES_GIT_CONNECTION]->(:DevinGitConnection)`: The repository or grant belongs to this Git connection.

### DevinIdpGroup

An IdP group and its configured roles in one scope.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | IdP group name reported by Devin. |
| org_id |  | Organization ID; absent for enterprise-level groups. |

#### Relationships

- `(:DevinIdpGroup)-[:HAS_ROLE]->(:DevinRole)`: A role reported for this membership or IdP group in its scope.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinIdpGroup)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinIdpGroup)`: The organization is the scope of this membership, IdP group, or grant.

- `(:DevinMembership)-[:VIA_IDP_GROUP]->(:DevinIdpGroup)`: The IdP group that supplied this inherited membership.

### DevinMembership

Membership per principal, scope, and source, split by group for IdP roles.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| group_name |  | Name of the group that supplied this IdP membership. |
| org_id |  | Organization ID; absent for enterprise membership. |
| principal_id | Yes | Devin user or service user ID. |
| source |  | Membership source: `direct`, `idp`, or `service_user`. |

#### Relationships

- `(:DevinServiceUser)-[:HAS_MEMBERSHIP]->(:DevinMembership)`: The service user holds this membership.

- `(:DevinUser)-[:HAS_MEMBERSHIP]->(:DevinMembership)`: The user holds this membership.

- `(:DevinMembership)-[:HAS_ROLE]->(:DevinRole)`: A role reported for this membership or IdP group in its scope.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinMembership)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinMembership)`: The organization is the scope of this membership, IdP group, or grant.

- `(:DevinMembership)-[:VIA_IDP_GROUP]->(:DevinIdpGroup)`: The IdP group that supplied this inherited membership.

### DevinOrganization

A Devin organization in the enterprise.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Organization name. |
| org_id | Yes | Devin organization ID. |

#### Relationships

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinOrganization)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinIdpGroup)`: The organization is the scope of this membership, IdP group, or grant.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinMembership)`: The organization is the scope of this membership, IdP group, or grant.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinRepositoryGrant)`: The organization is the scope of this membership, IdP group, or grant.

### DevinRepository

A repository visible through one Git connection, not proof of an organization grant.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| connection_key |  | Enterprise-scoped Git connection graph ID. |
| provider_repository_id | Yes | Repository ID from the Git provider. |
| repo_full_name |  | Devin's full repository identifier. |
| repo_path |  | Repository path within the Git connection. |

#### Relationships

- `(:DevinRepositoryGrant)-[:GRANTS_REPOSITORY]->(:DevinRepository)`: An exact repository grant, matched by connection and repository path.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRepository)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinRepository)-[:USES_GIT_CONNECTION]->(:DevinGitConnection)`: The repository or grant belongs to this Git connection.

### DevinRepositoryGrant

A configured organization grant; prefix and depot grants aren't expanded into effective access.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| depot_path |  | Depot path reported by Devin. |
| git_connection_id |  | Devin Git connection ID named by the grant. |
| git_permission_id | Yes | Devin Git permission ID. |
| group_prefix |  | Group prefix for a group grant. |
| org_id |  | Organization receiving the grant. |
| prefix_path |  | Path prefix reported by Devin. |
| read_only |  | True for read-only, false for write-enabled, and absent if unreported. |
| repo_path |  | Path for a repository-specific grant. |

#### Relationships

- `(:DevinRepositoryGrant)-[:GRANTS_REPOSITORY]->(:DevinRepository)`: An exact repository grant, matched by connection and repository path.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRepositoryGrant)`: The enterprise owns this record and scopes its cleanup.

- `(:DevinOrganization)-[:RESOURCE]->(:DevinRepositoryGrant)`: The organization is the scope of this membership, IdP group, or grant.

- `(:DevinRepositoryGrant)-[:USES_GIT_CONNECTION]->(:DevinGitConnection)`: The repository or grant belongs to this Git connection.

### DevinRole

A catalog role, not an enumeration of its underlying permissions.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| is_default |  | Whether this is the default member role of its type. |
| name |  | Role name. |
| role_id | Yes | Devin role ID. |
| role_type |  | Role scope: `enterprise` or `org`. |

#### Relationships

- `(:DevinIdpGroup)-[:HAS_ROLE]->(:DevinRole)`: A role reported for this membership or IdP group in its scope.

- `(:DevinMembership)-[:HAS_ROLE]->(:DevinRole)`: A role reported for this membership or IdP group in its scope.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinRole)`: The enterprise owns this record and scopes its cleanup.

### DevinServiceUser

An active service user in the enterprise or an organization.

> **Ontology Mapping**: This node uses the ontology label [`ServiceAccount`](#ontology-serviceaccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Service user name. |
| service_user_id | Yes | Devin service user ID. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:DevinServiceUser)-[:HAS_MEMBERSHIP]->(:DevinMembership)`: The service user holds this membership.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinServiceUser)`: The enterprise owns this record and scopes its cleanup.

### DevinUser

A human user listed directly or through an IdP group in the enterprise or an organization.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Enterprise-scoped graph ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| email | Yes | User email address. |
| name |  | User display name. |
| user_id | Yes | Devin user ID. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_fullname* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:HAS_ACCOUNT]->(:DevinUser)`: generated by analysis job `Ontology - UserAccount HAS_ACCOUNT User linking by normalized email`.

- `(:DevinUser)-[:HAS_MEMBERSHIP]->(:DevinMembership)`: The user holds this membership.

- `(:DevinEnterprise)-[:RESOURCE]->(:DevinUser)`: The enterprise owns this record and scopes its cleanup.
