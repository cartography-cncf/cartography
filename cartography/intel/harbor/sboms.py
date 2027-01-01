import logging
from typing import Any

import neo4j
import requests

from cartography.intel.harbor.client import HarborClient
from cartography.intel.harbor.util import is_not_found
from cartography.intel.trivy.util import make_normalized_package_id
from cartography.intel.trivy.util import parse_purl

logger = logging.getLogger(__name__)

# The accessory type of an SBOM that Harbor generated. Harbor doesn't serve the
# content of SBOMs that other tools attached to the image.
_SBOM_ACCESSORY_TYPE = "sbom.harbor"


def find_sbom_digest(artifact: dict[str, Any]) -> str | None:
    """
    Return the digest of the SBOM that Harbor generated for the artifact.
    """
    return next(
        (
            accessory["digest"]
            for accessory in artifact.get("accessories") or []
            if accessory["type"] == _SBOM_ACCESSORY_TYPE
        ),
        None,
    )


def get(
    client: HarborClient,
    project_name: str,
    repository_name: str,
    sbom_digest: str,
) -> dict[str, Any] | None:
    """
    Return the SPDX document, or None when Harbor has none, which happens when the
    image was deleted or a new SBOM is being generated mid-sync.
    """
    try:
        return client.get_sbom(project_name, repository_name, sbom_digest)
    except requests.HTTPError as e:
        if not is_not_found(e):
            raise
        return None


def get_last_known_packages(
    neo4j_session: neo4j.Session,
    image_id: str,
) -> list[dict[str, Any]]:
    """Read the installed packages from the image's previous SBOM sync."""
    return neo4j_session.run(
        """
        MATCH (package:HarborPackage)-[:DEPLOYED]->(:HarborImage {id: $IMAGE_ID})
        WHERE package.normalized_id IS NOT NULL
        RETURN package.id AS id, package.name AS name, package.version AS version,
            package.type AS type, package.purl AS purl, package.normalized_id AS normalized_id
        """,
        IMAGE_ID=image_id,
    ).data()


def transform(registry_id: str, sbom: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Return one row for each distinct package in the SPDX document. Entries without
    a versioned package URL, such as the operating system, are left out.
    """
    packages: dict[str, dict[str, Any]] = {}
    for entry in sbom.get("packages") or []:
        purl = next(
            (
                reference["referenceLocator"]
                for reference in entry.get("externalRefs") or []
                if reference["referenceType"] == "purl"
            ),
            None,
        )
        parsed = parse_purl(purl)
        # The document also describes the image itself, as an `oci` package.
        if not parsed or parsed["type"] == "oci":
            continue
        normalized_id = make_normalized_package_id(purl=purl)
        if not normalized_id:
            continue
        packages.setdefault(
            normalized_id,
            {
                "id": f"{registry_id}|{normalized_id}",
                "name": entry["name"],
                "version": entry.get("versionInfo") or parsed["version"],
                "type": parsed["type"],
                "purl": purl,
                "normalized_id": normalized_id,
            },
        )
    return list(packages.values())


def index_by_name_and_version(
    packages: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """
    Index the packages by the two fields that a vulnerability report identifies a
    package with. A name and version that two ecosystems share is left out, because
    the report doesn't say which of them it means.
    """
    index: dict[tuple[str, str], dict[str, Any]] = {}
    ambiguous: set[tuple[str, str]] = set()
    for package in packages:
        key = (package["name"], package["version"])
        if key in index:
            ambiguous.add(key)
        index[key] = package
    return {key: package for key, package in index.items() if key not in ambiguous}
