"""Synthetic SharpHound v6 snapshot. All names and SIDs are fictional."""

import json
from pathlib import Path
from zipfile import ZipFile

SID = "S-1-5-21-111-222-333"
OTHER = "S-1-5-21-444-555-666"


def snapshot(sid=SID):
    def principal(rid, name, **fields):
        return {
            "ObjectIdentifier": f"{sid}-{rid}",
            "Properties": {"name": name, "domain": "EXAMPLE.TEST", "domainsid": sid},
            **fields,
        }

    user = principal(1100, "ALICE@EXAMPLE.TEST", PrimaryGroupSID=f"{sid}-513")
    user["Properties"].update(
        email="alice@example.test", enabled=True, userpassword="secret"
    )
    machine = principal(1101, "PC.EXAMPLE.TEST", PrimaryGroupSID=f"{sid}-515")
    admins = principal(
        512,
        "DOMAIN ADMINS@EXAMPLE.TEST",
        Members=[
            {"ObjectIdentifier": f"{sid}-1200", "ObjectType": "Group"},
            {"ObjectIdentifier": f"{sid}-1101", "ObjectType": "Computer"},
        ],
    )
    ops = principal(
        1200,
        "OPS@EXAMPLE.TEST",
        Members=[
            {"ObjectIdentifier": f"{sid}-1100", "ObjectType": "User"},
        ],
    )
    return {
        "domains": [
            {
                "ObjectIdentifier": sid,
                "Properties": {"name": "EXAMPLE.TEST", "domain": "EXAMPLE.TEST"},
            }
        ],
        "users": [user],
        "computers": [machine],
        "groups": [
            admins,
            ops,
            principal(513, "DOMAIN USERS@EXAMPLE.TEST", Members=[]),
            principal(515, "DOMAIN COMPUTERS@EXAMPLE.TEST", Members=[]),
        ],
    }


def write_zip(path: Path, data, **overrides) -> str:
    with ZipFile(path, "w") as archive:
        for kind, rows in data.items():
            meta = {
                "type": kind,
                "count": len(rows),
                "version": 6,
                "methods": 513,
                **overrides.get(kind, {}),
            }
            archive.writestr(
                f"20261012143015_{kind}.json", json.dumps({"data": rows, "meta": meta})
            )
    return str(path)
