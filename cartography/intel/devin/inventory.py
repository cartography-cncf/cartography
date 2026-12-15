from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.devin.inventory import DevinEnterpriseSchema
from cartography.models.devin.inventory import DevinGitConnectionSchema
from cartography.models.devin.inventory import DevinIdpGroupSchema
from cartography.models.devin.inventory import DevinMembershipSchema
from cartography.models.devin.inventory import DevinOrganizationSchema
from cartography.models.devin.inventory import DevinRepositoryGrantSchema
from cartography.models.devin.inventory import DevinRepositorySchema
from cartography.models.devin.inventory import DevinRoleSchema
from cartography.util import timeit

Row = dict[str, Any]


def key(*parts: str) -> str:
    return "/".join(quote(part, safe="") for part in parts)


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or value in {".", ".."}:
        raise ValueError("Invalid Devin inventory identifier")
    return value


def get_pages(api: requests.Session, url: str) -> Iterator[list[Row]]:
    params: dict[str, int | str] = {"first": 100}
    seen_cursors: set[str] = set()
    count = 0
    expected_total = None
    while True:
        response = api.get(url, params=params, timeout=(10, 60), allow_redirects=False)
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Unexpected Devin response status {response.status_code}")
        page = response.json()
        if not isinstance(page, dict):
            raise ValueError("Invalid Devin collection response")
        items, has_next = page.get("items"), page.get("has_next_page")
        if (
            not isinstance(items, list)
            or any(not isinstance(item, dict) for item in items)
            or not isinstance(has_next, bool)
        ):
            raise ValueError("Invalid Devin collection items or pagination metadata")
        count += len(items)
        total = page.get("total")
        if total is not None:
            if (
                type(total) is not int
                or total < count
                or (expected_total is not None and total != expected_total)
            ):
                raise ValueError("Inconsistent Devin collection total")
            expected_total = total
        cursor = page.get("end_cursor")
        if has_next:
            if (
                not isinstance(cursor, str)
                or not cursor.strip()
                or cursor in seen_cursors
            ):
                raise ValueError("Missing or repeated Devin pagination cursor")
            seen_cursors.add(cursor)
            params = {"first": 100, "after": cursor}
        elif expected_total is not None and count != expected_total:
            raise ValueError("Incomplete Devin collection")
        yield items
        if not has_next:
            return


def scope_key(enterprise: str, org_id: str | None) -> str:
    return (
        key(enterprise, "org", org_id)
        if org_id is not None
        else key(enterprise, "enterprise")
    )


def role_key(enterprise: str, role: Row) -> str:
    return key(enterprise, identifier(role["role_type"]), identifier(role["role_id"]))


def assignments(row: Row, field: str, org_id: str | None) -> Iterator[Row]:
    values = row[field]
    if not isinstance(values, list):
        raise ValueError("Invalid Devin role assignment list")
    for assignment in values:
        role_type = assignment["role"]["role_type"]
        if role_type not in ("enterprise", "org"):
            raise ValueError("Unrecognized Devin role scope")
        if org_id is None:
            if role_type == "enterprise" and assignment.get("org_id") is None:
                yield assignment
        elif role_type == "org" and assignment.get("org_id") in (None, org_id):
            yield assignment


def group_row(row: Row, enterprise: str, org_id: str | None) -> Row:
    name = identifier(row["idp_group_name"])
    scope = scope_key(enterprise, org_id)
    return {
        "id": f"{scope}/{key(name)}",
        "idp_group_name": name,
        "org_id": org_id,
        "organization_key": scope if org_id is not None else None,
        "role_keys": [
            role_key(enterprise, a["role"])
            for a in assignments(row, "role_assignments", org_id)
        ],
    }


def memberships(
    row: Row, enterprise: str, org_id: str | None, source: str
) -> Iterator[Row]:
    principal = identifier(
        row["service_user_id" if source == "service_user" else "user_id"]
    )
    scope = scope_key(enterprise, org_id)
    by_group: dict[str | None, list[str]] = {}
    if source == "idp":
        for assignment in assignments(row, "idp_role_assignments", org_id):
            name = identifier(assignment["idp_group_name"])
            by_group.setdefault(name, []).append(
                role_key(enterprise, assignment["role"])
            )
    else:
        by_group[None] = [
            role_key(enterprise, a["role"])
            for a in assignments(row, "role_assignments", org_id)
        ]
    for group, role_keys in by_group.items():
        yield {
            "id": f"{scope}/{key(source, principal, group or '')}",
            "principal_id": principal,
            "source": source,
            "name": row.get("name"),
            "email": row.get("email") if source != "service_user" else None,
            "org_id": org_id,
            "organization_key": scope if org_id is not None else None,
            "group_name": group,
            "group_key": f"{scope}/{key(group)}" if group is not None else None,
            "role_keys": role_keys,
        }


def repository(row: Row, enterprise: str, connection_id: str) -> Row:
    if row["git_connection_id"] != connection_id:
        raise ValueError("Devin repository belongs to an unexpected Git connection")
    repo_id = identifier(row["provider_repository_id"])
    return {
        "id": key(enterprise, connection_id, repo_id),
        "provider_repository_id": repo_id,
        "connection_key": key(enterprise, connection_id),
        "repo_path": identifier(row["repo_path"]),
        "repo_full_name": row["repo_full_name"],
    }


def repository_grant(row: Row, enterprise: str, org_id: str) -> Row:
    permission = identifier(row["git_permission_id"])
    read_only = row.get("read_only")
    if read_only is not None and not isinstance(read_only, bool):
        raise ValueError("Invalid Devin Git permission read_only flag")
    scope = scope_key(enterprise, org_id)
    return {
        "id": f"{scope}/{key(permission)}",
        "git_permission_id": permission,
        "org_id": org_id,
        "git_connection_id": identifier(row["git_connection_id"]),
        "organization_key": scope,
        "connection_key": key(enterprise, identifier(row["git_connection_id"])),
        "repo_path": row.get("repo_path"),
        "group_prefix": row.get("group_prefix"),
        "prefix_path": row.get("prefix_path"),
        "depot_path": row.get("depot_path"),
        "read_only": read_only,
    }


def records(api: requests.Session, url: str) -> Iterator[Row]:
    for page in get_pages(api, url):
        yield from page


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api: requests.Session,
    api_url: str,
    enterprise: str,
    update_tag: int,
) -> None:
    base = f"{api_url}/v3/enterprise"
    org_schema = DevinOrganizationSchema()
    role_schema = DevinRoleSchema()
    group_schema = DevinIdpGroupSchema()
    member_schema = DevinMembershipSchema()
    connection_schema = DevinGitConnectionSchema()
    repo_schema = DevinRepositorySchema()
    grant_schema = DevinRepositoryGrantSchema()

    def put(schema: CartographyNodeSchema, rows: Iterable[Row]) -> None:
        load(
            neo4j_session,
            schema,
            rows,
            lastupdated=update_tag,
            ENTERPRISE_ID=enterprise,
        )

    def load_members(url: str, org_id: str | None) -> None:
        put(
            group_schema,
            (
                group_row(r, enterprise, org_id)
                for r in records(api, f"{url}/members/idp-groups")
            ),
        )
        for endpoint, source in (
            ("users", "direct"),
            ("idp-users", "idp"),
            ("service-users", "service_user"),
        ):
            put(
                member_schema,
                (
                    member
                    for r in records(api, f"{url}/members/{endpoint}")
                    for member in memberships(r, enterprise, org_id, source)
                ),
            )

    load(
        neo4j_session,
        DevinEnterpriseSchema(),
        [{"id": enterprise}],
        lastupdated=update_tag,
    )
    put(
        role_schema,
        (
            {
                "id": role_key(enterprise, r),
                "role_id": r["role_id"],
                "role_type": r["role_type"],
                "role_name": r["role_name"],
                "is_default": r.get("is_default"),
            }
            for r in records(api, f"{base}/roles")
        ),
    )
    load_members(base, None)

    connections_url = f"{base}/git-providers/connections"
    for page in get_pages(api, connections_url):
        put(
            connection_schema,
            (
                {
                    "id": key(enterprise, identifier(r["git_connection_id"])),
                    "git_connection_id": r["git_connection_id"],
                    "host": r["host"],
                    "git_provider_type": r["git_provider_type"],
                    "name": r["name"],
                }
                for r in page
            ),
        )
        for row in page:
            connection = row["git_connection_id"]
            put(
                repo_schema,
                (
                    repository(r, enterprise, connection)
                    for r in records(
                        api, f"{connections_url}/{key(connection)}/repositories"
                    )
                ),
            )

    organizations_url = f"{base}/organizations"
    for page in get_pages(api, organizations_url):
        put(
            org_schema,
            (
                {
                    "id": scope_key(enterprise, identifier(r["org_id"])),
                    "org_id": r["org_id"],
                    "name": r["name"],
                }
                for r in page
            ),
        )
        for row in page:
            org_id = row["org_id"]
            org_url = f"{organizations_url}/{key(org_id)}"
            load_members(org_url, org_id)
            put(
                grant_schema,
                (
                    repository_grant(r, enterprise, org_id)
                    for r in records(api, f"{org_url}/git-providers/permissions")
                ),
            )

    params = {"UPDATE_TAG": update_tag, "ENTERPRISE_ID": enterprise}
    for schema in (
        grant_schema,
        member_schema,
        group_schema,
        repo_schema,
        org_schema,
        connection_schema,
        role_schema,
    ):
        GraphJob.from_node_schema(schema, params).run(neo4j_session)
