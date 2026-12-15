import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import read_single_dict_tx
from cartography.intel.vultr.util import empty_to_none
from cartography.intel.vultr.util import get_object
from cartography.intel.vultr.util import is_permission_error
from cartography.models.vultr.account import VultrAccountSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    update_tag: int,
    account_id: str | None = None,
) -> str:
    """
    Sync the Vultr account and return its ID for the resource syncs.

    `GET /account` needs more than the read-only `subscriptions_view` ACL. When
    `account_id` is configured it is the tenant ID, and the account details
    are only added if the key may read them. Without it, the tenant ID is the
    account email from `GET /account`, which must then be readable.
    """
    try:
        account: dict[str, Any] | None = get_account(session)
    except requests.HTTPError as error:
        if account_id is None or not is_permission_error(error):
            if is_permission_error(error):
                raise ValueError(
                    "The Vultr API key may not read GET /account, so the account "
                    "cannot be identified. Pass --vultr-account-id, or grant the "
                    "key's user the permission to read the account.",
                ) from error
            raise
        logger.info(
            "The Vultr API key may not read the account details; using the "
            "configured account ID %s.",
            account_id,
        )
        account = None
    row = transform_account(account, account_id)
    if account is None:
        # Keep what an earlier sync with a broader key stored, rather than
        # overwriting it with nulls.
        row.update(get_known_account_details(neo4j_session, row["id"]))
    load_account(neo4j_session, row, update_tag)
    return row["id"]


def get_known_account_details(
    neo4j_session: neo4j.Session,
    account_id: str,
) -> dict[str, Any]:
    """Return the account details already in the graph, if any."""
    known = neo4j_session.execute_read(
        read_single_dict_tx,
        "MATCH (a:VultrAccount {id: $account_id}) "
        "RETURN a.email AS email, a.name AS name, a.acls AS acls",
        account_id=account_id,
    )
    if not known:
        return {}
    return {key: value for key, value in known.items() if value is not None}


@timeit
def get_account(session: requests.Session) -> dict[str, Any]:
    return get_object(session, "/account", "account")


def transform_account(
    account: dict[str, Any] | None,
    account_id: str | None = None,
) -> dict[str, Any]:
    # The account carries no ID of its own. Its email is unique per Vultr
    # account and stable, so it identifies the tenant unless an ID is
    # configured.
    if account is None:
        if account_id is None:
            raise ValueError("Either the account or account_id is required.")
        return {"id": account_id, "email": None, "name": None, "acls": None}
    return {
        "id": account_id or account["email"],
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
