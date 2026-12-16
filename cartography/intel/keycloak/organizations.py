from typing import Any
from typing import Tuple

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.keycloak.util import get_paginated
from cartography.intel.keycloak.util import realm_scoped_id
from cartography.models.keycloak.organization import KeycloakOrganizationSchema
from cartography.models.keycloak.organizationdomain import (
    KeycloakOrganizationDomainSchema,
)
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    organizations = get(
        api_session,
        base_url,
        common_job_parameters["REALM"],
    )
    transformed_orgs, transformed_domains = transform(
        organizations, common_job_parameters["REALM_ID"]
    )
    load_organizations(
        neo4j_session,
        transformed_orgs,
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    load_org_domains(
        neo4j_session,
        transformed_domains,
        common_job_parameters["REALM_ID"],
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


def transform(
    organizations: list[dict[str, Any]],
    realm_id: str,
) -> Tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    transformed_orgs = []
    transformed_domains = {}
    for org in organizations:
        org["keycloak_id"] = org["id"]
        org["id"] = realm_scoped_id(realm_id, org["keycloak_id"])
        # Transform members to a list of IDs
        org["_managed_members"] = []
        org["_unmanaged_members"] = []
        for member in org.get("_members", []):
            member_id = realm_scoped_id(realm_id, member["id"])
            if member.get("membershipType") == "UNMANAGED":
                org["_unmanaged_members"].append(member_id)
            else:
                org["_managed_members"].append(member_id)
        org.pop("_members", None)
        # Transform identity providers to a list of IDs
        org["_idp_ids"] = [
            realm_scoped_id(realm_id, idp["internalId"])
            for idp in org.get("_identity_providers", [])
        ]
        org.pop("_identity_providers", None)
        # Extract domains
        domains = org.get("domains", [])
        for domain in domains:
            domain_id = f"{org['id']}-{domain['name']}"
            transformed_domains[domain_id] = {
                "id": domain_id,
                "verified": domain.get("verified", False),
                "name": domain["name"],
                "organization_id": org["id"],
            }
        org.pop("domains", None)
        transformed_orgs.append(org)
    return transformed_orgs, list(transformed_domains.values())


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    realm: str,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    url = f"{base_url}/admin/realms/{realm}/organizations"
    for org in get_paginated(api_session, url):
        # Get members
        members_url = (
            f"{base_url}/admin/realms/{realm}/organizations/{org['id']}/members"
        )
        org["_members"] = list(
            get_paginated(
                api_session,
                members_url,
            )
        )
        # Get Identity Providers
        idp_url = f"{base_url}/admin/realms/{realm}/organizations/{org['id']}/identity-providers"
        req = api_session.get(idp_url, timeout=_TIMEOUT)
        req.raise_for_status()
        org["_identity_providers"] = list(req.json())
        result.append(org)
    return result


@timeit
def load_organizations(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakOrganizationSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM_ID=realm_id,
    )


@timeit
def load_org_domains(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    realm_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        KeycloakOrganizationDomainSchema(),
        data,
        LASTUPDATED=update_tag,
        REALM_ID=realm_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(
        KeycloakOrganizationDomainSchema(), common_job_parameters
    ).run(neo4j_session)
    GraphJob.from_node_schema(KeycloakOrganizationSchema(), common_job_parameters).run(
        neo4j_session
    )
