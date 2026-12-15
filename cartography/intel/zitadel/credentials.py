import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.zitadel.credential import ZitadelMachineKeySchema
from cartography.models.zitadel.credential import ZitadelPersonalAccessTokenSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

_PERSONAL_ACCESS_TOKENS = "/v2/users/pats/search"
_MACHINE_KEYS = "/v2/users/keys/search"


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    update_tag = common_job_parameters["UPDATE_TAG"]
    for path, schema in (
        (_PERSONAL_ACCESS_TOKENS, ZitadelPersonalAccessTokenSchema()),
        (_MACHINE_KEYS, ZitadelMachineKeySchema()),
    ):
        load_credentials(
            neo4j_session,
            schema,
            (
                credential
                for page in get(api_session, base_url, path)
                for credential in transform(page, instance_id)
            ),
            instance_id,
            update_tag,
        )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session, base_url: str, path: str
) -> Iterator[list[dict[str, Any]]]:
    return search(api_session, base_url, path, "result")


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": scoped_id(instance_id, credential["id"]),
            "credential_id": credential["id"],
            "name": credential["id"],
            "user_id": credential["userId"],
            "user_node_id": scoped_id(instance_id, credential["userId"]),
            "organization_id": credential.get("organizationId"),
            "expiration_date": credential.get("expirationDate"),
            "creation_date": credential.get("creationDate"),
            "change_date": credential.get("changeDate"),
        }
        for credential in page
    ]


@timeit
def load_credentials(
    neo4j_session: neo4j.Session,
    schema: CartographyNodeSchema,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        schema,
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    for schema in (ZitadelPersonalAccessTokenSchema(), ZitadelMachineKeySchema()):
        GraphJob.from_node_schema(schema, common_job_parameters).run(neo4j_session)
