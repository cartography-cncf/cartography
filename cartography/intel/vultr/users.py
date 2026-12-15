import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.vultr.util import empty_to_none
from cartography.intel.vultr.util import get_paginated
from cartography.models.vultr.user import VultrUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    load_users(
        neo4j_session,
        (user for page in get_users(session) for user in transform_users(page)),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_users(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/users", "users")


def transform_users(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # `api_key` is returned only when a user is created, never by the list
    # call. It is not read here either way.
    return [
        {
            "id": user["id"],
            "name": empty_to_none(user.get("name")),
            "email": user["email"],
            "api_enabled": user.get("api_enabled"),
            "service_user": user.get("service_user"),
            "acls": user.get("acls"),
        }
        for user in page
    ]


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrUserSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrUserSchema(), common_job_parameters).run(
        neo4j_session,
    )
