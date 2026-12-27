# BloodHound queries

## Coming from BloodHound

The schema follows BloodHound CE's, adapted to Cartography's naming
conventions, so BloodHound queries translate mechanically:

- **Node labels** are the BloodHound kind prefixed with `AD`: `User` becomes
  `ADUser`, and `Base` becomes `ADObject`.
- **Relationship types** are the BloodHound edge name in UPPER_SNAKE, with
  acronyms kept whole: `MemberOf` becomes `MEMBER_OF` and `GPLink` becomes
  `GP_LINK`. Directions match BloodHound CE.
- **Node properties** keep BloodHound's lowercase names (`objectid`, `name`,
  `domainsid`, `samaccountname`, `hasspn`, `enabled`, ...), except that times
  are datetimes rather than epoch seconds.
- **Edge properties** use snake_case: `isprimarygroup` becomes
  `is_primary_group`, `trusttype` becomes `trust_type`, `transitive` stays
  `transitive`, `tgtdelegation` becomes `tgt_delegation`, and
  `trustattributesinbound` / `trustattributesoutbound` become
  `trust_attributes_inbound` / `trust_attributes_outbound`. BloodHound's
  `spoofsidhistoryblocked` becomes `spoof_sid_history_blocked`, also exposed
  as `sid_filtering_enabled` for readers familiar with AD terminology.

| BloodHound edge | Cartography relationship |
|---|---|
| `MemberOf` | `(:ADObject)-[:MEMBER_OF]->(:ADGroup)` |
| `Contains` | `(:ADObject)-[:CONTAINS]->(:ADObject)` |
| `GPLink` | `(:ADGPO)-[:GP_LINK]->(:ADObject)` |
| `SameForestTrust` | `(:ADDomain)-[:SAME_FOREST_TRUST]->(:ADDomain)` |
| `CrossForestTrust` | `(:ADDomain)-[:CROSS_FOREST_TRUST]->(:ADDomain)` |

This release imports the edges above. ACL, host-access and delegation edges
are not imported yet. Cartography does not compute BloodHound CE's Tier Zero
tags (`system_tags`, `highvalue`).

Example queries, BloodHound first, then Cartography:

Kerberoastable users:

```cypher
MATCH (u:User {hasspn: true, enabled: true}) RETURN u
```

```cypher
MATCH (u:ADUser {hasspn: true, enabled: true}) RETURN u
```

Everyone in Domain Admins, through nested groups:

```cypher
MATCH p = (n)-[:MemberOf*1..]->(g:Group) WHERE g.objectid ENDS WITH '-512' RETURN p
```

```cypher
MATCH p = (n:ADObject)-[:MEMBER_OF*1..]->(g:ADGroup) WHERE g.objectid ENDS WITH '-512' RETURN p
```

Computers a GPO applies to:

```cypher
MATCH p = (:GPO {name: $gpo})-[:GPLink]->()-[:Contains*1..]->(:Computer) RETURN p
```

```cypher
MATCH p = (:ADGPO {name: $gpo})-[:GP_LINK]->()-[:CONTAINS*1..]->(:ADComputer) RETURN p
```

Domain trusts:

```cypher
MATCH p = (:Domain)-[:SameForestTrust|CrossForestTrust]->(:Domain) RETURN p
```

```cypher
MATCH p = (:ADDomain)-[:SAME_FOREST_TRUST|CROSS_FOREST_TRUST]->(:ADDomain) RETURN p
```

Enabled users whose password is over a year old (times are datetimes, not
epoch seconds):

```cypher
MATCH (u:User {enabled: true})
WHERE u.pwdlastset < (datetime().epochSeconds - 365 * 86400)
RETURN u
```

```cypher
MATCH (u:ADUser {enabled: true})
WHERE u.pwdlastset < datetime() - duration('P365D')
RETURN u
```
