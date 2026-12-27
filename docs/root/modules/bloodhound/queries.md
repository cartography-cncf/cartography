# Find members of Domain Admins

Replace the example domain SID with yours. The relative identifier
`512` identifies Domain Admins even if the group has been renamed.

```cypher
MATCH (p:ADObject)-[:MEMBER_OF*1..]->(:ADGroup {id: 'S-1-5-21-111-222-333-512'})
WHERE p:ADUser OR p:ADComputer
RETURN DISTINCT p.name, p.id
ORDER BY p.name
```

This query includes direct, nested, and primary group membership.
Membership can cross domains. Both endpoints must exist in the graph when Cartography loads the membership.
