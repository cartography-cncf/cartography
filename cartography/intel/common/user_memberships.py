"""Scoped cleanup for user nodes shared by several tenants."""

from typing import Any

import neo4j

from cartography.client.core.tx import run_autocommit_query_with_retry


def reconcile_user_memberships(
    session: neo4j.Session,
    *,
    scope_match: str,
    user_label: str,
    scope_label: str,
    reconcile: str,
    parameters: dict[str, Any],
    stale_only: bool = False,
) -> None:
    """Reconcile one tenant's RESOURCE edges and remove users after their last membership.

    Callers supply static schema fragments. The provider-specific clause runs with
    the user locked, so overlapping tenant syncs see each other's committed edges
    when choosing compatibility properties or checking the last membership.
    """
    run_autocommit_query_with_retry(
        session,
        f"""
        MATCH (scope:{scope_label}{{{scope_match}}})-[resource:RESOURCE]->(user:{user_label})
        {"WHERE resource.lastupdated <> $UPDATE_TAG" if stale_only else ""}
        CALL (scope, resource, user) {{
            SET user._membership_lock = true
            REMOVE user._membership_lock
            FOREACH (_ IN CASE WHEN resource.lastupdated <> $UPDATE_TAG THEN [1] ELSE [] END |
                DELETE resource)
            {reconcile}
            WITH user WHERE NOT EXISTS {{ (:{scope_label})-[:RESOURCE]->(user) }}
            DETACH DELETE user
        }} IN TRANSACTIONS OF 500 ROWS
        """,
        parameters,
    )
