<!-- Generated from the data model. Do not edit manually. -->

## BloodHound Schema

```mermaid
graph LR
    ADDomain -- CROSS_FOREST_TRUST --> ADDomain
    ADDomain -- RESOURCE --> ADComputer
    ADDomain -- RESOURCE --> ADContainer
    ADDomain -- RESOURCE --> ADGPO
    ADDomain -- RESOURCE --> ADGroup
    ADDomain -- RESOURCE --> ADOU
    ADDomain -- RESOURCE --> ADUser
    ADDomain -- SAME_FOREST_TRUST --> ADDomain
```

### ADComputer

An Active Directory computer account, keyed by SID.

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| enabled |  | Whether the machine account is enabled. |
| haslaps |  | Whether LAPS manages the local administrator password. |
| hostname | Yes | Host name: the first label of the computer's DNS name. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| isdc |  | Whether the computer is a domain controller. |
| lastlogon |  | Last logon on the queried DC (UTC). Not replicated. |
| lastlogontimestamp |  | Replicated last logon time (UTC). Lags by up to 14 days. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| operatingsystem |  | Operating system reported in AD. |
| primarygroupsid |  | SID of the machine account's primary group. |
| pwdlastset |  | Time the machine password was last set (UTC). |
| samaccountname | Yes | Machine account name, ending in `$`. |
| serviceprincipalnames |  | Service principal names registered on the machine account. |
| sidhistory |  | SIDs in the machine account's SID history. |
| source_uri |  | URI of the collector output file this object was read from. |
| trustedtoauth |  | Whether the computer may use protocol transition for constrained delegation. |
| unconstraineddelegation |  | Whether the computer is trusted for unconstrained delegation. |
| whencreated |  | Creation time (UTC). |

#### Relationships

- `(:Device)-[:OBSERVED_AS]->(:ADComputer)`

- `(:ADDomain)-[:RESOURCE]->(:ADComputer)`: Scopes an AD object to the domain that holds it.

### ADContainer

An Active Directory container, such as `CN=Users`, keyed by GUID.

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| source_uri |  | URI of the collector output file this object was read from. |
| whencreated |  | Creation time (UTC). |

#### Relationships

- `(:ADDomain)-[:RESOURCE]->(:ADContainer)`: Scopes an AD object to the domain that holds it.

### ADDomain

An Active Directory domain, keyed by domain SID.

The domain is the tenant for every AD object imported from it. A domain that
appears only as the target of a trust is kept as a placeholder with
`collected` set to false.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| collected |  | True when the domain itself was in the imported output. False for a placeholder created only because an imported domain trusts it. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| forest_root_id |  | SID of the forest root domain. |
| functionallevel |  | Domain functional level, such as `2016`. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| source_uri |  | URI of the collector output file this object was read from. |
| whencreated |  | Creation time (UTC). |
| *_ont_domain* | Yes | Normalized field sourced from `domain`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ADDomain)-[:CROSS_FOREST_TRUST]->(:ADDomain)`: The source domain trusts the target domain across forests (any trust type other than `ParentChild`, `TreeRoot` or `CrossLink`), so the target's principals can authenticate in the source.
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

- `(:ADDomain)-[:RESOURCE]->(:ADComputer)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:RESOURCE]->(:ADContainer)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:RESOURCE]->(:ADGPO)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:RESOURCE]->(:ADGroup)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:RESOURCE]->(:ADOU)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:RESOURCE]->(:ADUser)`: Scopes an AD object to the domain that holds it.

- `(:ADDomain)-[:SAME_FOREST_TRUST]->(:ADDomain)`: The source domain trusts the target domain in the same forest (`ParentChild`, `TreeRoot` or `CrossLink`), so the target's principals can authenticate in the source.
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

### ADGPO

An Active Directory group policy object, keyed by GUID.

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| gpcpath |  | SYSVOL path of the group policy template. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| source_uri |  | URI of the collector output file this object was read from. |
| whencreated |  | Creation time (UTC). |

#### Relationships

- `(:ADGPO)-[:GP_LINK]->(:ADObject)`: A group policy object is linked to a domain or OU and applies to the objects under it.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | collected_at | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
    | collector_version | Version of the collector that produced the output. |
    | enforced | Whether the link is enforced, so OUs that block inheritance still apply it. |
    | source_uri | URI of the collector output file the edge was read from. |

- `(:ADDomain)-[:RESOURCE]->(:ADGPO)`: Scopes an AD object to the domain that holds it.

### ADGroup

An Active Directory group, keyed by SID.

Built-in groups such as Domain Users carry a domain-prefixed identifier, for
example `EXAMPLE.LOCAL-S-1-5-32-544`.

> **Ontology Mapping**: This node uses the ontology label [`UserGroup`](#ontology-usergroup).

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| admincount |  | Whether AdminSDHolder protects the group, which usually means it is or was privileged. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| samaccountname | Yes | Pre-Windows 2000 group name. |
| source_uri |  | URI of the collector output file this object was read from. |
| whencreated |  | Creation time (UTC). |
| *_ont_description* |  | Normalized field sourced from `description`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:ADObject)-[:MEMBER_OF]->(:ADGroup)`: Membership of a user, computer or group in an AD group, including primary group membership.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | collected_at | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
    | collector_version | Version of the collector that produced the output. |
    | source_uri | URI of the collector output file the edge was read from. |

- `(:ADDomain)-[:RESOURCE]->(:ADGroup)`: Scopes an AD object to the domain that holds it.

### ADOU

An Active Directory organizational unit, keyed by GUID.

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| blocksinheritance |  | Whether the OU blocks GPO inheritance from its parents. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| source_uri |  | URI of the collector output file this object was read from. |
| whencreated |  | Creation time (UTC). |

#### Relationships

- `(:ADDomain)-[:RESOURCE]->(:ADOU)`: Scopes an AD object to the domain that holds it.

### ADUser

An Active Directory user account, keyed by SID.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

> **Additional Labels**: This node also uses `ADObject`.

> **Additional Label Definitions**:
>
> - `ADObject`: An Active Directory object imported from BloodHound collector output. Every AD node carries this label so edges can match a principal of any type by its identifier.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Object identifier: the SID for security principals, the GUID for OUs, GPOs and containers. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| admincount |  | Whether AdminSDHolder protects the account, which usually means it is or was privileged. |
| collected_at |  | Collection time from the collector output, as an ISO 8601 timestamp. SharpHound writes the collector host's local time without an offset. |
| collector_version |  | Version of the collector that produced the output. |
| description |  | LDAP description attribute. |
| displayname |  | Display name. |
| distinguishedname | Yes | LDAP distinguished name. |
| domain |  | FQDN of the domain that holds the object. |
| domainsid |  | SID of the domain that holds the object. |
| dontreqpreauth |  | Whether Kerberos pre-authentication is disabled (AS-REP roastable). |
| email | Yes | Email address from the `mail` attribute. |
| enabled |  | Whether the account is enabled. |
| hasspn |  | Whether the account has a service principal name (Kerberoastable). |
| isaclprotected |  | Whether the object's DACL blocks inheritance from its parent. |
| lastlogon |  | Last logon on the queried DC (UTC). Not replicated. |
| lastlogontimestamp |  | Replicated last logon time (UTC). Lags by up to 14 days. |
| name | Yes | BloodHound display name, such as `USER@EXAMPLE.LOCAL`. |
| objectid | Yes | Same as `id`. Named like BloodHound CE's `objectid` so BloodHound queries carry over. |
| passwordnotreqd |  | Whether the account may have an empty password. |
| primarygroupsid |  | SID of the account's primary group. |
| pwdlastset |  | Time the password was last set (UTC). |
| pwdneverexpires |  | Whether the password never expires. |
| samaccountname | Yes | Pre-Windows 2000 logon name. |
| sensitive |  | Whether the account is marked sensitive and cannot be delegated. |
| serviceprincipalnames |  | Service principal names registered on the account. |
| sidhistory |  | SIDs in the account's SID history. |
| source_uri |  | URI of the collector output file this object was read from. |
| title |  | Job title. |
| trustedtoauth |  | Whether the account may use protocol transition for constrained delegation. |
| unconstraineddelegation |  | Whether the account is trusted for unconstrained delegation. |
| whencreated |  | Creation time (UTC). |
| *_ont_active* | Yes | Normalized field sourced from `enabled`. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_fullname* | Yes | Normalized field sourced from `displayname`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_username* | Yes | Normalized field sourced from `samaccountname`. |

#### Relationships

- `(:User)-[:HAS_ACCOUNT]->(:ADUser)`: generated by analysis job `Ontology - UserAccount HAS_ACCOUNT User linking by normalized email`.

- `(:ADDomain)-[:RESOURCE]->(:ADUser)`: Scopes an AD object to the domain that holds it.
