import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.zitadel.util import post
from cartography.models.zitadel.instance import ZitadelInstanceSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    update_tag: int,
) -> str:
    instance = transform(get(api_session, base_url), base_url)
    load_instance(neo4j_session, instance, update_tag)
    return instance["id"]


@timeit
def get(api_session: requests.Session, base_url: str) -> dict[str, Any]:
    return post(
        api_session,
        base_url,
        "/zitadel.instance.v2.InstanceService/GetInstance",
        {},
    )["instance"]


def transform(instance: dict[str, Any], base_url: str) -> dict[str, Any]:
    primary_domain = next(
        (d["domain"] for d in instance.get("customDomains", []) if d.get("primary")),
        None,
    )
    return {
        "id": instance["id"],
        "name": instance.get("name"),
        "version": instance.get("version"),
        "primary_domain": primary_domain,
        "url": base_url,
        "creation_date": instance.get("creationDate"),
        "change_date": instance.get("changeDate"),
    }


@timeit
def load_instance(
    neo4j_session: neo4j.Session,
    instance: dict[str, Any],
    update_tag: int,
) -> None:
    load(neo4j_session, ZitadelInstanceSchema(), [instance], lastupdated=update_tag)
