from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.client.core.tx import run_autocommit_query_with_retry
from cartography.graph.job import GraphJob
from cartography.models.hex.data_connection import HexDataConnectionSchema
from cartography.models.hex.group import HexGroupSchema
from cartography.models.hex.group_grant import HexGroupGrantMatchLink
from cartography.models.hex.user import HexUserSchema
from cartography.models.hex.workspace import HexWorkspaceSchema


def _group_grants(
    workspace_id: str, connections: Iterable[dict[str, Any]]
) -> Iterator[dict[str, str]]:
    for connection in connections:
        for entry in connection["group_access"] or ():
            group_id, access = entry.rsplit(":", 1)
            if access in ("QUERY", "VIEW_RESULTS"):
                yield {
                    "group_id": f"{workspace_id}/{group_id}",
                    "connection_id": connection["id"],
                    "access": access,
                }


def persist_snapshot(
    neo4j_session: neo4j.Session,
    workspace_id: str,
    update_tag: int,
    users: Iterable[dict[str, Any]],
    groups: Iterable[dict[str, Any]],
    connections: Sequence[dict[str, Any]],
) -> None:
    """Load a validated Hex workspace snapshot, then remove its stale resources and edges."""
    load(
        neo4j_session,
        HexWorkspaceSchema(),
        [{"id": workspace_id}],
        lastupdated=update_tag,
    )

    resources = (
        (HexUserSchema(), users),
        (HexGroupSchema(), groups),
        (HexDataConnectionSchema(), connections),
    )
    for schema, records in resources:
        load(
            neo4j_session,
            schema,
            records,
            lastupdated=update_tag,
            WORKSPACE_ID=workspace_id,
        )

    grant = HexGroupGrantMatchLink()
    load_matchlinks(
        neo4j_session,
        grant,
        _group_grants(workspace_id, connections),
        lastupdated=update_tag,
        _sub_resource_label="HexWorkspace",
        _sub_resource_id=workspace_id,
    )
    run_autocommit_query_with_retry(
        neo4j_session,
        """
        MATCH (:HexGroup)-[r:CAN_ACCESS]->(c:HexDataConnection)
        WHERE c.id IN $reported_connection_ids
          AND r._sub_resource_label = 'HexWorkspace'
          AND r._sub_resource_id = $workspace_id
          AND r.lastupdated <> $update_tag
        CALL (r) { DELETE r } IN TRANSACTIONS OF 1000 ROWS
        """,
        {
            "reported_connection_ids": [
                c["id"] for c in connections if c["group_access"] is not None
            ],
            "workspace_id": workspace_id,
            "update_tag": update_tag,
        },
    )
    cleanup_parameters = {"UPDATE_TAG": update_tag, "WORKSPACE_ID": workspace_id}
    for schema, _ in resources:
        GraphJob.from_node_schema(schema, cleanup_parameters).run(neo4j_session)
