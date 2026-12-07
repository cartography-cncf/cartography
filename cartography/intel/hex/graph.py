from collections.abc import Iterable
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.models.hex.data_connection import HexDataConnectionSchema
from cartography.models.hex.group import HexGroupSchema
from cartography.models.hex.user import HexUserSchema
from cartography.models.hex.workspace import HexWorkspaceSchema


def persist_snapshot(
    neo4j_session: neo4j.Session,
    workspace_id: str,
    update_tag: int,
    users: Iterable[dict[str, Any]],
    groups: Iterable[dict[str, Any]],
    connections: Iterable[dict[str, Any]],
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

    cleanup_parameters = {"UPDATE_TAG": update_tag, "WORKSPACE_ID": workspace_id}
    for schema, _ in resources:
        GraphJob.from_node_schema(schema, cleanup_parameters).run(neo4j_session)
