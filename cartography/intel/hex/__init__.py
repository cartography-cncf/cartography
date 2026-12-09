import logging

import neo4j

from cartography.config import Config
from cartography.intel.hex import client
from cartography.intel.hex.graph import persist_snapshot
from cartography.intel.hex.resources import transform_connection
from cartography.intel.hex.resources import transform_group
from cartography.intel.hex.resources import transform_user
from cartography.util import timeit

logger = logging.getLogger(__name__)
MAX_MEMBERSHIPS = 100_000


@timeit
def start_hex_ingestion(neo4j_session: neo4j.Session, config: Config) -> None:
    if not config.hex_api_token:
        logger.info("Hex import is not configured - skipping this module.")
        return
    sync(
        neo4j_session,
        config.hex_api_token,
        config.hex_workspace_id,
        config.update_tag,
        config.hex_api_url,
    )


def sync(
    neo4j_session: neo4j.Session,
    api_token: str,
    workspace_id: str | None,
    update_tag: int,
    api_url: str | None = None,
) -> None:
    """Validate a complete workspace snapshot before writing to Neo4j."""
    url = client.api_url(api_url)
    if workspace_id is not None:
        client.identifier(workspace_id)

    with client.build_session(api_token) as session:
        identity = client.get_object(session, url, "users/me")
        org = client.object_value(identity.get("org"), "org")
        actual_workspace_id = client.identifier(org.get("id"))
        if workspace_id is not None and workspace_id != actual_workspace_id:
            raise client.HexAPIError(
                "Hex token does not match the configured workspace ID"
            )
        workspace_id = actual_workspace_id

        users = [
            transform_user(row, workspace_id)
            for row in client.list_records(session, url, "users")
        ]
        user_ids = {row["provider_id"] for row in users}
        groups = [
            transform_group(row, workspace_id)
            for row in client.list_records(
                session, url, "groups", max_records=client.MAX_GROUPS
            )
        ]
        membership_count = 0
        for group in groups:
            group_id = group["provider_id"]
            detail = transform_group(
                client.get_object(session, url, f"groups/{group_id}"),
                workspace_id,
            )
            if detail["provider_id"] != group_id:
                raise client.HexAPIError("Hex returned details for a different group")
            group.update(
                {key: value for key, value in detail.items() if value is not None}
            )
            member_ids = []
            member_user_ids = []
            for row in client.list_records(session, url, "users", group_id=group_id):
                member = transform_user(row, workspace_id)
                if member["provider_id"] not in user_ids:
                    raise client.HexAPIError(
                        "Hex group contains a user missing from the workspace listing"
                    )
                membership_count += 1
                if membership_count > MAX_MEMBERSHIPS:
                    raise client.HexAPIError(
                        "Hex workspace exceeded the group membership limit"
                    )
                member_ids.append(member["provider_id"])
                member_user_ids.append(member["id"])
            group["member_ids"] = member_ids
            group["member_user_ids"] = member_user_ids
        group_ids = {group["provider_id"] for group in groups}
        connections = [
            transform_connection(row, workspace_id, group_ids)
            for row in client.list_records(session, url, "data-connections")
        ]

    logger.info(
        "Loading Hex snapshot: %d users, %d groups, %d memberships, and %d data connections",
        len(users),
        len(groups),
        membership_count,
        len(connections),
    )
    persist_snapshot(
        neo4j_session, workspace_id, update_tag, users, groups, connections
    )
