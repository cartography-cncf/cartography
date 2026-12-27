"""A synthetic BloodHound CE (v6) collection for one small domain.

Every name, SID and GUID here is made up.
"""

import copy
import json
import zipfile
from pathlib import Path
from typing import Any

DOMAIN_SID = "S-1-5-21-1000000001-1000000002-1000000003"
DOMAIN_NAME = "EXAMPLE.TEST"
PARTNER_SID = "S-1-5-21-2000000001-2000000002-2000000003"
PARTNER_NAME = "PARTNER.TEST"

ALICE_SID = f"{DOMAIN_SID}-1105"
SVC_SID = f"{DOMAIN_SID}-1106"
DOMAIN_USERS_SID = f"{DOMAIN_SID}-513"
COLLECTION_TIMESTAMP = "20261012143015"
COLLECTED_AT = "2026-10-12T14:30:15"
COLLECTOR_VERSION = "2.5.0.0"
# Group | LocalAdmin | Session | Trusts | ACL | Container | RDP | ObjectProps | DCOM | PSRemote
ALL_METHODS = 1 | 2 | 8 | 32 | 64 | 128 | 256 | 512 | 4096 | 16384


def _props(name: str, dn: str, **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "domain": DOMAIN_NAME,
        "domainsid": DOMAIN_SID,
        "distinguishedname": dn,
        "whencreated": 1700000000,
        **extra,
    }


DOMAINS = [
    {
        "ObjectIdentifier": DOMAIN_SID,
        "Properties": {
            **_props(DOMAIN_NAME, "DC=EXAMPLE,DC=TEST"),
            "functionallevel": "2016",
        },
        "Aces": [],
        "IsDeleted": False,
        "IsACLProtected": False,
        "ContainedBy": None,
        "ForestRootIdentifier": DOMAIN_SID,
    },
]

USERS = [
    {
        "ObjectIdentifier": ALICE_SID,
        "Properties": _props(
            f"ALICE@{DOMAIN_NAME}",
            "CN=Alice,CN=Users,DC=EXAMPLE,DC=TEST",
            samaccountname="alice",
            displayname="Alice Example",
            email="alice@example.test",
            enabled=True,
            hasspn=False,
            pwdlastset=1700000100,
            lastlogontimestamp=1760000000,
            # Collected by SharpHound but never imported.
            userpassword="not-a-real-password",
        ),
        "Aces": [],
        "IsDeleted": False,
        "IsACLProtected": False,
        "PrimaryGroupSID": DOMAIN_USERS_SID,
        "AllowedToDelegate": [],
        "HasSIDHistory": [],
        "SPNTargets": [],
        "UnconstrainedDelegation": False,
        "DomainSID": DOMAIN_SID,
    },
    {
        "ObjectIdentifier": SVC_SID,
        "Properties": _props(
            f"SVC_APP@{DOMAIN_NAME}",
            "CN=svc_app,CN=Users,DC=EXAMPLE,DC=TEST",
            samaccountname="svc_app",
            enabled=True,
            hasspn=True,
            serviceprincipalnames=["HTTP/app.example.test"],
        ),
        "Aces": [],
        "IsDeleted": False,
        "IsACLProtected": False,
        "PrimaryGroupSID": DOMAIN_USERS_SID,
        "AllowedToDelegate": [],
        "HasSIDHistory": [],
        "SPNTargets": [],
        "UnconstrainedDelegation": False,
        "DomainSID": DOMAIN_SID,
    },
]


def collection() -> dict[str, list[dict[str, Any]]]:
    """A deep copy of the collection, keyed by BloodHound data type."""
    return copy.deepcopy(
        {
            "domains": DOMAINS,
            "users": USERS,
        },
    )


def document(
    data_type: str,
    data: list[dict[str, Any]],
    *,
    methods: int = ALL_METHODS,
    version: int = 6,
    count: int | None = None,
) -> dict[str, Any]:
    """Wrap objects the way SharpHound does, with meta written after data."""
    return {
        "data": data,
        "meta": {
            "methods": methods,
            "type": data_type,
            "count": len(data) if count is None else count,
            "version": version,
            "collectorversion": COLLECTOR_VERSION,
        },
    }


def write_zip(
    path: Path,
    data: dict[str, list[dict[str, Any]]] | None = None,
    *,
    timestamp: str = COLLECTION_TIMESTAMP,
    methods: int = ALL_METHODS,
    raw_members: dict[str, bytes] | None = None,
) -> Path:
    """Write a SharpHound-style zip archive and return its path."""
    data = collection() if data is None else data
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for data_type, objects in data.items():
            archive.writestr(
                f"{timestamp}_{data_type}.json",
                json.dumps(document(data_type, objects, methods=methods)),
            )
        for name, content in (raw_members or {}).items():
            archive.writestr(name, content)
    return path
