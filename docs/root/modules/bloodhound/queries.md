# Find enabled accounts by domain

This query shows enabled accounts and the time SharpHound observed them.
Compare `collected_at` with `lastupdated` to distinguish the collection time
from the Cartography sync time.

```cypher
MATCH (d:ADDomain)-[:RESOURCE]->(u:ADUser)
WHERE u.enabled = true
RETURN d.name, u.samaccountname, u.email, u.collected_at, u.lastupdated
ORDER BY d.name, u.samaccountname
```
