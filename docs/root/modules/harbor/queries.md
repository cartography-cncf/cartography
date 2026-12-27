# Harbor queries

## Find running containers with critical vulnerabilities

```cypher
MATCH (c:Container)-[:RESOLVED_IMAGE]->(img:HarborImage)<-[r:AFFECTS]-(f:HarborImageFinding)
WHERE r.severity = 'Critical'
RETURN c.name, img.uri, img.digest, f.name, r.status
```

`RESOLVED_IMAGE` exists after the `ontology` module runs.

## Find available fixes for an image

```cypher
MATCH (img:HarborImage {id: 'harbor.example.com@sha256:...'})<-[:APPLIES_TO]-(fix:HarborFix)
MATCH (p:HarborPackage)-[:SHOULD_UPDATE_TO]->(fix)-[:APPLIES_TO]->(f:HarborImageFinding)-[r:AFFECTS]->(img)
RETURN p.name, p.version, fix.version, f.name, r.severity
```

## Find images that Harbor has not scanned

```cypher
MATCH (project:HarborProject)-[:CONTAINS]->(repo:HarborRepository)-[:CONTAINS]->(img:HarborImage {type: 'image'})
WHERE img.scan_status IS NULL OR img.scan_status <> 'Success'
RETURN project.name, repo.name, img.digest, img.scan_status
```

## Find public projects that don't block vulnerable images

```cypher
MATCH (project:HarborProject {public: true})
WHERE NOT coalesce(project.prevent_vulnerable_images, false)
RETURN project.name, project.auto_scan
```

## Find where a package is deployed, whichever tool reported it

This query needs `--harbor-sync-sboms` for images that only Harbor scanned.

```cypher
MATCH (p:PackageVersion {name: 'openssl'})-[:DEPLOYED]->(img:Image)
OPTIONAL MATCH (c:Container)-[:RESOLVED_IMAGE]->(img)
RETURN p.type, p.version, img._ont_digest, collect(c.name) AS containers
```
