from unittest.mock import patch

from cartography.config import Config
from cartography.intel.insightvm import start_insightvm_ingestion
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

CONSOLE_A = "https://a.example:3780"
CONSOLE_B = "https://b.example:3780"
VULN_ID = "ssl-cve-2014-0160-heartbleed"


def _config(url: str, update_tag: int) -> Config:
    return Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=update_tag,
        insightvm_url=url,
        insightvm_username="api-user",
        insightvm_password="api-password",
    )


def _pages_for(url: str, host_name: str) -> dict[tuple[str, str], list[list[dict]]]:
    asset_id = 7
    return {
        (url, "/api/3/assets"): [
            [
                {
                    "id": asset_id,
                    "hostName": host_name,
                    "ip": "10.0.0.7",
                    "assessedForVulnerabilities": True,
                    "vulnerabilities": {
                        "critical": 1,
                        "severe": 0,
                        "moderate": 0,
                        "total": 1,
                        "exploits": 1,
                    },
                }
            ]
        ],
        (url, "/api/3/vulnerabilities"): [
            [
                {
                    "id": VULN_ID,
                    "title": "Heartbleed",
                    "severity": "Critical",
                    "severityScore": 9,
                    "cvss": {"v3": {"score": 7.5}},
                    "cves": ["CVE-2014-0160"],
                }
            ]
        ],
        (url, f"/api/3/assets/{asset_id}/vulnerabilities"): [
            [
                {
                    "id": VULN_ID,
                    "status": "vulnerable",
                    "since": "2024-01-01T00:00:00.000Z",
                    "instances": 1,
                }
            ]
        ],
    }


def test_each_console_keeps_its_own_asset_when_the_other_drops_it(neo4j_session):
    neo4j_session.run(
        "MERGE (:CVE {id: $cve_id})",
        cve_id="CVE-2014-0160",
    )
    pages = {}
    pages.update(_pages_for(CONSOLE_A, "web-a.example"))
    pages.update(_pages_for(CONSOLE_B, "web-b.example"))

    def fake_iter(session, base_url, path, *, verify):
        yield from pages.get((base_url, path), [])

    with (
        patch("cartography.intel.insightvm.assets.iter_resources", fake_iter),
        patch(
            "cartography.intel.insightvm.vulnerabilities.iter_resources",
            fake_iter,
        ),
        patch("cartography.intel.insightvm.findings.iter_resources", fake_iter),
    ):
        start_insightvm_ingestion(neo4j_session, _config(CONSOLE_A, 1))
        start_insightvm_ingestion(neo4j_session, _config(CONSOLE_B, 2))

    assert check_nodes(neo4j_session, "InsightVMAsset", ["id", "host_name"]) == {
        ("a.example:3780/7", "web-a.example"),
        ("b.example:3780/7", "web-b.example"),
    }
    assert check_rels(
        neo4j_session,
        "InsightVMConsole",
        "id",
        "InsightVMAsset",
        "id",
        "RESOURCE",
    ) == {
        ("a.example:3780", "a.example:3780/7"),
        ("b.example:3780", "b.example:3780/7"),
    }
    assert check_rels(
        neo4j_session,
        "InsightVMFinding",
        "id",
        "InsightVMVulnerability",
        "id",
        "HAS_VULNERABILITY",
    ) == {
        (
            f"a.example:3780/7/{VULN_ID}",
            f"a.example:3780/{VULN_ID}",
        ),
        (
            f"b.example:3780/7/{VULN_ID}",
            f"b.example:3780/{VULN_ID}",
        ),
    }
    assert (
        "a.example:3780/" + VULN_ID,
        "CVE-2014-0160",
    ) in check_rels(
        neo4j_session,
        "InsightVMVulnerability",
        "id",
        "CVE",
        "id",
        "LINKED_TO",
    )

    pages[(CONSOLE_A, "/api/3/assets")] = []
    pages[(CONSOLE_A, "/api/3/vulnerabilities")] = []
    with (
        patch("cartography.intel.insightvm.assets.iter_resources", fake_iter),
        patch(
            "cartography.intel.insightvm.vulnerabilities.iter_resources",
            fake_iter,
        ),
        patch("cartography.intel.insightvm.findings.iter_resources", fake_iter),
    ):
        start_insightvm_ingestion(neo4j_session, _config(CONSOLE_A, 3))

    assert check_nodes(neo4j_session, "InsightVMAsset", ["id", "host_name"]) == {
        ("b.example:3780/7", "web-b.example"),
    }
    assert check_nodes(neo4j_session, "InsightVMFinding", ["id"]) == {
        (f"b.example:3780/7/{VULN_ID}",),
    }
