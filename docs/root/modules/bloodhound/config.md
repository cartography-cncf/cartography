# BloodHound configuration

Point Cartography at the output of a SharpHound CE collection. Cartography
only reads files. It never runs a collector or connects to Active Directory.

## Prerequisites

- Output from [SharpHound CE](https://github.com/SpecterOps/SharpHound), or
  another collector that writes BloodHound CE data version 6.
- Read access to the location holding that output.

```{note}
SharpHound is an offensive-security tool and endpoint protection may flag it.
Run it only with the directory owner's approval and in line with their
security policy.
```

## Configure Cartography

| Option | Description |
|---|---|
| `--bloodhound-source` | Required. A local ZIP archive or a directory of ZIP archives and JSON files. |
| `--bloodhound-collected-at` | Optional. ISO 8601 collection time, for example `2026-10-12T14:30:15`. Needed only when the file names lack SharpHound's timestamp prefix, such as output written with `--randomfilenames`. |

## Run Cartography

```bash
cartography --neo4j-uri bolt://localhost:7687 \
            --selected-modules bloodhound \
            --bloodhound-source /path/to/20261012143015_BloodHound.zip
```

## Input artifacts

### Generate input artifacts

Run SharpHound CE with the `All` or `Default` collection method and keep the
zip archive it writes:

```bash
SharpHound.exe --collectionmethods All
```

`DCOnly` also works, but it skips host-level data such as sessions and local
group membership.

### Input format

- BloodHound CE JSON, data version 6. Legacy BloodHound (version 5 and
  earlier) is rejected.
- Include the `domains` and `users` files. Cartography skips other object types.
- Use unfiltered snapshots with ObjectProps. A filtered export can omit users
  and cause cleanup to delete them. If the collector reports no methods,
  Cartography logs a warning and assumes a full collection.
- Import only one snapshot per domain at a time. Replace old archives before
  adding a new snapshot to a directory.
- Cartography streams records from disk. Keep the source files unchanged during sync.

## Troubleshooting

| Error | Cause |
|---|---|
| `contains N objects but its meta block declares M` or `has no meta block` | The file was cut short, usually by an interrupted copy or collection. Re-copy or re-collect it. |
| `is BloodHound data version 5` | The output came from legacy SharpHound. Use SharpHound CE. |
| `is missing ... data` | The collection method skipped object data. Re-run with `All` or `Default`. |
| `Cannot tell when ... was collected` | The file names have no timestamp prefix. Set `--bloodhound-collected-at`. |

Input validation runs before writes. Database writes commit in batches. If a write fails, rerun the complete snapshot.
