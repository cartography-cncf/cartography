import copy
import logging
import uuid

import neo4j

from cartography.config import Config
from cartography.intel.microsoft import credentials
from cartography.intel.microsoft.defender import start_defender_ingestion
from cartography.intel.microsoft.entra import start_entra_ingestion
from cartography.intel.microsoft.intune import start_intune_ingestion
from cartography.intel.microsoft.o365 import start_o365_ingestion
from cartography.intel.microsoft.resources import DEFENDER_RESOURCES
from cartography.intel.microsoft.util import requested_microsoft_syncs
from cartography.util import timeit

logger = logging.getLogger(__name__)


def _with_tenant_guid(config: Config) -> Config:
    """
    Return a copy of config whose Microsoft tenant ID is the tenant's lowercase
    GUID, so every Microsoft node keys on the same tenant ID as the Azure module.
    The configured tenant can be a GUID in any case or a domain. Only a domain
    needs a token to resolve.
    """
    try:
        tenant_id = str(uuid.UUID(config.microsoft_tenant_id or ""))
    except ValueError:
        credential = credentials.make_credential(
            config.microsoft_tenant_id or "",
            config.microsoft_client_id,
            config.microsoft_client_secret,
            delegated_auth=config.microsoft_delegated_auth,
            access_token=config.microsoft_access_token,
        )
        tenant_id = credentials.tenant_guid(credential)
    resolved = copy.copy(config)
    resolved.microsoft_tenant_id = tenant_id
    # DEPRECATED: legacy alias of microsoft_tenant_id, kept in step with it.
    # Remove in v1.0.0.
    resolved.entra_tenant_id = tenant_id
    return resolved


@timeit
def start_microsoft_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    Perform ingestion of Microsoft tenant data. Application authentication runs
    Entra, Intune, O365, and Defender; delegated authentication runs Entra only.

    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.microsoft_tenant_id or (
        not config.microsoft_delegated_auth
        and (not config.microsoft_client_id or not config.microsoft_client_secret)
    ):
        logger.info(
            "Microsoft import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    if config.microsoft_delegated_auth:
        logger.warning(
            "Microsoft delegated authentication is a best-effort Entra-only "
            "mode. Intune, O365, and Defender ingestion were not attempted. Prefer "
            "application authentication for complete inventory.",
        )
    config = _with_tenant_guid(config)
    requested = requested_microsoft_syncs(config)
    if requested is not None:
        logger.info(
            "Microsoft selective sync enabled for: %s", ", ".join(sorted(requested))
        )
    start_entra_ingestion(neo4j_session, config)
    if config.microsoft_delegated_auth:
        return
    if requested is None or "intune" in requested:
        start_intune_ingestion(neo4j_session, config)
    if requested is None or "o365" in requested:
        start_o365_ingestion(neo4j_session, config)
    if requested is None or not requested.isdisjoint(DEFENDER_RESOURCES):
        start_defender_ingestion(neo4j_session, config)
