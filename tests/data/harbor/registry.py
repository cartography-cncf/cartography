"""
Harbor API payloads, trimmed from real responses of a Harbor 2.x instance.

`library/nginx` holds a multi-platform image with a BuildKit attestation, and
`team/backend/api` is a private repository whose name has a slash. It holds a copy
of one of those platform images and an untagged image.
"""

from typing import Any

INDEX = "sha256:" + "a" * 64
AMD64 = "sha256:" + "b" * 64
ARM64 = "sha256:" + "c" * 64
ATTESTATION = "sha256:" + "d" * 64
UNTAGGED = "sha256:" + "e" * 64
CHART = "sha256:" + "f" * 64
AMD64_SBOM = "sha256:" + "1" * 64

NEVER = "0001-01-01T00:00:00.000Z"
REPORT_TYPE = "application/vnd.security.vulnerability.report; version=1.1"
_OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
_OCI_INDEX = "application/vnd.oci.image.index.v1+json"
_OCI_CONFIG = "application/vnd.oci.image.config.v1+json"

PROJECTS: list[dict[str, Any]] = [
    {
        "project_id": 1,
        "name": "library",
        "owner_name": "admin",
        "repo_count": 1,
        "creation_time": "2026-01-01T00:00:00.000Z",
        "update_time": "2026-01-01T00:00:00.000Z",
        "cve_allowlist": {"id": 1, "items": [], "project_id": 1},
        "metadata": {"public": "true"},
    },
    {
        "project_id": 2,
        "name": "team",
        "owner_name": "alice",
        "repo_count": 1,
        "creation_time": "2026-01-02T00:00:00.000Z",
        "update_time": "2026-01-03T00:00:00.000Z",
        "cve_allowlist": {
            "id": 2,
            "items": [{"cve_id": "CVE-2024-0001"}],
            "project_id": 2,
        },
        "metadata": {
            "public": "false",
            "auto_scan": "true",
            "prevent_vul": "true",
            "severity": "high",
        },
    },
]


def scan_overview(status: str, total: int = 0, fixable: int = 0) -> dict[str, Any]:
    overview: dict[str, Any] = {
        "report_id": "report",
        "scan_status": status,
        "scanner": {"name": "Trivy", "vendor": "Aqua Security", "version": "v0.76.1"},
        "start_time": "2026-02-01T00:00:00.000Z",
        "end_time": "2026-02-01T00:01:00.000Z",
    }
    if status == "Success":
        overview["severity"] = "Critical" if total else "None"
        overview["summary"] = {"total": total, "fixable": fixable, "summary": {}}
    return {REPORT_TYPE: overview}


def _tag(name: str, pull_time: str = NEVER) -> dict[str, Any]:
    return {
        "name": name,
        "immutable": False,
        "push_time": "2026-01-10T00:00:00.000Z",
        "pull_time": pull_time,
    }


def _image(
    repository: str,
    digest: str,
    architecture: str,
    **fields: Any,
) -> dict[str, Any]:
    return {
        "type": "IMAGE",
        "digest": digest,
        "repository_name": repository,
        "media_type": _OCI_CONFIG,
        "manifest_media_type": _OCI_MANIFEST,
        "size": 1000,
        "push_time": "2026-01-10T00:00:00.000Z",
        "pull_time": NEVER,
        "extra_attrs": {
            "architecture": architecture,
            "os": "linux",
            "created": "2026-01-09T00:00:00.000Z",
            "author": "",
            "config": {
                "Labels": {
                    "org.opencontainers.image.source": "https://github.com/example/nginx.git",
                    "org.opencontainers.image.revision": "abc123",
                },
            },
        },
        "references": None,
        "labels": None,
        "tags": None,
        **fields,
    }


# Harbor returns these fields only for artifacts that a manifest list references
# when the request asks for `q=base=*`.
CHILD_DIGESTS = frozenset({AMD64, ARM64, ATTESTATION})

ARTIFACTS: dict[str, list[dict[str, Any]]] = {
    "library/nginx": [
        {
            "type": "IMAGE",
            "digest": INDEX,
            "repository_name": "library/nginx",
            "media_type": _OCI_INDEX,
            "manifest_media_type": _OCI_INDEX,
            "size": 2000,
            "push_time": "2026-01-10T00:00:01.000Z",
            "pull_time": "2026-01-11T00:00:00.000Z",
            "extra_attrs": None,
            "labels": None,
            "references": [
                {
                    "child_digest": AMD64,
                    "platform": {"architecture": "amd64", "os": "linux"},
                },
                {
                    "child_digest": ARM64,
                    "platform": {
                        "architecture": "arm64",
                        "os": "linux",
                        "variant": "v8",
                    },
                },
                {
                    "child_digest": ATTESTATION,
                    "platform": {"architecture": "unknown", "os": "unknown"},
                    "annotations": {
                        "vnd.docker.reference.type": "attestation-manifest",
                    },
                },
            ],
            "scan_overview": scan_overview("Success", 3, 2),
            "tags": [_tag("1.27", "2026-01-11T00:00:00.000Z"), _tag("latest")],
        },
        _image(
            "library/nginx",
            AMD64,
            "amd64",
            scan_overview=scan_overview("Success", 3, 2),
        ),
        _image("library/nginx", ARM64, "arm64", scan_overview=None),
        # Older BuildKit attestations have an image config.
        {
            **_image("library/nginx", ATTESTATION, "unknown"),
            "extra_attrs": {"architecture": "unknown", "os": "unknown"},
        },
    ],
    "team/backend/api": [
        _image(
            "team/backend/api",
            AMD64,
            "amd64",
            labels=[{"id": 1, "name": "approved"}],
            pull_time="2026-01-20T00:00:00.000Z",
            tags=[_tag("v1")],
            # Only this copy of the image has an SBOM, and only the copy in
            # `library/nginx` has a scan result.
            accessories=[
                {"digest": "sha256:" + "2" * 64, "type": "signature.cosign"},
                {"digest": AMD64_SBOM, "type": "sbom.harbor"},
            ],
        ),
        _image(
            "team/backend/api",
            UNTAGGED,
            "amd64",
            scan_overview=scan_overview("Success", 1, 1),
        ),
        {
            "type": "CHART",
            "digest": CHART,
            "repository_name": "team/backend/api",
            "media_type": "application/vnd.cncf.helm.config.v1+json",
            "manifest_media_type": _OCI_MANIFEST,
            "extra_attrs": {"name": "api", "version": "0.1.0"},
            "tags": [_tag("chart-0.1.0")],
        },
    ],
}


def _vulnerability(
    vulnerability_id: str,
    package: str,
    severity: str,
    status: str,
    fix_version: str = "",
    **fields: Any,
) -> dict[str, Any]:
    return {
        "id": vulnerability_id,
        "package": package,
        "version": "1.0",
        "fix_version": fix_version,
        "severity": severity,
        "status": status,
        "description": f"Description of {vulnerability_id}.",
        "links": [f"https://avd.aquasec.com/nvd/{vulnerability_id.lower()}"],
        # Harbor sends an empty CWE, a zero score, and an empty vector when the
        # scanner reported none.
        "cwe_ids": [""],
        "preferred_cvss": {
            "score_v3": 0,
            "score_v2": None,
            "vector_v3": "",
            "vector_v2": "",
        },
        "vendor_attributes": {"CVSS": {"bitnami": {}}},
        **fields,
    }


def report(*vulnerabilities: dict[str, Any]) -> dict[str, Any]:
    return {
        "generated_at": "2026-02-01T00:01:00.000Z",
        "scanner": {"name": "Trivy", "vendor": "Aqua Security", "version": "v0.76.1"},
        "severity": "Critical",
        "vulnerabilities": list(vulnerabilities),
    }


REPORTS: dict[str, dict[str, Any]] = {
    AMD64: report(
        # One CVE in two packages, rated differently.
        _vulnerability("CVE-2024-0001", "libssl", "Medium", "fixed", "1.1"),
        _vulnerability(
            "CVE-2024-0001",
            "openssl",
            "Critical",
            "affected",
            cwe_ids=["CWE-79"],
        ),
        _vulnerability("GHSA-aaaa-bbbb-cccc", "requests", "Unknown", "fixed", "2.0"),
    ),
    UNTAGGED: report(
        _vulnerability(
            "CVE-2024-0001",
            "libssl",
            "High",
            "fixed",
            "1.1",
            cwe_ids=["CWE-79"],
            preferred_cvss={
                "score_v3": 7.5,
                "score_v2": None,
                "vector_v3": "",
                "vector_v2": "",
            },
            vendor_attributes={
                "CVSS": {
                    "redhat": {"V3Score": 5.9, "V3Vector": "CVSS:3.1/REDHAT"},
                    "nvd": {"V3Score": 7.5, "V3Vector": "CVSS:3.1/NVD"},
                },
            },
        ),
    ),
}


def sbom_package(name: str, version: str, purl: str | None) -> dict[str, Any]:
    package: dict[str, Any] = {
        "name": name,
        "SPDXID": f"SPDXRef-Package-{name}",
        "versionInfo": version,
        "primaryPackagePurpose": "LIBRARY",
    }
    if purl:
        package["externalRefs"] = [
            {
                "referenceCategory": "PACKAGE-MANAGER",
                "referenceType": "purl",
                "referenceLocator": purl,
            },
        ]
    return package


# Trimmed from the SPDX document that Trivy, Harbor's scanner, writes.
SBOMS: dict[str, dict[str, Any]] = {
    AMD64_SBOM: {
        "spdxVersion": "SPDX-2.3",
        "packages": [
            sbom_package("api", "", f"pkg:oci/api@{AMD64}?arch=amd64"),
            sbom_package("debian", "11.9", None),
            sbom_package("libssl", "1.0", "pkg:deb/debian/libssl@1.0?arch=amd64"),
            sbom_package("openssl", "1.0", "pkg:deb/debian/openssl@1.0?arch=amd64"),
            sbom_package("requests", "1.0", "pkg:pypi/requests@1.0"),
            # A package without vulnerabilities.
            sbom_package("bash", "5.1-2", "pkg:deb/debian/bash@5.1-2?arch=amd64"),
        ],
    },
}
