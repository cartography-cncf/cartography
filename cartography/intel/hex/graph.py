import logging
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Sequence
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.graph.job import GraphJob
from cartography.models.hex.data_connection import HexDataConnectionSchema
from cartography.models.hex.group import HexGroupSchema
from cartography.models.hex.group_grant import HexGroupGrantMatchLink
from cartography.models.hex.user import HexUserSchema
from cartography.models.hex.workspace import HexWorkspaceSchema

logger = logging.getLogger(__name__)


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
    # A connection without reported group access would lose grants that Hex did
    # not revoke, so keep every grant in the workspace until a complete report.
    if any(connection["group_access"] is None for connection in connections):
        logger.warning(
            "Hex did not report group access for every data connection in "
            "workspace %s; skipping stale group grant cleanup for this sync.",
            workspace_id,
        )
    else:
        GraphJob.from_matchlink(grant, "HexWorkspace", workspace_id, update_tag).run(
            neo4j_session
        )
    cleanup_parameters = {"UPDATE_TAG": update_tag, "WORKSPACE_ID": workspace_id}
    for schema, _ in resources:
        GraphJob.from_node_schema(schema, cleanup_parameters).run(neo4j_session)
