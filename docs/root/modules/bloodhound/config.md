# BloodHound configuration

Import Active Directory group membership from a local SharpHound CE ZIP.
Cartography reads the archive without connecting to Active Directory.

## Prerequisites

Use a complete, unfiltered collection of one or more domains in BloodHound data
format version 6. Include both the Group and ObjectProps collection methods.
Protect the ZIP as sensitive data.

## Configure Cartography

Set `--bloodhound-source` to the path of a readable, unencrypted ZIP.
Without this option, Cartography skips the module.

## Run Cartography

```bash
cartography --neo4j-uri bolt://localhost:7687 \
  --selected-modules bloodhound \
  --bloodhound-source /path/to/20261012143015_BloodHound.zip
```

## Input artifacts

Supply one JSON file each for domains, groups, users, and computers.
Cartography checks the metadata, record counts, and membership input
before writing. It ignores other SharpHound object types.

Each import replaces each collected domain's membership snapshot. An empty array
with a matching count clears that object type. A filtered export can have
valid metadata, so never use a filtered export for this sync.

Writes commit in batches. If a database write fails, rerun the complete
archive to refresh the graph.
