import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

import neo4j
import requests

from cartography.config import Config
from cartography.intel.datadog import authn_mappings
from cartography.intel.datadog import cloud_integrations
from cartography.intel.datadog import credentials
from cartography.intel.datadog import organization
from cartography.intel.datadog import roles
from cartography.intel.datadog import teams
from cartography.intel.datadog import users
from cartography.intel.datadog.util import build_base_url
from cartography.intel.datadog.util import build_session
from cartography.intel.datadog.util import DatadogIncompleteListError
from cartography.intel.datadog.util import optional_read
from cartography.util import timeit

logger = logging.getLogger(__name__)

Loader = Callable[[neo4j.Session, list[dict[str, Any]], str, int], None]
Cleanup = Callable[[neo4j.Session, dict[str, Any]], None]


@dataclass(frozen=True)
class OptionalSource:
    """A Datadog source that the sync skips when the credential can't read it.

    `requires` names another source that must have been read first. The access
    token listing also answers callers with only `user_app_keys`, and then
    returns just their own tokens. Reading application keys proves the
    credential has `org_app_keys_read`, so the token listing is complete.
    """

    name: str
    permission: str
    get: Callable[[requests.Session, str], Any]
    transform: Callable[[Any], list[dict[str, Any]]]
    load: Loader
    cleanup: Cleanup | None
    requires: str | None = None


OPTIONAL_SOURCES = (
    OptionalSource(
        "teams",
        "teams_read",
        teams.get,
        teams.transform,
        teams.load_teams,
        teams.cleanup,
    ),
    OptionalSource(
        "team hierarchy",
        "teams_read",
        teams.get_hierarchy,
        teams.transform_hierarchy,
        teams.load_hierarchy,
        None,
        requires="teams",
    ),
    OptionalSource(
        "AuthN mappings",
        "user_access_read",
        authn_mappings.get,
        authn_mappings.transform,
        authn_mappings.load_mappings,
        authn_mappings.cleanup,
    ),
    OptionalSource(
        "API keys",
        "api_keys_read",
        credentials.get_api_keys,
        credentials.transform_api_keys,
        credentials.load_api_keys,
        credentials.cleanup_api_keys,
    ),
    OptionalSource(
        "application keys",
        "org_app_keys_read",
        credentials.get_application_keys,
        credentials.transform_application_keys,
        credentials.load_application_keys,
        credentials.cleanup_application_keys,
    ),
    OptionalSource(
        "access tokens",
        "org_app_keys_read",
        credentials.get_access_tokens,
        credentials.transform_access_tokens,
        credentials.load_access_tokens,
        credentials.cleanup_access_tokens,
        requires="application keys",
    ),
    OptionalSource(
        "AWS integrations",
        "aws_configuration_read",
        cloud_integrations.get_aws,
        cloud_integrations.transform_aws,
        cloud_integrations.load_aws,
        cloud_integrations.cleanup_aws,
    ),
    OptionalSource(
        "Google Cloud integrations",
        "gcp_configuration_read",
        cloud_integrations.get_gcp,
        cloud_integrations.transform_gcp,
        cloud_integrations.load_gcp,
        cloud_integrations.cleanup_gcp,
    ),
    OptionalSource(
        "Azure integrations",
        "azure_configuration_read",
        cloud_integrations.get_azure,
        cloud_integrations.transform_azure,
        cloud_integrations.load_azure,
        cloud_integrations.cleanup_azure,
    ),
)


@timeit
def start_datadog_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    """
    If this module is configured, perform read-only ingestion of Datadog
    access governance data. Otherwise warn and exit.

    Users, service accounts, roles, and permissions are required. Teams, AuthN
    mappings, credential metadata, and cloud integrations are optional: a
    source the credential can't read is skipped and keeps its existing graph
    data. Every read finishes before any write or cleanup for the organization.
    Optional sources load in `OPTIONAL_SOURCES` order, after the identities
    they link to, with teams before the AuthN mappings that assign them.

    :param neo4j_session: Neo4J session for database interface
    :param config: A cartography.config object
    :return: None
    """
    if not config.datadog_app_key:
        logger.info(
            "Datadog import is not configured - skipping this module. "
            "See docs to configure.",
        )
        return

    base_url = build_base_url(config.datadog_site)
    api_session = build_session(config.datadog_api_key, config.datadog_app_key)
    tenant = organization.transform(organization.get(api_session, base_url), base_url)
    raw_permissions = roles.get_permissions(api_session, base_url)
    permission_data = roles.transform_permissions(raw_permissions)
    role_data = roles.transform(roles.get(api_session, base_url), raw_permissions)
    user_data, service_accounts = users.transform(users.get(api_session, base_url))
    transformed: list[tuple[OptionalSource, list[dict[str, Any]]]] = []
    for source in OPTIONAL_SOURCES:
        if source.requires and source.requires not in {
            read.name for read, _ in transformed
        }:
            logger.warning(
                "Skipping Datadog %s because %s weren't read. Existing %s data "
                "in the graph is unchanged.",
                source.name,
                source.requires,
                source.name,
            )
            continue
        raw = optional_read(
            source.name,
            source.permission,
            partial(source.get, api_session, base_url),
        )
        if raw is not None:
            transformed.append((source, source.transform(raw)))

    sources = {source.name: data for source, data in transformed}
    if "team hierarchy" in sources:
        team_ids = {team["id"] for team in sources["teams"]}
        if any(
            link["parent_id"] not in team_ids or link["child_id"] not in team_ids
            for link in sources["team hierarchy"]
        ):
            raise DatadogIncompleteListError(
                "Datadog team hierarchy references a team outside the listing."
            )

    org_id = tenant["id"]
    update_tag = config.update_tag
    common_job_parameters = {"ORG_ID": org_id, "UPDATE_TAG": update_tag}
    organization.load_organization(neo4j_session, tenant, update_tag)
    roles.load_permissions(neo4j_session, permission_data, org_id, update_tag)
    roles.load_roles(neo4j_session, role_data, org_id, update_tag)
    users.load_users(neo4j_session, user_data, org_id, update_tag)
    users.load_service_accounts(neo4j_session, service_accounts, org_id, update_tag)
    for source, data in transformed:
        source.load(neo4j_session, data, org_id, update_tag)

    roles.cleanup(neo4j_session, common_job_parameters)
    users.cleanup(neo4j_session, common_job_parameters)
    for source, _ in transformed:
        if source.cleanup is not None:
            source.cleanup(neo4j_session, common_job_parameters)
