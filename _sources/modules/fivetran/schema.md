<!-- Generated from the data model. Do not edit manually. -->

## Fivetran Schema

```mermaid
graph LR
    FivetranAccount -- RESOURCE --> FivetranAccountLogService
    FivetranAccount -- RESOURCE --> FivetranConnection
    FivetranAccount -- RESOURCE --> FivetranDestination
    FivetranAccount -- RESOURCE --> FivetranGroup
    FivetranAccount -- RESOURCE --> FivetranGroupLogService
    FivetranAccount -- RESOURCE --> FivetranRole
    FivetranAccount -- RESOURCE --> FivetranTeam
    FivetranAccount -- RESOURCE --> FivetranUser
    FivetranConnection -- CONNECTED_BY --> FivetranUser
    FivetranGroup -- FORWARDS_LOGS_TO --> FivetranGroupLogService
    FivetranGroup -- RESOURCE --> FivetranConnection
    FivetranGroup -- RESOURCE --> FivetranDestination
    FivetranTeam -- HAS_TEAM_CONNECTION_ROLE --> FivetranConnection
    FivetranTeam -- HAS_TEAM_GROUP_ROLE --> FivetranGroup
    FivetranUser -- HAS_DIRECT_CONNECTION_ROLE --> FivetranConnection
    FivetranUser -- HAS_ROLE --> FivetranRole
    FivetranUser -- MEMBER_OF --> FivetranGroup
    FivetranUser -- MEMBER_OF --> FivetranTeam
```

### FivetranAccount

The verified Fivetran account that owns the synced governance records.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Fivetran account ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| account_log_forwarding_collected |  | Whether the latest sync collected account-level log forwarding. |
| direct_connection_roles_collected |  | Whether the latest sync collected direct user connection roles. |
| group_log_forwarding_collected |  | Whether the latest sync collected destination-level log forwarding. |
| name |  | Display name of the account. |
| team_access_collected |  | Whether the latest sync collected teams and their memberships and grants. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranAccountLogService)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranConnection)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranDestination)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranGroup)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranGroupLogService)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranRole)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranTeam)`: The account contains this resource.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranUser)`: The account contains this resource.

### FivetranAccountLogService

The external log service configured for the whole account.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account-scoped log service ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| enabled |  | Whether forwarding is configured as enabled, not a delivery health check. |
| provider_id | Yes | Fivetran log service ID. |
| service |  | External log service type. |

#### Relationships

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranAccountLogService)`: The account contains this resource.

### FivetranConnection

Connection governance metadata, without any source configuration or sync payloads.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account ID and provider ID joined with a slash. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| connected_by |  | Provider ID of the user who connected this connection. |
| created_at |  | Time the connection was created. |
| failed_at |  | Time of the most recent failed sync. |
| group_id |  | Provider ID of the group that contains the connection. |
| hybrid_deployment_agent_id |  | ID of the hybrid deployment agent used by this connection, when reported. |
| networking_method |  | Fivetran networking method for the source connection, when reported. |
| paused |  | Whether the connection is paused. |
| private_link_id |  | ID of the private link used by this connection, when reported. |
| provider_id | Yes | ID within the Fivetran account. |
| proxy_agent_id |  | ID of the proxy agent used by this connection, when reported. |
| schema |  | Connection schema name. |
| service |  | Connector service type. |
| setup_state |  | Current setup state. |
| succeeded_at |  | Time of the most recent successful sync. |
| sync_frequency |  | Sync frequency in minutes. |
| sync_state |  | Current sync state. |

#### Relationships

- `(:FivetranConnection)-[:CONNECTED_BY]->(:FivetranUser)`: The user connected this connection.

- `(:FivetranUser)-[:HAS_DIRECT_CONNECTION_ROLE]->(:FivetranConnection)`: The user has a connection role reported by the user membership API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranTeam)-[:HAS_TEAM_CONNECTION_ROLE]->(:FivetranConnection)`: The team has an explicit role on the connection, reported by the team API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranConnection)`: The account contains this resource.

- `(:FivetranGroup)-[:RESOURCE]->(:FivetranConnection)`: The group contains this destination or connection.

### FivetranDestination

Destination governance metadata, without any destination configuration.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account ID and provider ID joined with a slash. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| group_id |  | Provider ID of the group, identical to the destination provider ID. |
| networking_method |  | Configured networking method. |
| provider_id | Yes | ID within the Fivetran account. |
| region |  | Destination region. |
| service |  | Destination service type. |
| setup_status |  | Destination setup status. |
| time_zone_offset |  | Destination time zone offset. |

#### Relationships

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranDestination)`: The account contains this resource.

- `(:FivetranGroup)-[:RESOURCE]->(:FivetranDestination)`: The group contains this destination or connection.

### FivetranGroup

A Fivetran group. Its destination, once set up, has the same provider ID.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account ID and provider ID joined with a slash. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Time the group was created. |
| name |  | Group display name. |
| provider_id | Yes | ID within the Fivetran account. |

#### Relationships

- `(:FivetranGroup)-[:FORWARDS_LOGS_TO]->(:FivetranGroupLogService)`: This external log service is configured for the group.

- `(:FivetranTeam)-[:HAS_TEAM_GROUP_ROLE]->(:FivetranGroup)`: The team has an explicit role on the group, reported by the team API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranUser)-[:MEMBER_OF]->(:FivetranGroup)`: The user is a member of the group with the reported role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role returned by the group membership listing. |

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranGroup)`: The account contains this resource.

- `(:FivetranGroup)-[:RESOURCE]->(:FivetranConnection)`: The group contains this destination or connection.

- `(:FivetranGroup)-[:RESOURCE]->(:FivetranDestination)`: The group contains this destination or connection.

### FivetranGroupLogService

An external log service scoped to one destination (Fivetran group).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account-scoped log service ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| enabled |  | Whether forwarding is configured as enabled, not a delivery health check. |
| provider_id | Yes | Fivetran log service ID. |
| service |  | External log service type. |

#### Relationships

- `(:FivetranGroup)-[:FORWARDS_LOGS_TO]->(:FivetranGroupLogService)`: This external log service is configured for the group.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranGroupLogService)`: The account contains this resource.

### FivetranRole

A predefined or custom role definition, keyed by its name within the account.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account ID and provider ID joined with a slash. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| description |  | Provider description of the role. |
| is_custom |  | Whether this is a custom role. |
| is_deprecated |  | Whether the role is deprecated. |
| name |  | Fivetran role name. |
| provider_id | Yes | ID within the Fivetran account. |
| replacement_role_name |  | Name of the replacement role, if supplied. |
| scope |  | Types of resources the role manages. |

#### Relationships

- `(:FivetranUser)-[:HAS_ROLE]->(:FivetranRole)`: The user has this account-level role.

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranRole)`: The account contains this resource.

### FivetranTeam

A team listed by Fivetran, not a computed set of users with effective access.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account-scoped team ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Team display name. |
| provider_id | Yes | Fivetran team ID. |

#### Relationships

- `(:FivetranTeam)-[:HAS_TEAM_CONNECTION_ROLE]->(:FivetranConnection)`: The team has an explicit role on the connection, reported by the team API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranTeam)-[:HAS_TEAM_GROUP_ROLE]->(:FivetranGroup)`: The team has an explicit role on the group, reported by the team API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranUser)-[:MEMBER_OF]->(:FivetranTeam)`: The user is a member of the team with the reported team role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranTeam)`: The account contains this resource.

### FivetranUser

A user or service account in the Fivetran account.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Account ID and provider ID joined with a slash. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| active |  | Whether the account user is active. |
| created_at |  | Time the user was created. |
| email | Yes | Email address of the user. |
| family_name |  | Family name of the user. |
| given_name |  | Given name of the user. |
| has_api_key |  | Whether the user has an assigned API key, including expired keys. Unknown when omitted. |
| invited |  | Whether the user is invited, if supplied. |
| logged_in_at |  | Time the user most recently signed in. |
| provider_id | Yes | ID within the Fivetran account. |
| role |  | Account role reported for the user, or null when Fivetran reports none. |
| user_type |  | Kind of Fivetran user. |
| verified |  | Whether the user has been verified. |
| *_ont_active* | Yes | Normalized field sourced from `active`. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_firstname* | Yes | Normalized field sourced from `given_name`. |
| *_ont_lastactivity* | Yes | Normalized field sourced from `logged_in_at`. |
| *_ont_lastname* | Yes | Normalized field sourced from `family_name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:FivetranConnection)-[:CONNECTED_BY]->(:FivetranUser)`: The user connected this connection.

- `(:User)-[:HAS_ACCOUNT]->(:FivetranUser)`: generated by analysis job `Ontology - UserAccount HAS_ACCOUNT User linking by normalized email`.

- `(:FivetranUser)-[:HAS_DIRECT_CONNECTION_ROLE]->(:FivetranConnection)`: The user has a connection role reported by the user membership API.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranUser)-[:HAS_ROLE]->(:FivetranRole)`: The user has this account-level role.

- `(:FivetranUser)-[:MEMBER_OF]->(:FivetranGroup)`: The user is a member of the group with the reported role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role returned by the group membership listing. |

- `(:FivetranUser)-[:MEMBER_OF]->(:FivetranTeam)`: The user is a member of the team with the reported team role.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | role | Role reported by the membership endpoint. |

- `(:FivetranAccount)-[:RESOURCE]->(:FivetranUser)`: The account contains this resource.
