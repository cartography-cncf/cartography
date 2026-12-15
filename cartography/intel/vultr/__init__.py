import logging
from collections.abc import Callable
from typing import Any

import neo4j
import requests

from cartography.config import Config
from cartography.intel.vultr import account
from cartography.intel.vultr import block_storage
from cartography.intel.vultr import firewall
from cartography.intel.vultr import instances
from cartography.intel.vultr import reserved_ips
from cartography.intel.vultr import ssh_keys
from cartography.intel.vultr import users
from cartography.intel.vultr import vpcs
from cartography.intel.vultr.util import build_session
from cartography.intel.vultr.util import is_permission_error
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Resource syncs in dependency order: VPCs and firewall groups before the
# instances that attach to them, and instances before the reserved IPs and
# volumes attached to instances.
_RESOURCE_SYNCS: tuple[tuple[str, Callable[..., None]], ...] = (
    ("VPCs", vpcs.sync),
    ("firewall groups", firewall.sync),
    ("instances", instances.sync),
    ("reserved IPs", reserved_ips.sync),
    ("block storage", block_storage.sync),
    ("SSH keys", ssh_keys.sync),
    ("users", users.sync),
)


@timeit
def start_vultr_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform ingestion of Vultr data. Otherwise warn and exit.
    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.vultr_api_key:
        logger.info(
            "Vultr import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    session = build_session(config.vultr_api_key)
    account_id = account.sync(
        neo4j_session,
        session,
        config.update_tag,
        config.vultr_account_id,
    )
    common_job_parameters: dict[str, Any] = {
        "UPDATE_TAG": config.update_tag,
        "ACCOUNT_ID": account_id,
    }

    for resource_name, sync in _RESOURCE_SYNCS:
        try:
            sync(
                neo4j_session,
                session,
                account_id,
                config.update_tag,
                common_job_parameters,
            )
        except requests.HTTPError as error:
            if not is_permission_error(error):
                raise
            # A sub-user's key carries only that user's ACLs. Skipping the
            # resource also skips its cleanup, so nodes from earlier syncs
            # are kept rather than deleted as stale.
            logger.warning(
                "The Vultr API key may not read %s (HTTP %s); skipping them and "
                "keeping previously synced data. Grant the key's user the "
                "matching permission to sync them.",
                resource_name,
                error.response.status_code if error.response is not None else "?",
            )
