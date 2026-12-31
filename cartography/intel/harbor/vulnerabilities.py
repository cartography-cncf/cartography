import json
import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import run_write_query
from cartography.graph.job import GraphJob
from cartography.helpers import batch
from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.util import is_not_found
from cartography.intel.trivy.util import canonical_cve_id
from cartography.models.harbor.finding import HarborImageFindingSchema
from cartography.models.harbor.fix import HarborFixSchema
from cartography.models.harbor.package import HarborPackageSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

REFRESH_BATCH_SIZE = 50

_SEVERITY_RANK = {
    "Unknown": 0,
    "Negligible": 1,
    "Low": 2,
    "Medium": 3,
    "High": 4,
    "Critical": 5,
}


@timeit
def get(
    client: HarborClient,
    project_name: str,
    repository_name: str,
    digest: str,
) -> dict[str, Any] | None:
    """
    Return the image's vulnerability report, or None when Harbor has none, which
    happens when the image was deleted or a new scan started mid-sync.
    """
    try:
        return client.get_vulnerability_report(project_name, repository_name, digest)
    except requests.HTTPError as e:
        if not is_not_found(e):
            raise
        return None


def _transform_cvss(vulnerability: dict[str, Any]) -> dict[str, Any]:
    """
    Harbor's `preferred_cvss` often has a score without its vector, while the
    vector is in the scanner's per-vendor data. It also has a score of 0 when the
    scanner reported no score.
    """
    preferred = vulnerability.get("preferred_cvss") or {}
    vendors = (vulnerability.get("vendor_attributes") or {}).get("CVSS") or {}
    # NVD first, so that it wins when several vendors give the same score.
    by_preference = sorted(vendors.items(), key=lambda item: item[0] != "nvd")
    result: dict[str, Any] = {}
    for version in ("3", "2"):
        score = preferred.get(f"score_v{version}") or None
        vector = preferred.get(f"vector_v{version}") or None
        if score and not vector:
            vector = next(
                (
                    vendor[f"V{version}Vector"]
                    for _, vendor in by_preference
                    if vendor.get(f"V{version}Score") == score
                    and vendor.get(f"V{version}Vector")
                ),
                None,
            )
        result[f"cvss_v{version}_score"] = score
        result[f"cvss_v{version}_vector"] = vector
    return result


def _image_rating_key(vulnerability: dict[str, Any]) -> tuple[int, bool]:
    return (
        _SEVERITY_RANK.get(vulnerability["severity"], 0),
        vulnerability.get("status") != "fixed",
    )


def transform(
    registry_id: str,
    image_id: str,
    report: dict[str, Any],
    sbom_packages: dict[tuple[str, str], dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Return the (findings, packages, fixes) of one image's report. A report has one
    entry for each vulnerability and package pair.

    A report gives only the name and version of a package. `sbom_packages` maps
    those to the image's SBOM packages, which also have the ecosystem.
    """
    vulnerabilities = report.get("vulnerabilities") or []
    # The finding has one AFFECTS edge to the image however many packages carry
    # it, so all of its rows need the same rating.
    ratings: dict[str, dict[str, Any]] = {}
    for vulnerability in vulnerabilities:
        current = ratings.get(vulnerability["id"])
        if current is None or _image_rating_key(vulnerability) > _image_rating_key(
            current,
        ):
            ratings[vulnerability["id"]] = vulnerability

    findings: dict[str, dict[str, Any]] = {}
    packages: list[dict[str, Any]] = []
    fixes: list[dict[str, Any]] = []
    for vulnerability in vulnerabilities:
        vulnerability_id = vulnerability["id"]
        name = vulnerability["package"]
        version = vulnerability["version"]
        finding_id = f"{registry_id}|{vulnerability_id}"
        package = sbom_packages.get((name, version)) or {
            "id": f"{registry_id}|{version}|{name}",
            "name": name,
            "version": version,
        }
        package_id = package["id"]
        if finding_id not in findings:
            rating = ratings[vulnerability_id]
            cve_id = canonical_cve_id(vulnerability_id)
            findings[finding_id] = {
                "id": finding_id,
                "image_id": image_id,
                "vulnerability_id": vulnerability_id,
                "cve_id": cve_id,
                "has_cve": "true" if cve_id else "false",
                "severity": rating["severity"],
                "status": rating.get("status") or None,
                "image_severity": rating["severity"],
                "image_status": rating.get("status") or None,
                "description": vulnerability.get("description") or None,
                "links": vulnerability.get("links") or [],
                "cwe_ids": [cwe for cwe in vulnerability.get("cwe_ids") or [] if cwe],
                **_transform_cvss(vulnerability),
            }
        packages.append(
            {**package, "image_id": image_id, "finding_id": finding_id},
        )
        if fix_version := vulnerability.get("fix_version"):
            fixes.append(
                {
                    "id": json.dumps(
                        [image_id, vulnerability_id, package_id, fix_version],
                        separators=(",", ":"),
                    ),
                    "fix_version": fix_version,
                    "name": name,
                    "image_id": image_id,
                    "package_id": package_id,
                    "finding_id": finding_id,
                },
            )
    return list(findings.values()), packages, fixes


@timeit
def load_vulnerabilities(
    neo4j_session: neo4j.Session,
    findings: list[dict[str, Any]],
    packages: list[dict[str, Any]],
    fixes: list[dict[str, Any]],
    registry_id: str,
    update_tag: int,
) -> None:
    # Packages link to findings, and fixes link to both.
    for schema, rows in (
        (HarborImageFindingSchema(), findings),
        (HarborPackageSchema(), packages),
        (HarborFixSchema(), fixes),
    ):
        load(
            neo4j_session,
            schema,
            rows,
            lastupdated=update_tag,
            REGISTRY_ID=registry_id,
        )


@timeit
def refresh(
    neo4j_session: neo4j.Session,
    registry_id: str,
    digests: set[str],
    update_tag: int,
) -> None:
    """
    Mark the last known findings, packages, and fixes of these images as current,
    so that cleanup keeps them.
    """
    for image_ids in batch(
        (f"{registry_id}@{digest}" for digest in sorted(digests)),
        size=REFRESH_BATCH_SIZE,
    ):
        run_write_query(
            neo4j_session,
            """
            UNWIND $IMAGE_IDS AS image_id
            MATCH (registry:HarborRegistry {id: $REGISTRY_ID})
            MATCH (image:HarborImage {id: image_id})
            MATCH (image)<-[affects:AFFECTS]-(finding:HarborImageFinding)
            MATCH (finding)<-[finding_resource:RESOURCE]-(registry)
            SET affects.lastupdated = $UPDATE_TAG,
                finding.lastupdated = $UPDATE_TAG,
                finding_resource.lastupdated = $UPDATE_TAG
            WITH registry, image, finding
            MATCH (finding)-[affects_package:AFFECTS]->(package:HarborPackage)
                -[deployed:DEPLOYED]->(image)
            MATCH (package)<-[package_resource:RESOURCE]-(registry)
            SET affects_package.lastupdated = $UPDATE_TAG,
                deployed.lastupdated = $UPDATE_TAG,
                package.lastupdated = $UPDATE_TAG,
                package_resource.lastupdated = $UPDATE_TAG
            WITH registry, image, finding, package
            MATCH (package)-[update:SHOULD_UPDATE_TO]->(fix:HarborFix)
                -[applies:APPLIES_TO]->(finding)
            MATCH (fix)-[for_image:APPLIES_TO]->(image)
            MATCH (fix)<-[fix_resource:RESOURCE]-(registry)
            SET update.lastupdated = $UPDATE_TAG,
                applies.lastupdated = $UPDATE_TAG,
                for_image.lastupdated = $UPDATE_TAG,
                fix.lastupdated = $UPDATE_TAG,
                fix_resource.lastupdated = $UPDATE_TAG
            """,
            IMAGE_IDS=image_ids,
            REGISTRY_ID=registry_id,
            UPDATE_TAG=update_tag,
        )


def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    for schema in (
        HarborFixSchema(),
        HarborPackageSchema(),
        HarborImageFindingSchema(),
    ):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
