"""
Classic personal access tokens on GitHub Enterprise Server, from collector snapshots.

GitHub Enterprise Server lists classic tokens only through the site administrator
endpoint ``GET /admin/tokens``, which GitHub Apps can't call. The customer runs the
GitHub Enterprise Server collector from https://github.com/subimagesec/collectors
with a site administrator token, and Cartography reads the snapshots it publishes.
"""

import logging
import re
from datetime import datetime
from typing import Any
from urllib.parse import SplitResult
from urllib.parse import urlsplit

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import load_matchlinks
from cartography.config import Config
from cartography.graph.job import GraphJob
from cartography.intel.common.object_store import filter_report_refs
from cartography.intel.common.object_store import read_json_report
from cartography.intel.common.object_store import ReportReader
from cartography.intel.common.report_reader_builder import (
    build_report_reader_for_source,
)
from cartography.intel.common.report_source import parse_report_source
from cartography.intel.github.util import parse_github_timestamp
from cartography.models.github.personal_access_tokens import (
    GitHubClassicPersonalAccessTokenSchema,
)
from cartography.models.github.personal_access_tokens import (
    GitHubOrganizationAuthorizedCredentialMatchLink,
)
from cartography.util import timeit

logger = logging.getLogger(__name__)

PROVIDER = "github_enterprise_server"
SUPPORTED_SCHEMA_MAJOR_VERSION = "1"
_SCHEMA_VERSION = re.compile(r"(\d+)\.\d+")


class SnapshotError(ValueError):
    """A token snapshot source that Cartography refuses to ingest."""


def _server_url(org_url: str) -> str:
    return org_url.rsplit("/", 1)[0]


def _collected_at(snapshot: dict[str, Any]) -> datetime:
    value = snapshot.get("collected_at")
    if not isinstance(value, str):
        raise ValueError("collected_at is missing")
    collected_at = datetime.fromisoformat(value)
    if collected_at.tzinfo is None:
        raise ValueError("collected_at has no UTC offset")
    return collected_at


def _is_github_cloud(server_url: str) -> bool:
    # GitHub.com and GHE.com organizations get classic tokens from SAML credential
    # authorizations, under the same node IDs, so a snapshot must never touch them.
    host = (urlsplit(server_url).hostname or "").lower()
    return host == "github.com" or host.endswith(".ghe.com")


def _url_parts(url: Any) -> SplitResult | None:
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        _ = parts.port
    except ValueError:
        return None
    return parts


def _is_server_origin(url: Any) -> bool:
    parts = _url_parts(url)
    if parts is None:
        return False
    return (
        parts.scheme in ("http", "https")
        and bool(parts.hostname)
        and "@" not in parts.netloc
        and parts.path in ("", "/")
        and not parts.query
        and not parts.fragment
        and not _is_github_cloud(url)
    )


def _is_profile_url(url: Any, server_url: str, login: str) -> bool:
    # Members are matched by exact profile URL, so it must be the owner's own
    # profile, /LOGIN on the snapshot's instance.
    parts = _url_parts(url)
    if parts is None:
        return False
    return (
        f"{parts.scheme}://{parts.netloc}" == server_url
        and "/" not in login
        and parts.path.lower() == f"/{login}".lower()
        and not parts.query
        and not parts.fragment
    )


def _is_timestamp_or_null(value: Any) -> bool:
    return value is None or isinstance(value, str) and bool(value)


def _malformed_token(token: Any, server_url: str) -> bool:
    if (
        not isinstance(token, dict)
        or not {
            "id",
            "note",
            "scopes",
            "created_at",
            "expires_at",
            "owner",
        }
        <= token.keys()
    ):
        return True
    token_id = token["id"]
    owner = token["owner"]
    return (
        not isinstance(token_id, int)
        or isinstance(token_id, bool)
        or token_id < 1
        or not (token["note"] is None or isinstance(token["note"], str))
        or not _is_timestamp_or_null(token["created_at"])
        or not _is_timestamp_or_null(token["expires_at"])
        or not isinstance(token["scopes"], list)
        or not all(isinstance(scope, str) for scope in token["scopes"])
        or not (
            owner is None
            or isinstance(owner, dict)
            and isinstance(owner.get("login"), str)
            and bool(owner["login"])
            and _is_profile_url(owner.get("html_url"), server_url, owner["login"])
        )
    )


def validate_snapshot(snapshot: Any, source_uri: str) -> dict[str, Any]:
    # A snapshot lists every classic token on its instance, so a partial or
    # unknown document must never reach the graph: its absences would be
    # cleaned up as revoked tokens.
    if not isinstance(snapshot, dict) or snapshot.get("provider") != PROVIDER:
        raise SnapshotError(
            f"{source_uri} is not a GitHub Enterprise Server collector snapshot."
        )
    schema_version = snapshot.get("schema_version")
    version = (
        _SCHEMA_VERSION.fullmatch(schema_version)
        if isinstance(schema_version, str)
        else None
    )
    if version is None:
        raise SnapshotError(f"{source_uri} has a malformed schema version.")
    if version.group(1) != SUPPORTED_SCHEMA_MAJOR_VERSION:
        raise SnapshotError(
            f"{source_uri} uses unsupported snapshot schema version {schema_version}."
        )
    if snapshot.get("status") != "complete":
        raise SnapshotError(f"{source_uri} is not a complete snapshot.")
    tokens = snapshot.get("personal_access_tokens")
    server_url = snapshot.get("server_url")
    server = server_url.rstrip("/") if isinstance(server_url, str) else ""
    collector = snapshot.get("collector")
    if (
        not _is_server_origin(server_url)
        or not isinstance(collector, dict)
        or not all(
            isinstance(collector.get(key), str) and collector[key]
            for key in ("name", "version")
        )
        or not isinstance(snapshot.get("snapshot_id"), str)
        or not snapshot["snapshot_id"]
        or not isinstance(tokens, list)
        or any(_malformed_token(token, server) for token in tokens)
    ):
        raise SnapshotError(f"{source_uri} has missing or malformed fields.")
    if len({token["id"] for token in tokens}) != len(tokens):
        raise SnapshotError(f"{source_uri} lists a token more than once.")
    try:
        _collected_at(snapshot)
        for token in tokens:
            parse_github_timestamp(token.get("created_at"))
            parse_github_timestamp(token.get("expires_at"))
    except (TypeError, ValueError):
        raise SnapshotError(f"{source_uri} has a malformed timestamp.") from None
    return snapshot


@timeit
def get(reader: ReportReader) -> dict[str, dict[str, Any]]:
    """
    Return the newest complete snapshot for each GitHub Enterprise Server instance
    in the source, keyed by the instance URL.

    Every JSON object under the source must be a valid snapshot. One unreadable
    object stops the sync, because it could be the newest snapshot of an instance
    and ingesting an older one would restore revoked tokens.
    """
    refs = filter_report_refs(reader.list_reports(), suffix=".json")
    if not refs:
        raise SnapshotError(
            f"No GitHub Enterprise Server token snapshots found in {reader.source_uri}."
        )
    newest: dict[str, dict[str, Any]] = {}
    for ref in refs:
        snapshot = validate_snapshot(read_json_report(reader, ref), ref.uri)
        server_url = snapshot["server_url"].rstrip("/")
        current = newest.get(server_url)
        if current is None or (_collected_at(snapshot), snapshot["snapshot_id"]) > (
            _collected_at(current),
            current["snapshot_id"],
        ):
            newest[server_url] = snapshot
    return newest


def read(source: str, config: Config) -> dict[str, dict[str, Any]]:
    with build_report_reader_for_source(
        parse_report_source(source), config=config
    ) as reader:
        return get(reader)


def transform(
    snapshot: dict[str, Any],
    org_members: dict[str, set[str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Return the snapshot's token nodes and their organization links.

    GitHub Enterprise Server has no SAML credential authorizations: an
    organization accepts the classic token of every member. So a token links to
    each synced organization that its owner belongs to. A token that no synced
    organization accepts is left out, as the SAML path never sees one.
    """
    server_url = snapshot["server_url"].rstrip("/")
    tokens: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    for raw in snapshot["personal_access_tokens"]:
        owner = raw["owner"] or {}
        owner_login = owner.get("login")
        owner_url = owner.get("html_url")
        token_id = f"{server_url}/classic-personal-access-tokens/{raw['id']}"
        token_links = [
            {"id": token_id, "org_url": org_url}
            for org_url, members in org_members.items()
            if owner_url in members
        ]
        if not token_links:
            continue
        links.extend(token_links)
        tokens.append(
            {
                "id": token_id,
                "token_kind": "classic",
                "token_id": raw["id"],
                "token_name": raw.get("note")
                or (f"{owner_login} (classic PAT)" if owner_login else None),
                "owner_login": owner_login,
                "owner_user_id": owner_url,
                "scopes": raw["scopes"],
                "created_at": parse_github_timestamp(raw.get("created_at")),
                "expires_at": parse_github_timestamp(raw.get("expires_at")),
            }
        )
    return tokens, links


def require_snapshot(snapshots: dict[str, dict[str, Any]], org_url: str) -> None:
    """
    Raise ``SnapshotError`` when ``org_url`` is on a GitHub Enterprise Server
    instance that has no snapshot.

    A synced instance without a snapshot would keep its old token links forever,
    so a source that misses one is a configuration error. Call it before the
    organization's writes, so the run stops before the graph changes.
    """
    server_url = _server_url(org_url)
    if server_url not in snapshots and not _is_github_cloud(server_url):
        raise SnapshotError(
            "The GitHub Enterprise Server token source has no snapshot for "
            f"{server_url}."
        )


@timeit
def sync(
    neo4j_session: neo4j.Session,
    snapshots: dict[str, dict[str, Any]],
    org_members: dict[str, set[str]],
    common_job_parameters: dict[str, Any],
) -> None:
    """
    Load each snapshot's classic tokens and link them to the organizations of
    its instance that this run synced.

    ``org_members`` maps each synced organization's URL to the profile URLs of
    its members. Tokens that left the snapshot lose their links here, and
    ``cleanup_orphaned_classic_personal_access_tokens`` deletes them.
    """
    update_tag = common_job_parameters["UPDATE_TAG"]
    for org_url in org_members:
        require_snapshot(snapshots, org_url)
    for server_url, snapshot in snapshots.items():
        orgs = {
            org_url: members
            for org_url, members in org_members.items()
            if _server_url(org_url) == server_url
        }
        if not orgs:
            logger.warning(
                "Skipping the token snapshot of %s: this run synced none of its "
                "organizations.",
                server_url,
            )
            continue
        tokens, links = transform(snapshot, orgs)
        logger.info(
            "Loading %d classic personal access tokens from the %s snapshot collected at %s.",
            len(tokens),
            server_url,
            snapshot["collected_at"],
        )
        load(
            neo4j_session,
            GitHubClassicPersonalAccessTokenSchema(),
            tokens,
            lastupdated=update_tag,
        )
        for org_url in orgs:
            load_matchlinks(
                neo4j_session,
                GitHubOrganizationAuthorizedCredentialMatchLink(),
                [link for link in links if link["org_url"] == org_url],
                lastupdated=update_tag,
                _sub_resource_label="GitHubOrganization",
                _sub_resource_id=org_url,
            )
            GraphJob.from_matchlink(
                GitHubOrganizationAuthorizedCredentialMatchLink(),
                "GitHubOrganization",
                org_url,
                update_tag,
            ).run(neo4j_session)
