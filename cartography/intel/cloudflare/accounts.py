from typing import Any
from typing import Dict
from typing import List

import neo4j
from cloudflare import Cloudflare

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.models.cloudflare.account import CloudflareAccountSchema
from cartography.util import timeit


@timeit
def sync(
    neo4j_session: neo4j.Session,
    client: Cloudflare,
    common_job_parameters: Dict[str, Any],
) -> List[Dict]:
    accounts = get(client)
    load_accounts(
        neo4j_session,
        accounts,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)
    return accounts


@timeit
def get(client: Cloudflare) -> List[Dict[str, Any]]:
    # An account API token gets its own account back for every page number, and
    # the SDK paginator only stops on an empty page, so it would request pages
    # forever. A page that adds no new account ends the listing instead.
    # See https://github.com/cloudflare/cloudflare-python/issues/2584
    accounts: Dict[str, Dict[str, Any]] = {}
    for page in client.accounts.list().iter_pages():
        new_accounts = {
            account.id: account.to_dict()
            for account in page.result or []
            if account.id not in accounts
        }
        if not new_accounts:
            break
        accounts.update(new_accounts)
    return list(accounts.values())


def load_accounts(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        CloudflareAccountSchema(),
        data,
        lastupdated=update_tag,
    )


def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: Dict[str, Any]
) -> None:
    GraphJob.from_node_schema(CloudflareAccountSchema(), common_job_parameters).run(
        neo4j_session
    )
