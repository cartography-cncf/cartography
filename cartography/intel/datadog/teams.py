import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import DatadogIncompleteListError
from cartography.intel.datadog.util import paginated_get
from cartography.intel.datadog.util import relationship_id
from cartography.intel.datadog.util import scoped_id
from cartography.intel.datadog.util import scoped_ids
from cartography.models.datadog.team import DatadogTeamHasSubteamMatchLink
from cartography.models.datadog.team import DatadogTeamSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    """Return every team with its complete membership listing."""
    teams = paginated_get(api_session, base_url, "/api/v2/team")
    return [
        (
            team,
            paginated_get(
                api_session,
                base_url,
                f"/api/v2/team/{team['id']}/memberships",
            ),
        )
        for team in teams
    ]


def transform(
    raw_teams: list[tuple[dict[str, Any], list[dict[str, Any]]]],
) -> list[dict[str, Any]]:
    """Keep team identity fields and member IDs. Member details are never read."""
    teams = []
    for team, memberships in raw_teams:
        attributes = team.get("attributes") or {}
        member_ids: set[str] = set()
        admin_ids: set[str] = set()
        for membership in memberships:
            try:
                user_id = relationship_id(membership, "user")
            except (AttributeError, KeyError, TypeError):
                user_id = None
            if not isinstance(user_id, str) or not user_id:
                raise DatadogIncompleteListError(
                    f"Invalid Datadog team membership user ID for team {team['id']}."
                )
            member_ids.add(user_id)
            if (membership.get("attributes") or {}).get("role") == "admin":
                admin_ids.add(user_id)
        teams.append(
            {
                "id": team["id"],
                "name": attributes.get("name"),
                "handle": attributes.get("handle"),
                "user_count": attributes.get("user_count"),
                "is_managed": attributes.get("is_managed"),
                "is_open_membership": attributes.get("is_open_membership"),
                "provisioned_by": attributes.get("provisioned_by"),
                "created_at": attributes.get("created_at"),
                "modified_at": attributes.get("modified_at"),
                "member_ids": sorted(member_ids),
                "admin_ids": sorted(admin_ids),
            },
        )
    return teams


@timeit
def load_teams(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info("Loading %d Datadog teams for organization %s", len(data), org_id)
    load(
        neo4j_session,
        DatadogTeamSchema(),
        (
            dict(
                team,
                id=scoped_id(org_id, team["id"]),
                provider_id=team["id"],
                member_node_ids=scoped_ids(org_id, team["member_ids"]),
                admin_node_ids=scoped_ids(org_id, team["admin_ids"]),
            )
            for team in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(DatadogTeamSchema(), common_job_parameters).run(
        neo4j_session,
    )


@timeit
def get_hierarchy(api_session: requests.Session, base_url: str) -> list[dict[str, Any]]:
    return paginated_get(
        api_session, base_url, "/api/v2/team-hierarchy-links", require_page_total=True
    )


def transform_hierarchy(raw_links: list[dict[str, Any]]) -> list[dict[str, Any]]:
    links = []
    for item in raw_links:
        try:
            parent_id = relationship_id(item, "parent_team")
            child_id = relationship_id(item, "sub_team")
        except (AttributeError, KeyError, TypeError):
            raise DatadogIncompleteListError(
                "Invalid Datadog team hierarchy endpoints."
            ) from None
        if not all(isinstance(value, str) and value for value in (parent_id, child_id)):
            raise DatadogIncompleteListError(
                "Missing Datadog team hierarchy endpoints."
            )
        links.append({"parent_id": parent_id, "child_id": child_id})
    return links


@timeit
def load_hierarchy(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d Datadog team hierarchy links for organization %s",
        len(data),
        org_id,
    )
    load_matchlinks(
        neo4j_session,
        DatadogTeamHasSubteamMatchLink(),
        (
            {
                "parent_node_id": scoped_id(org_id, link["parent_id"]),
                "child_node_id": scoped_id(org_id, link["child_id"]),
            }
            for link in data
        ),
        lastupdated=update_tag,
        _sub_resource_label="DatadogOrganization",
        _sub_resource_id=org_id,
    )


@timeit
def cleanup_hierarchy(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_matchlink(
        DatadogTeamHasSubteamMatchLink(),
        "DatadogOrganization",
        common_job_parameters["ORG_ID"],
        common_job_parameters["UPDATE_TAG"],
    ).run(neo4j_session)
