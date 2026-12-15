import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.vultr.util import empty_to_none
from cartography.intel.vultr.util import get_object
from cartography.models.vultr.account import VultrAccountSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    update_tag: int,
) -> str:
    """Sync the Vultr account and return its ID for the resource syncs."""
    account = transform_account(get_account(session))
    load_account(neo4j_session, account, update_tag)
    return account["id"]


@timeit
def get_account(session: requests.Session) -> dict[str, Any]:
    return get_object(session, "/account", "account")


def transform_account(account: dict[str, Any]) -> dict[str, Any]:
    # The account carries no ID of its own. Its email is unique per Vultr
    # account and stable, so it identifies the tenant.
    return {
        "id": account["email"],
        "email": account["email"],
        "name": empty_to_none(account.get("name")),
        "acls": account.get("acls"),
    }


@timeit
def load_account(
    neo4j_session: neo4j.Session,
    account: dict[str, Any],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrAccountSchema(),
        [account],
        lastupdated=update_tag,
    )
