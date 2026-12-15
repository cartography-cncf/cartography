import logging
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.zitadel.authorization import (
    ZitadelServiceUserToProjectRoleMatchLink,
)
from cartography.models.zitadel.authorization import ZitadelUserToProjectRoleMatchLink
from cartography.util import timeit

logger = logging.getLogger(__name__)

_MATCHLINKS = (
    ZitadelUserToProjectRoleMatchLink(),
    ZitadelServiceUserToProjectRoleMatchLink(),
)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    update_tag = common_job_parameters["UPDATE_TAG"]
    for page in get(api_session, base_url):
        load_authorizations(
            neo4j_session, transform(page, instance_id), instance_id, update_tag
        )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(api_session: requests.Session, base_url: str) -> Iterator[list[dict[str, Any]]]:
    # Inactive authorizations give no role, so they define no HAS_ROLE edge.
    return search(
        api_session,
        base_url,
        "/zitadel.authorization.v2.AuthorizationService/ListAuthorizations",
        "authorizations",
        body={"filters": [{"state": {"state": "STATE_ACTIVE"}}]},
    )


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    """Return one row for each role that each authorization gives a user."""
    result = []
    for authorization in page:
        project_id = authorization["project"]["id"]
        for role in authorization.get("roles", []):
            result.append(
                {
                    "user_node_id": scoped_id(instance_id, authorization["user"]["id"]),
                    "role_node_id": scoped_id(instance_id, project_id, role["key"]),
                    "authorization_id": authorization["id"],
                    "organization_id": authorization.get("organization", {}).get("id"),
                }
            )
    return result


@timeit
def load_authorizations(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    # An authorization names only the user ID, so each row is offered to both
    # user labels; it links from the one that exists.
    for matchlink in _MATCHLINKS:
        load_matchlinks(
            neo4j_session,
            matchlink,
            data,
            lastupdated=update_tag,
            _sub_resource_label="ZitadelInstance",
            _sub_resource_id=instance_id,
        )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    for matchlink in _MATCHLINKS:
        GraphJob.from_matchlink(
            matchlink,
            "ZitadelInstance",
            common_job_parameters["INSTANCE_ID"],
            common_job_parameters["UPDATE_TAG"],
        ).run(neo4j_session)
