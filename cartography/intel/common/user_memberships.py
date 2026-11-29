"""Scoped cleanup for user nodes shared by several tenants."""

from typing import Any

import neo4j

from cartography.client.core.tx import run_autocommit_query_with_retry
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysisbuilder import compile_query


def reconcile_user_memberships(
    session: neo4j.Session,
    *,
    scope_match: str,
    user_label: str,
    scope_label: str,
    parameters: dict[str, Any],
    projection: AnalysisJob | None = None,
    remove_member_of: bool = False,
    preserve_user_where: str | None = None,
) -> None:
    """Reconcile one tenant's RESOURCE edges and remove users after their last membership.

    Callers supply static schema fragments. The provider-specific clause runs with
    the user locked, so overlapping tenant syncs see each other's committed edges
    when choosing compatibility properties or checking the last membership.
    """
    # The outer transaction already binds and locks the affected user, including
    # users leaving this scope. Compile the typed write inside that transaction
    # so a concurrent refresh cannot interleave a read and a compatibility write,
    # and skip projection for users about to be deleted.
    project = ""
    if projection is not None:
        (statement,) = projection.statements
        project = (
            "WITH user CALL (user) { "
            f"WITH user WHERE EXISTS {{ (:{scope_label})-[:RESOURCE]->(user) }}\n"
            + compile_query(statement)
            + "\n}"
        )
    remove_membership = (
        """
        WITH scope, user
        OPTIONAL MATCH (user)-[stale:MEMBER_OF]->(scope)
        WHERE stale.lastupdated <> $UPDATE_TAG
        DELETE stale
    """
        if remove_member_of
        else ""
    )
    preserve_guard = f" AND NOT ({preserve_user_where})" if preserve_user_where else ""
    run_autocommit_query_with_retry(
        session,
        f"""
        MATCH (scope:{scope_label}{{{scope_match}}})-[resource:RESOURCE]->(user:{user_label})
        {"WHERE resource.lastupdated <> $UPDATE_TAG" if projection is None else ""}
        CALL (scope, resource, user) {{
            SET user._membership_lock = true
            REMOVE user._membership_lock
            FOREACH (_ IN CASE WHEN resource.lastupdated <> $UPDATE_TAG{preserve_guard} THEN [1] ELSE [] END |
                DELETE resource)
            {remove_membership}
            {project}
            WITH user WHERE NOT EXISTS {{ (:{scope_label})-[:RESOURCE]->(user) }}
            DETACH DELETE user
        }} IN TRANSACTIONS OF 500 ROWS
        """,
        parameters,
    )
