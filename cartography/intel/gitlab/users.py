"""
GitLab Users Intelligence Module

This module handles syncing of GitLab users and their group memberships.
Users are fetched from the organization and all descendant groups, along with
their access levels and roles.

LIMITATION: This module only syncs CURRENT members of the organization and its groups.
Users who are not current members (e.g., former employees, external contributors who
committed to projects but were never members) are not tracked. Future enhancements
could add commit author tracking to capture these users.
"""

import logging
from dataclasses import dataclass
from dataclasses import field
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import run_autocommit_query_with_retry
from cartography.intel.common.user_memberships import reconcile_user_memberships
from cartography.intel.gitlab.organizations import get_organization
from cartography.intel.gitlab.util import get_paginated
from cartography.models.gitlab.users import GitLabUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# Map GitLab access levels to role names
ACCESS_LEVEL_TO_ROLE = {
    5: "minimal_access",
    10: "guest",
    15: "planner",
    20: "reporter",
    25: "security_manager",
    30: "developer",
    40: "maintainer",
    50: "owner",
}

_RECOVERABLE_SCOPE_STATUS_CODES = {403, 404}


def _is_recoverable_scope_error(err: requests.exceptions.HTTPError) -> bool:
    return (
        err.response is not None
        and err.response.status_code in _RECOVERABLE_SCOPE_STATUS_CODES
    )


def get_group_members(
    gitlab_url: str, token: str, group_id: int
) -> list[dict[str, Any]]:
    """
    Fetch all members for a specific group from GitLab, including inherited members.

    Uses the /groups/:id/members/all endpoint which returns members from ancestor groups.
    If a user is a member of multiple ancestor groups, only the highest access level is returned.
    """
    logger.debug(f"Fetching members for group ID {group_id}")
    members = get_paginated(gitlab_url, token, f"/api/v4/groups/{group_id}/members/all")
    logger.debug(f"Fetched {len(members)} members for group ID {group_id}")
    return members


def get_commits(
    gitlab_url: str, token: str, project_id: int, since_days: int = 90
) -> list[dict[str, Any]]:
    """
    Fetch commits for a specific project from GitLab.

    Uses the /projects/:id/repository/commits endpoint.
    Returns commit data including author name, email, and committed date.

    :param gitlab_url: GitLab instance URL
    :param token: GitLab API token
    :param project_id: Numeric project ID
    :param since_days: Only fetch commits from the last N days. Defaults to 90.
    :return: List of commit dicts
    """
    logger.debug(f"Fetching commits for project ID {project_id}")

    # Calculate the since date
    since_date = datetime.now(timezone.utc) - timedelta(days=since_days)
    extra_params = {"since": since_date.isoformat()}
    logger.debug(
        f"Fetching commits since {since_date.isoformat()} ({since_days} days ago)"
    )

    commits = get_paginated(
        gitlab_url,
        token,
        f"/api/v4/projects/{project_id}/repository/commits",
        extra_params=extra_params,
    )
    logger.debug(f"Fetched {len(commits)} commits for project ID {project_id}")
    return commits


def transform_commit_activity(
    commits_by_project: dict[int, list[dict[str, Any]]],
    users_by_email: dict[str, int],
    users_by_name: dict[str, int],
    user_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Transform commits into user-project commit activity records.

    Groups commits by (author identifier, project) and calculates statistics.
    Takes existing user records and creates new records with commit properties added.

    Matching strategy:
    1. Match by author_email first.
    2. Fall back to author_name when email is unavailable or not exposed by the
       GitLab members API for the current token/instance.

    :param commits_by_project: Dict mapping project_id to list of commits
    :param users_by_email: Dict mapping user email to user ID
    :param users_by_name: Dict mapping user display name to user ID
    :param user_records: Existing user records with all user properties
    :return: List of commit activity records (user data + commit properties)
    """
    # Build a lookup from web_url to user record for quick access
    users_by_id = {record["id"]: record for record in user_records}

    # Aggregate: (user_id, project_id) -> list of commit dates
    activity: dict[tuple[int, int], list[str]] = {}

    # Track matching stats for logging
    email_matches = 0
    name_matches = 0
    no_matches = 0

    for project_id, commits in commits_by_project.items():
        for commit in commits:
            committed_date = commit.get("committed_date")
            author_email = commit.get("author_email")
            author_name = commit.get("author_name")
            if not committed_date:
                continue

            if author_email and author_email in users_by_email:
                user_id = users_by_email[author_email]
                email_matches += 1
            elif author_name and author_name in users_by_name:
                user_id = users_by_name[author_name]
                name_matches += 1
            else:
                no_matches += 1
                continue

            key = (user_id, project_id)

            if key not in activity:
                activity[key] = []
            activity[key].append(committed_date)

    logger.info(
        f"Commit author matching: {email_matches} by email, "
        f"{name_matches} by name, {no_matches} unmatched"
    )

    # Build records by taking existing user data and adding commit properties
    records = []
    for (user_id, project_id), dates in activity.items():
        # Parse ISO dates to datetime objects for proper timezone-aware comparison
        commit_dates = [
            datetime.fromisoformat(date.replace("Z", "+00:00")) for date in dates
        ]

        # Find the user record (may have multiple if they have group memberships)
        # Just take the first one since we only need the user properties
        base_user_data = users_by_id.get(user_id)
        if not base_user_data:
            logger.warning(
                f"User {user_id} not found in user records, skipping commit activity"
            )
            continue

        # Get min/max dates and convert back to ISO format with Z suffix
        first_date = min(commit_dates).isoformat().replace("+00:00", "Z")
        last_date = max(commit_dates).isoformat().replace("+00:00", "Z")

        # Create new record with user properties + commit properties
        record = {
            **base_user_data,  # Copy all user properties
            "project_id": project_id,
            "commit_count": len(dates),
            "first_commit_date": first_date,
            "last_commit_date": last_date,
        }
        # Remove group relationship properties since this is for commits
        record.pop("group_id", None)
        record.pop("root_group_id", None)
        record.pop("role", None)
        record.pop("access_level", None)

        records.append(record)

    logger.info(f"Transformed {len(records)} user-project commit relationships")
    return records


def transform_users_and_memberships(
    org_members: list[dict[str, Any]],
    group_members_by_group: dict[int, list[dict[str, Any]]],
    gitlab_url: str,
    organization_id: int,
) -> list[dict[str, Any]]:
    """Emit a separate membership row for the root group and each descendant."""
    records = []
    for group_id, members in [
        (organization_id, org_members),
        *group_members_by_group.items(),
    ]:
        group_field = "root_group_id" if group_id == organization_id else "group_id"
        for member in members:
            if not member.get("id") or "_bot_" in member.get("username", ""):
                continue
            access_level = member.get("access_level")
            records.append(
                {
                    "id": member["id"],
                    "web_url": member.get("web_url"),
                    "username": member.get("username"),
                    "name": member.get("name"),
                    "state": member.get("state"),
                    "email": member.get("email"),
                    "access_level": access_level,
                    group_field: group_id,
                    "gitlab_url": gitlab_url,
                    "is_admin": member.get("is_admin", False),
                    "role": (
                        ACCESS_LEVEL_TO_ROLE.get(access_level, "unknown")
                        if isinstance(access_level, int)
                        else "unknown"
                    ),
                }
            )
    return records


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    user_records: list[dict[str, Any]],
    org_id: int,
    gitlab_url: str,
    update_tag: int,
) -> None:
    """
    Load GitLab users and their group memberships into the graph.

    Note: Uses GitLabUserSchema which defines both MEMBER_OF (to groups) and
    COMMITTED_TO (to projects) relationships. Cartography automatically skips
    relationships when the required PropertyRef fields are missing from the data.
    Membership rows identify a root group or a descendant group.
    """
    load(
        neo4j_session,
        GitLabUserSchema(),
        user_records,
        lastupdated=update_tag,
        org_id=org_id,
        gitlab_url=gitlab_url,
    )


@timeit
def load_commit_activity(
    neo4j_session: neo4j.Session,
    activity_records: list[dict[str, Any]],
    org_id: int,
    gitlab_url: str,
    update_tag: int,
) -> None:
    """
    Load GitLab user commit activity into the graph.

    Note: Uses the same GitLabUserSchema as load_users(). Cartography automatically
    skips relationships when the required PropertyRef fields are missing from the data.
    Commit rows identify a project and omit the group membership identifiers.
    """
    load(
        neo4j_session,
        GitLabUserSchema(),
        activity_records,
        lastupdated=update_tag,
        org_id=org_id,
        gitlab_url=gitlab_url,
    )


@dataclass
class UserSyncCoverage:
    """Membership and activity reads that could not complete for this root group."""

    unread_groups: set[int] = field(default_factory=set)
    unread_projects: set[int] = field(default_factory=set)


@timeit
def cleanup_users(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
    org_id: int,
    gitlab_url: str,
    coverage: UserSyncCoverage | None = None,
) -> None:
    """Prune membership and activity edges only at their owning targets."""
    coverage = coverage or UserSyncCoverage()
    params = {
        **common_job_parameters,
        "org_id": org_id,
        "gitlab_url": gitlab_url,
        "unread_groups": list(coverage.unread_groups),
        "unread_projects": list(coverage.unread_projects),
    }
    root = "MATCH (org:GitLabOrganization{id: $org_id, gitlab_url: $gitlab_url})"
    group_targets = """
        CALL (org) {
            RETURN org AS target
            UNION ALL
            MATCH (org)-[:RESOURCE]->(target:GitLabGroup) RETURN target
        }
        WITH target WHERE NOT target.id IN $unread_groups
        MATCH (:GitLabUser)-[r:MEMBER_OF]->(target)
    """
    delete_stale = """
        WHERE r.lastupdated <> $UPDATE_TAG
        CALL (r) { DELETE r } IN TRANSACTIONS OF 500 ROWS
    """
    run_autocommit_query_with_retry(
        neo4j_session, root + group_targets + delete_stale, params
    )
    if coverage.unread_groups:
        # Both commit attribution and the set of users owned by the organization
        # require a complete membership inventory.
        logger.warning(
            "Preserving GitLab users and commit activity after incomplete membership reads for organization %s",
            org_id,
        )
        return
    project_targets = """
        MATCH (org)-[:RESOURCE]->(target:GitLabProject)
        WHERE NOT target.id IN $unread_projects
        MATCH (:GitLabUser)-[r:COMMITTED_TO]->(target)
    """
    run_autocommit_query_with_retry(
        neo4j_session, root + project_targets + delete_stale, params
    )
    # Keep any user that still holds preserved COMMITTED_TO edges on an unread
    # project in this organization so DETACH DELETE does not wipe that activity
    # (and keeping RESOURCE lets the next complete sync clean up the user).
    preserve_unread_project_authors = (
        "EXISTS { (user)-[:COMMITTED_TO]->(p:GitLabProject)<-[:RESOURCE]-(scope) "
        "WHERE p.id IN $unread_projects }"
        if coverage.unread_projects
        else None
    )
    reconcile_user_memberships(
        neo4j_session,
        scope_match="id: $org_id, gitlab_url: $gitlab_url",
        user_label="GitLabUser",
        scope_label="GitLabOrganization",
        parameters=params,
        preserve_user_where=preserve_unread_project_authors,
    )


@timeit
def sync_gitlab_users(
    neo4j_session: neo4j.Session,
    gitlab_url: str,
    token: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
    groups: list[dict[str, Any]],
    projects: list[dict[str, Any]],
    commits_since_days: int = 90,
) -> UserSyncCoverage:
    """
    Sync GitLab users, their group memberships, and commit activity for a specific organization.

    :param commits_since_days: Number of days of commit history to fetch. Defaults to 90.
    """
    organization_id = common_job_parameters.get("ORGANIZATION_ID")
    if not organization_id:
        raise ValueError("ORGANIZATION_ID must be provided in common_job_parameters")

    logger.info(f"Syncing GitLab users for organization {organization_id}")

    # Fetch the organization to get its URL
    org = get_organization(gitlab_url, token, organization_id)
    org_url: str = org["web_url"]
    org_name: str = org["name"]

    logger.info(f"Syncing users for organization: {org_name} ({org_url})")

    coverage = UserSyncCoverage()

    # Fetch organization members
    try:
        org_members = get_group_members(gitlab_url, token, organization_id)
        logger.debug(
            "Fetched %s members from organization %s", len(org_members), org_name
        )
    except requests.exceptions.HTTPError as e:
        if not _is_recoverable_scope_error(e):
            raise
        logger.warning(
            "Failed to fetch members for organization %s (status %s); preserving existing memberships",
            org_name,
            e.response.status_code if e.response is not None else None,
        )
        coverage.unread_groups.add(organization_id)
        org_members = []

    # Fetch members for all descendant groups
    group_members_by_group: dict[int, list[dict[str, Any]]] = {}
    for group in groups:
        group_id = group.get("id")
        if not group_id:
            continue

        try:
            members = get_group_members(gitlab_url, token, group_id)
            if members:
                group_members_by_group[group_id] = members
                logger.debug("Fetched %s members for group %s", len(members), group_id)
        except requests.exceptions.HTTPError as e:
            if not _is_recoverable_scope_error(e):
                raise
            logger.warning(
                "Failed to fetch members for group %s (status %s); preserving existing memberships",
                group_id,
                e.response.status_code if e.response is not None else None,
            )
            coverage.unread_groups.add(group_id)
            continue

    logger.info(
        f"Fetched members from {len(group_members_by_group)} groups in {org_name}"
    )

    # Transform users and memberships into records
    user_records = transform_users_and_memberships(
        org_members, group_members_by_group, gitlab_url, organization_id
    )

    if not user_records:
        logger.info(f"No users found for organization {org_name}")
        return coverage

    # Load users and their group memberships into Neo4j
    load_users(neo4j_session, user_records, organization_id, gitlab_url, update_tag)

    # Build email/name mappings for commit author matching.
    users_by_email: dict[str, int] = {}
    users_by_name: dict[str, int] = {}

    # Collect all members (org + groups) to process
    all_members = list(org_members)
    for members in group_members_by_group.values():
        all_members.extend(members)

    for member in all_members:
        email = member.get("email")
        user_id = member.get("id")
        username = member.get("username", "")

        # Skip bot users
        if "_bot_" in username:
            continue

        # Build email mapping (if email is available)
        if email and user_id:
            users_by_email[email] = user_id
        name = member.get("name")
        if name and user_id:
            users_by_name[name] = user_id

    logger.info(
        "Built commit author mappings: %d by email, %d by name",
        len(users_by_email),
        len(users_by_name),
    )

    # Fetch commits for all projects to build commit activity
    commits_by_project: dict[int, list[dict[str, Any]]] = {}
    for project in projects:
        project_id = project.get("id")
        if not project_id:
            continue

        try:
            commits = get_commits(gitlab_url, token, project_id, commits_since_days)
            if commits:
                commits_by_project[project_id] = commits
                logger.debug(
                    "Fetched %s commits for project %s", len(commits), project_id
                )
        except requests.exceptions.HTTPError as e:
            if not _is_recoverable_scope_error(e):
                raise
            logger.warning(
                "Failed to fetch commits for project %s (status %s); preserving existing commit activity",
                project_id,
                e.response.status_code if e.response is not None else None,
            )
            coverage.unread_projects.add(project_id)
            continue

    logger.debug("Fetched commits from %s projects", len(commits_by_project))

    # Transform and load commit activity
    if commits_by_project:
        activity_records = transform_commit_activity(
            commits_by_project, users_by_email, users_by_name, user_records
        )
        if activity_records:
            load_commit_activity(
                neo4j_session,
                activity_records,
                organization_id,
                gitlab_url,
                update_tag,
            )

    logger.info("GitLab users sync completed")
    return coverage
