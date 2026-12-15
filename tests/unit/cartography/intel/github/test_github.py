import json
import threading
import typing
from base64 import b64encode
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
from datetime import timedelta
from datetime import timezone as tz
from unittest.mock import ANY
from unittest.mock import Mock
from unittest.mock import patch

import pytest
from requests import Response
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import HTTPError

import cartography.intel.github.packages
from cartography.intel.github.actions import get_repo_secrets
from cartography.intel.github.external_identities import ExternalIdentitySnapshotError
from cartography.intel.github.repos import GitHubRepoSyncResult
from cartography.intel.github.util import _GRAPHQL_RATE_LIMIT_REMAINING_THRESHOLD
from cartography.intel.github.util import fetch_all
from cartography.intel.github.util import fetch_all_rest_api_pages
from cartography.intel.github.util import get_file_content
from cartography.intel.github.util import github_org_url
from cartography.intel.github.util import handle_rate_limit_sleep
from cartography.intel.github.util import handle_rest_rate_limit_sleep
from cartography.intel.github.util import is_github_dotcom_api_url
from cartography.intel.github.util import map_per_repo
from cartography.intel.github.util import parse_github_timestamp
from cartography.intel.github.util import sleep_with_jitter
from tests.data.github.rate_limit import RATE_LIMIT_RESPONSE_JSON


@pytest.fixture(autouse=True)
def deterministic_jitter():
    with patch("cartography.intel.github.util.random.random", return_value=0):
        yield


@pytest.fixture(autouse=True)
def posture_syncs():
    """Stub the organization posture syncs so ingestion tests never call GitHub."""
    with (
        patch(
            "cartography.intel.github.users.get_organization",
            side_effect=lambda token, api_url, org: (
                [],
                [],
                {"url": f"https://github.com/{org}", "login": org},
            ),
        ),
        patch("cartography.intel.github.organizations.sync") as organizations_sync,
        patch(
            "cartography.intel.github.app_installations.sync"
        ) as app_installations_sync,
        patch("cartography.intel.github.webhooks.sync") as webhooks_sync,
    ):
        yield {
            "organizations": organizations_sync,
            "app_installations": app_installations_sync,
            "webhooks": webhooks_sync,
        }


def test_start_github_ingestion_stops_before_writing_an_instance_without_a_snapshot() -> (
    None
):
    from cartography.intel.github import start_github_ingestion
    from cartography.intel.github.personal_access_token_snapshots import SnapshotError

    github_config = {
        "organization": [{"name": "acme", "url": "https://ghe.example.com/api/graphql"}]
    }
    config = Mock(
        github_config=b64encode(json.dumps(github_config).encode()).decode(),
        github_enterprise_server_token_source="gs://example-bucket/ghes/",
        update_tag=123,
    )
    with ExitStack() as stack:
        stack.enter_context(
            patch(
                "cartography.intel.github.personal_access_token_snapshots.read",
                return_value={"https://other.example.com": {}},
            )
        )
        stack.enter_context(
            patch("cartography.intel.github.make_credential", return_value="token")
        )
        stack.enter_context(
            patch(
                "cartography.intel.github.users.get_organization",
                return_value=(
                    [],
                    [],
                    {"url": "https://ghe.example.com/acme", "login": "acme"},
                ),
            )
        )
        stack.enter_context(
            patch("cartography.intel.supply_chain.migrate_source_folder_urls")
        )
        organizations_sync = stack.enter_context(
            patch(
                "cartography.intel.github.organizations.sync",
                side_effect=AssertionError("wrote the organization"),
            )
        )

        with pytest.raises(SnapshotError, match="https://ghe.example.com"):
            start_github_ingestion(
                Mock(), config, skip_unscoped_cleanup=True, skip_ghcr=True
            )

    organizations_sync.assert_not_called()


@patch("cartography.intel.github.repos.cleanup_orphaned_github_branches")
@patch("cartography.intel.github.repos.cleanup_global_resources")
@patch(
    "cartography.intel.github.personal_access_tokens.cleanup_orphaned_classic_personal_access_tokens"
)
@patch("cartography.intel.github.users.cleanup")
@patch("cartography.intel.github.supply_chain.sync")
@patch(
    "cartography.intel.github.container_image_attestations.sync_container_image_attestations"
)
@patch("cartography.intel.github.container_image_tags.sync_container_image_tags")
@patch(
    "cartography.intel.github.container_images.sync_container_images",
    return_value=([], [], [], set()),
)
@patch(
    "cartography.intel.github.packages.sync_packages",
    return_value=cartography.intel.github.packages.ContainerPackagesFetchResult(
        packages=[],
        cleanup_safe=True,
    ),
)
@patch("cartography.intel.github.repos.get", return_value=[])
@patch("cartography.intel.github.commits.sync_github_commits")
@patch("cartography.intel.github._get_repos_from_graph", return_value=[])
@patch("cartography.intel.github.actions.sync", return_value=[])
@patch("cartography.intel.github.codeowners.sync")
@patch("cartography.intel.github.teams.sync_github_teams")
@patch("cartography.intel.github.dependabot_alerts.sync")
@patch("cartography.intel.github.personal_access_tokens.sync")
@patch("cartography.intel.github.repos.sync")
@patch("cartography.intel.github.external_identities.sync")
@patch("cartography.intel.github.users.sync")
@patch("cartography.intel.github.make_credential", side_effect=["token-1", "token-2"])
def test_start_github_ingestion_defers_global_cleanup_until_after_all_orgs(
    mock_make_credential: Mock,
    mock_users_sync: Mock,
    mock_external_identities_sync: Mock,
    mock_repos_sync: Mock,
    mock_personal_access_tokens_sync: Mock,
    mock_dependabot_alerts_sync: Mock,
    mock_teams_sync: Mock,
    mock_codeowners_sync: Mock,
    mock_actions_sync: Mock,
    mock_get_repos_from_graph: Mock,
    mock_sync_github_commits: Mock,
    mock_get_repos: Mock,
    mock_packages_sync: Mock,
    mock_container_images_sync: Mock,
    mock_container_tags_sync: Mock,
    mock_attestations_sync: Mock,
    mock_supply_chain_sync: Mock,
    mock_users_cleanup: Mock,
    mock_cleanup_orphaned_pats: Mock,
    mock_cleanup_global_resources: Mock,
    mock_cleanup_orphaned_branches: Mock,
    posture_syncs: dict[str, Mock],
) -> None:
    github_config = {
        "organization": [
            {"name": "org-1", "url": "https://api.github.com/graphql"},
            {"name": "org-2", "url": "https://api.github.com/graphql"},
        ],
    }
    config = Mock(
        github_config=b64encode(json.dumps(github_config).encode()).decode(),
        github_enterprise_server_token_source=None,
        update_tag=123,
        github_commit_lookback_days=7,
    )
    repo_sync_results = [
        GitHubRepoSyncResult(
            repos=[{"id": "https://github.com/org-1/repo"}],
            manifests=[{"id": "https://github.com/org-1/repo#/package.json"}],
            manifests_cleanup_safe=True,
            repos_complete=True,
        ),
        GitHubRepoSyncResult(
            repos=[{"id": "https://github.com/org-2/repo"}],
            manifests=[{"id": "https://github.com/org-2/repo#/package.json"}],
            manifests_cleanup_safe=False,
            repos_complete=True,
        ),
    ]
    github_users_by_org = [
        [{"login": "owner-1", "url": "https://github.com/owner-1"}],
        [{"login": "owner-2", "url": "https://github.com/owner-2"}],
    ]
    github_teams_by_org = [
        [
            {
                "org_login": "org-1",
                "name": "team-1",
                "url": "https://github.com/orgs/org-1/teams/team-1",
            },
        ],
        [
            {
                "org_login": "org-2",
                "name": "team-2",
                "url": "https://github.com/orgs/org-2/teams/team-2",
            },
        ],
    ]
    mock_users_sync.side_effect = github_users_by_org
    mock_repos_sync.side_effect = repo_sync_results
    mock_teams_sync.side_effect = github_teams_by_org

    from cartography.intel.github import start_github_ingestion

    neo4j_session = Mock()
    start_github_ingestion(neo4j_session, config)

    assert mock_external_identities_sync.call_count == 2
    assert mock_users_sync.call_count == 2
    assert mock_repos_sync.call_count == 2
    assert mock_personal_access_tokens_sync.call_count == 2
    assert posture_syncs["organizations"].call_count == 2
    assert posture_syncs["app_installations"].call_count == 2
    assert posture_syncs["webhooks"].call_count == 2
    assert mock_dependabot_alerts_sync.call_count == 2
    assert mock_codeowners_sync.call_count == 2
    assert mock_codeowners_sync.call_args_list[0].args[-2:] == (
        repo_sync_results[0].repos,
        repo_sync_results[0].manifests,
    )
    assert (
        mock_codeowners_sync.call_args_list[0].kwargs[
            "dependency_manifests_cleanup_safe"
        ]
        is True
    )
    first_codeowners_kwargs = mock_codeowners_sync.call_args_list[0].kwargs
    assert first_codeowners_kwargs["github_users"] == github_users_by_org[0]
    assert first_codeowners_kwargs["github_teams"] == github_teams_by_org[0]
    assert mock_codeowners_sync.call_args_list[1].args[-2:] == (
        repo_sync_results[1].repos,
        repo_sync_results[1].manifests,
    )
    assert (
        mock_codeowners_sync.call_args_list[1].kwargs[
            "dependency_manifests_cleanup_safe"
        ]
        is False
    )
    second_codeowners_kwargs = mock_codeowners_sync.call_args_list[1].kwargs
    assert second_codeowners_kwargs["github_users"] == github_users_by_org[1]
    assert second_codeowners_kwargs["github_teams"] == github_teams_by_org[1]
    mock_users_cleanup.assert_called_once_with(neo4j_session, {"UPDATE_TAG": 123})
    mock_cleanup_orphaned_pats.assert_called_once_with(
        neo4j_session, {"UPDATE_TAG": 123}
    )
    mock_cleanup_global_resources.assert_called_once_with(
        neo4j_session,
        {"UPDATE_TAG": 123},
    )
    mock_cleanup_orphaned_branches.assert_called_once_with(
        neo4j_session,
        {"UPDATE_TAG": 123},
    )
    assert mock_supply_chain_sync.call_count == 0


@patch("cartography.intel.github.cleanup_unscoped_github_resources")
@patch("cartography.intel.github.supply_chain.sync")
@patch(
    "cartography.intel.github.container_image_attestations.sync_container_image_attestations"
)
@patch("cartography.intel.github.container_image_tags.sync_container_image_tags")
@patch(
    "cartography.intel.github.container_images.sync_container_images",
    return_value=([], [], [], set()),
)
@patch(
    "cartography.intel.github.packages.sync_packages",
    return_value=cartography.intel.github.packages.ContainerPackagesFetchResult(
        packages=[],
        cleanup_safe=True,
    ),
)
@patch("cartography.intel.github.repos.get", return_value=[])
@patch("cartography.intel.github.commits.sync_github_commits")
@patch("cartography.intel.github._get_repos_from_graph", return_value=[])
@patch("cartography.intel.github.actions.sync", return_value=[])
@patch("cartography.intel.github.codeowners.sync")
@patch("cartography.intel.github.teams.sync_github_teams")
@patch("cartography.intel.github.dependabot_alerts.sync")
@patch("cartography.intel.github.personal_access_tokens.sync")
@patch("cartography.intel.github.repos.sync")
@patch("cartography.intel.github.external_identities.sync")
@patch("cartography.intel.github.users.sync")
@patch("cartography.intel.github.make_credential", return_value="token-1")
def test_start_github_ingestion_can_skip_unscoped_cleanup(
    mock_make_credential: Mock,
    mock_users_sync: Mock,
    mock_external_identities_sync: Mock,
    mock_repos_sync: Mock,
    mock_personal_access_tokens_sync: Mock,
    mock_dependabot_alerts_sync: Mock,
    mock_teams_sync: Mock,
    mock_codeowners_sync: Mock,
    mock_actions_sync: Mock,
    mock_get_repos_from_graph: Mock,
    mock_sync_github_commits: Mock,
    mock_get_repos: Mock,
    mock_packages_sync: Mock,
    mock_container_images_sync: Mock,
    mock_container_tags_sync: Mock,
    mock_attestations_sync: Mock,
    mock_supply_chain_sync: Mock,
    mock_cleanup_unscoped_github_resources: Mock,
) -> None:
    github_config = {
        "organization": [
            {"name": "org-1", "url": "https://api.github.com/graphql"},
        ],
    }
    config = Mock(
        github_config=b64encode(json.dumps(github_config).encode()).decode(),
        github_enterprise_server_token_source=None,
        update_tag=123,
        github_commit_lookback_days=7,
    )
    repo_sync_result = GitHubRepoSyncResult(
        repos=[{"id": "https://github.com/org-1/repo"}],
        manifests=[{"id": "https://github.com/org-1/repo#/package.json"}],
        manifests_cleanup_safe=True,
        repos_complete=True,
    )
    mock_repos_sync.return_value = repo_sync_result
    github_users = [{"login": "owner-1", "url": "https://github.com/owner-1"}]
    github_teams = [
        {
            "org_login": "org-1",
            "name": "team-1",
            "url": "https://github.com/orgs/org-1/teams/team-1",
        },
    ]
    mock_users_sync.return_value = github_users
    mock_teams_sync.return_value = github_teams

    from cartography.intel.github import start_github_ingestion

    neo4j_session = Mock()
    start_github_ingestion(
        neo4j_session, config, skip_unscoped_cleanup=True, skip_ghcr=True
    )

    mock_make_credential.assert_called_once_with(github_config["organization"][0])
    mock_packages_sync.assert_not_called()
    mock_container_images_sync.assert_not_called()
    mock_container_tags_sync.assert_not_called()
    mock_attestations_sync.assert_not_called()
    mock_external_identities_sync.assert_called_once_with(
        neo4j_session,
        {"UPDATE_TAG": config.update_tag},
        "token-1",
        "https://api.github.com/graphql",
        "org-1",
    )
    mock_users_sync.assert_called_once()
    mock_repos_sync.assert_called_once()
    mock_personal_access_tokens_sync.assert_called_once()
    mock_dependabot_alerts_sync.assert_called_once()
    mock_codeowners_sync.assert_called_once()
    assert mock_codeowners_sync.call_args.args[-2:] == (
        repo_sync_result.repos,
        repo_sync_result.manifests,
    )
    assert (
        mock_codeowners_sync.call_args.kwargs["dependency_manifests_cleanup_safe"]
        is True
    )
    assert mock_codeowners_sync.call_args.kwargs["github_users"] == github_users
    assert mock_codeowners_sync.call_args.kwargs["github_teams"] == github_teams
    mock_cleanup_unscoped_github_resources.assert_not_called()
    assert mock_supply_chain_sync.call_count == 0


def test_start_github_ingestion_keys_org_resources_by_the_servers_org_url(
    posture_syncs: dict[str, Mock],
) -> None:
    proxy_url = "https://proxy.example.com/ghe/api/graphql"
    server_org_url = "https://ghe.example.com/acme"
    github_config = {"organization": [{"name": "acme", "url": proxy_url}]}
    config = Mock(
        github_config=b64encode(json.dumps(github_config).encode()).decode(),
        github_enterprise_server_token_source="gs://example-bucket/ghes/",
        update_tag=123,
        github_commit_lookback_days=7,
    )
    token_snapshots: dict[str, dict[str, list]] = {
        "https://ghe.example.com": {"personal_access_tokens": []}
    }
    with ExitStack() as stack:
        org_scoped_syncs = {
            name: stack.enter_context(patch(f"cartography.intel.github.{name}"))
            for name in (
                "personal_access_tokens.sync",
                "dependabot_alerts.sync",
                "codeowners.sync",
                "actions.sync",
                "commits.sync_github_commits",
            )
        }
        org_scoped_syncs["actions.sync"].return_value = []
        stack.enter_context(
            patch(
                "cartography.intel.github.personal_access_token_snapshots.read",
                return_value=token_snapshots,
            )
        )
        token_snapshot_sync = stack.enter_context(
            patch("cartography.intel.github.personal_access_token_snapshots.sync")
        )
        get_repos_from_graph = stack.enter_context(
            patch("cartography.intel.github._get_repos_from_graph", return_value=[])
        )
        for target, kwargs in (
            ("make_credential", {"return_value": "token"}),
            (
                "users.get_organization",
                {"return_value": ([], [], {"url": server_org_url, "login": "acme"})},
            ),
            (
                "users.sync",
                {
                    "return_value": [
                        {
                            "url": "https://ghe.example.com/member",
                            "MEMBER_OF": server_org_url,
                        },
                        {
                            "url": "https://ghe.example.com/enterprise-owner",
                            "UNAFFILIATED": server_org_url,
                        },
                    ]
                },
            ),
            ("external_identities.sync", {}),
            (
                "repos.sync",
                {
                    "return_value": GitHubRepoSyncResult(
                        repos=[],
                        manifests=[],
                        manifests_cleanup_safe=True,
                        repos_complete=True,
                    )
                },
            ),
            ("teams.sync_github_teams", {}),
            ("repos.get", {"return_value": []}),
        ):
            stack.enter_context(patch(f"cartography.intel.github.{target}", **kwargs))
        from cartography.intel.github import start_github_ingestion

        start_github_ingestion(
            Mock(), config, skip_unscoped_cleanup=True, skip_ghcr=True
        )

    get_repos_from_graph.assert_called_once_with(ANY, server_org_url)
    token_snapshot_sync.assert_called_once_with(
        ANY,
        token_snapshots,
        {server_org_url: {"https://ghe.example.com/member"}},
        {"UPDATE_TAG": 123},
    )
    org_scoped_syncs["app_installations.sync"] = posture_syncs["app_installations"]
    org_scoped_syncs["webhooks.sync"] = posture_syncs["webhooks"]
    for name, sync in org_scoped_syncs.items():
        assert sync.call_args.kwargs["org_url"] == server_org_url, name


@patch("cartography.intel.github.repos.cleanup_orphaned_github_branches")
@patch("cartography.intel.github.repos.cleanup_global_resources")
@patch(
    "cartography.intel.github.personal_access_tokens.cleanup_orphaned_classic_personal_access_tokens"
)
@patch("cartography.intel.github.users.cleanup")
@patch("cartography.intel.github.make_credential")
def test_start_github_ingestion_skips_global_cleanup_when_no_orgs_configured(
    mock_make_credential: Mock,
    mock_users_cleanup: Mock,
    mock_cleanup_orphaned_pats: Mock,
    mock_cleanup_global_resources: Mock,
    mock_cleanup_orphaned_branches: Mock,
) -> None:
    github_config: dict[str, list[dict[str, str]]] = {"organization": []}
    config = Mock(
        github_config=b64encode(json.dumps(github_config).encode()).decode(),
        github_enterprise_server_token_source=None,
        update_tag=123,
        github_commit_lookback_days=7,
    )

    from cartography.intel.github import start_github_ingestion

    neo4j_session = Mock()
    start_github_ingestion(neo4j_session, config)

    mock_make_credential.assert_not_called()
    mock_users_cleanup.assert_not_called()
    mock_cleanup_orphaned_pats.assert_not_called()
    mock_cleanup_global_resources.assert_not_called()
    mock_cleanup_orphaned_branches.assert_not_called()


@patch("cartography.intel.github.repos.cleanup_orphaned_github_branches")
@patch("cartography.intel.github.repos.cleanup_global_resources")
@patch(
    "cartography.intel.github.personal_access_tokens.cleanup_orphaned_classic_personal_access_tokens"
)
@patch("cartography.intel.github.users.cleanup")
def test_cleanup_unscoped_github_resources(
    mock_users_cleanup: Mock,
    mock_cleanup_orphaned_pats: Mock,
    mock_cleanup_global_resources: Mock,
    mock_cleanup_orphaned_branches: Mock,
) -> None:
    from cartography.intel.github import cleanup_unscoped_github_resources

    neo4j_session = Mock()
    common_job_parameters = {"UPDATE_TAG": 123}

    cleanup_unscoped_github_resources(neo4j_session, common_job_parameters)

    mock_users_cleanup.assert_called_once_with(neo4j_session, common_job_parameters)
    mock_cleanup_orphaned_pats.assert_called_once_with(
        neo4j_session, common_job_parameters
    )
    mock_cleanup_global_resources.assert_called_once_with(
        neo4j_session,
        common_job_parameters,
    )
    mock_cleanup_orphaned_branches.assert_called_once_with(
        neo4j_session,
        common_job_parameters,
    )


@pytest.mark.parametrize(
    ("api_url", "organization", "expected"),
    [
        (
            "https://api.github.com/graphql",
            "simpsoncorp",
            "https://github.com/simpsoncorp",
        ),
        (
            "https://api.github.com",
            "simpsoncorp",
            "https://github.com/simpsoncorp",
        ),
        (
            "https://github.example.com/api/graphql",
            "simpsoncorp",
            "https://github.example.com/simpsoncorp",
        ),
        (
            "https://github.example.com/api/v3",
            "simpsoncorp",
            "https://github.example.com/simpsoncorp",
        ),
        (
            "https://github.example.com/graphql/",
            "simpsoncorp",
            "https://github.example.com/simpsoncorp",
        ),
    ],
)
@typing.no_type_check
def test_github_org_url(api_url: str, organization: str, expected: str) -> None:
    assert github_org_url(api_url, organization) == expected


@pytest.mark.parametrize(
    ("api_url", "expected"),
    [
        ("https://api.github.com/graphql", True),
        ("https://api.github.com", True),
        ("https://github.example.com/api/graphql", False),
        ("https://github.example.com/api/v3", False),
    ],
)
@typing.no_type_check
def test_is_github_dotcom_api_url(api_url: str, expected: bool) -> None:
    assert is_github_dotcom_api_url(api_url) is expected


def _github_response(status_code: int, payload: dict[str, typing.Any]) -> Response:
    response = Response()
    response.status_code = status_code
    response._content = json.dumps(payload).encode()
    return response


@pytest.mark.parametrize(
    "response, expected_exception, expected_message",
    [
        pytest.param(
            _github_response(500, {"message": "Server Error"}),
            HTTPError,
            "500 Server Error",
            id="http-500",
        ),
        pytest.param(
            _github_response(200, {"errors": [{"message": "Something went wrong"}]}),
            ValueError,
            "Something went wrong",
            id="graphql-errors-without-data",
        ),
        pytest.param(
            _github_response(
                200, {"data": None, "errors": [{"message": "Something went wrong"}]}
            ),
            ValueError,
            "Something went wrong",
            id="graphql-errors-with-null-data",
        ),
    ],
)
@typing.no_type_check
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.requests.post")
def test_fetch_all_raises_after_every_attempt_fails(
    mock_post, mock_sleep, mock_gate, response, expected_exception, expected_message
):
    # Arrange
    mock_post.return_value = response

    # Act and assert
    with pytest.raises(expected_exception, match=expected_message):
        fetch_all(
            "test-token",
            "https://api.github.com/graphql",
            "example-org",
            "query",
            "repositories",
            retries=3,
        )
    assert mock_post.call_count == 3


@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
def test_fetch_all_reduces_count_on_502(
    mock_fetch_page: Mock,
    mock_handle_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    response_502 = Response()
    response_502.status_code = 502
    success_response = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [],
                    "edges": [],
                    "pageInfo": {"endCursor": None, "hasNextPage": False},
                },
                "url": "url",
                "login": "org",
            },
        }
    }
    mock_fetch_page.side_effect = [
        HTTPError("bad gateway", response=response_502),
        success_response,
    ]
    fetch_all("token", "api_url", "org", "query", "repositories", count=50)
    assert mock_fetch_page.call_count == 2
    assert mock_fetch_page.call_args_list[0][1]["count"] == 50
    assert mock_fetch_page.call_args_list[1][1]["count"] == 25


@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
def test_fetch_all_retries_connection_errors(
    mock_fetch_page: Mock,
    mock_handle_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    response = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [],
                    "edges": [],
                    "pageInfo": {"endCursor": None, "hasNextPage": False},
                },
                "url": "url",
                "login": "org",
            },
        }
    }
    mock_fetch_page.side_effect = [
        RequestsConnectionError("connection reset by peer"),
        response,
    ]

    fetch_all("token", "api_url", "org", "query", "repositories", retries=3)

    assert mock_fetch_page.call_count == 2
    mock_sleep.assert_called_once_with(2)


@pytest.mark.parametrize(
    "failed_page, expected_sleep_seconds",
    [
        pytest.param(
            {"errors": [{"message": "Something went wrong"}]},
            2,
            id="query-failed",
        ),
        pytest.param(
            {
                "errors": [
                    {"type": "RATE_LIMITED", "message": "API rate limit exceeded"}
                ]
            },
            60,
            id="rate-limited",
        ),
    ],
)
@typing.no_type_check
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.requests.post")
def test_fetch_all_retries_a_later_page_that_returns_no_data(
    mock_post, mock_sleep, mock_gate, failed_page, expected_sleep_seconds
):
    # Arrange
    first_page = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [{"name": "repo-1"}],
                    "edges": [],
                    "pageInfo": {"endCursor": "cursor-1", "hasNextPage": True},
                },
                "url": "https://github.com/example-org",
                "login": "example-org",
            },
        }
    }
    second_page = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [{"name": "repo-2"}],
                    "edges": [],
                    "pageInfo": {"endCursor": "cursor-2", "hasNextPage": False},
                },
                "url": "https://github.com/example-org",
                "login": "example-org",
            },
        }
    }
    mock_post.side_effect = [
        _github_response(200, first_page),
        _github_response(200, failed_page),
        _github_response(200, second_page),
    ]

    # Act
    data, _ = fetch_all(
        "test-token",
        "https://api.github.com/graphql",
        "example-org",
        "query",
        "repositories",
    )

    # Assert
    assert data.nodes == [{"name": "repo-1"}, {"name": "repo-2"}]
    retried_request = mock_post.call_args_list[2]
    assert json.loads(retried_request.kwargs["json"]["variables"])["cursor"] == (
        "cursor-1"
    )
    mock_sleep.assert_called_once_with(expected_sleep_seconds)


@pytest.mark.parametrize(
    "extensions",
    [
        pytest.param(
            {"saml_failure": False, "ip_allow_list_failure": True},
            id="ip-allow-list",
        ),
        pytest.param(
            {"saml_failure": True, "ip_allow_list_failure": False},
            id="saml-sso",
        ),
    ],
)
@typing.no_type_check
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.requests.post")
def test_fetch_all_does_not_warn_about_fields_other_organizations_restrict(
    mock_post, mock_gate, caplog, extensions
):
    # Arrange
    access_policy_error = {
        "type": "FORBIDDEN",
        "path": ["organization", "repositories", "nodes", 0, "parent"],
        "extensions": extensions,
        "message": "The `upstream-org` organization restricts access to this resource.",
    }
    timeout_error = {
        "path": ["organization", "repositories", "nodes", 1, "object"],
        "message": "timedout",
    }
    mock_post.return_value = _github_response(
        200,
        {
            "data": {
                "organization": {
                    "repositories": {
                        "nodes": [{"name": "fork", "parent": None}, {"name": "repo"}],
                        "edges": [],
                        "pageInfo": {"endCursor": None, "hasNextPage": False},
                    },
                    "url": "https://github.com/example-org",
                    "login": "example-org",
                },
            },
            "errors": [access_policy_error, timeout_error],
        },
    )

    # Act
    with caplog.at_level("WARNING", logger="cartography.intel.github.util"):
        fetch_all(
            "test-token",
            "https://api.github.com/graphql",
            "example-org",
            "query",
            "repositories",
        )

    # Assert
    (warning,) = caplog.records
    assert "timedout" in warning.getMessage()
    assert "upstream-org" not in warning.getMessage()


@typing.no_type_check
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
def test_fetch_all_honors_retry_after_for_403(
    mock_fetch_page: Mock,
    mock_handle_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    response_403 = Response()
    response_403.status_code = 403
    response_403.headers["retry-after"] = "65"
    response_403._content = b'{"message":"You have exceeded a secondary rate limit."}'
    success_response = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [],
                    "edges": [],
                    "pageInfo": {"endCursor": None, "hasNextPage": False},
                },
                "url": "url",
                "login": "org",
            },
        }
    }
    mock_fetch_page.side_effect = [
        HTTPError("forbidden", response=response_403),
        success_response,
    ]

    fetch_all("token", "api_url", "org", "query", "repositories", retries=3)

    assert mock_fetch_page.call_count == 2
    mock_sleep.assert_called_once_with(65)


@typing.no_type_check
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
@patch("cartography.intel.github.util.datetime")
def test_fetch_all_waits_for_rate_limit_reset_on_403(
    mock_datetime: Mock,
    mock_fetch_page: Mock,
    mock_handle_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    mock_datetime.fromtimestamp = datetime.fromtimestamp
    now = datetime(
        year=2040,
        month=1,
        day=1,
        hour=19,
        minute=0,
        second=0,
        tzinfo=tz.utc,
    )
    mock_datetime.now = Mock(return_value=now)
    response_403 = Response()
    response_403.status_code = 403
    response_403.headers["x-ratelimit-remaining"] = "0"
    response_403.headers["x-ratelimit-reset"] = str(
        int((now + timedelta(minutes=2)).timestamp()),
    )
    response_403._content = b'{"message":"API rate limit exceeded"}'
    success_response = {
        "data": {
            "organization": {
                "repositories": {
                    "nodes": [],
                    "edges": [],
                    "pageInfo": {"endCursor": None, "hasNextPage": False},
                },
                "url": "url",
                "login": "org",
            },
        }
    }
    mock_fetch_page.side_effect = [
        HTTPError("forbidden", response=response_403),
        success_response,
    ]

    fetch_all("token", "api_url", "org", "query", "repositories", retries=3)

    mock_sleep.assert_called_once_with(timedelta(minutes=3).seconds)


@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rest_rate_limit_sleep")
@patch("cartography.intel.github.util.requests.get")
def test_fetch_all_rest_api_pages_retries_connection_errors(
    mock_requests_get: Mock,
    mock_handle_rest_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    success_response = Mock(
        json=Mock(return_value={"items": [{"id": 1}]}),
        headers={},
    )
    success_response.raise_for_status = Mock()
    mock_requests_get.side_effect = [
        RequestsConnectionError("connection aborted"),
        success_response,
    ]

    result = fetch_all_rest_api_pages(
        "token", "https://api.github.com", "/endpoint", "items"
    )

    assert result == [{"id": 1}]
    assert mock_requests_get.call_count == 2
    assert mock_handle_rest_rate_limit_sleep.call_count == 2
    mock_sleep.assert_called_once_with(2)


@pytest.mark.parametrize(
    ("base_url", "next_link", "expected_second_request"),
    [
        (
            "https://api.github.com",
            "https://api.github.com/organizations/1/repos?page=2",
            "https://api.github.com/organizations/1/repos?page=2",
        ),
        (
            "https://ghe.example.com/api/v3",
            "https://ghe.example.com/api/v3/organizations/1/repos?page=2",
            "https://ghe.example.com/api/v3/organizations/1/repos?page=2",
        ),
        (
            "https://proxy.example.com/ghe/api/v3",
            "https://ghe.example.com/api/v3/organizations/1/repos?page=2",
            "https://proxy.example.com/ghe/api/v3/organizations/1/repos?page=2",
        ),
    ],
    ids=["github.com", "enterprise", "enterprise behind a proxy"],
)
@patch("cartography.intel.github.util.handle_rest_rate_limit_sleep")
@patch("cartography.intel.github.util.requests.get")
def test_fetch_all_rest_api_pages_follows_next_page_through_the_configured_base(
    mock_requests_get,
    mock_handle_rest_rate_limit_sleep,
    base_url,
    next_link,
    expected_second_request,
):
    first_page = Mock(
        json=Mock(return_value={"items": [{"id": 1}]}),
        headers={"Link": f'<{next_link}>; rel="next", <{next_link}>; rel="last"'},
    )
    second_page = Mock(json=Mock(return_value={"items": [{"id": 2}]}), headers={})
    mock_requests_get.side_effect = [first_page, second_page]

    result = fetch_all_rest_api_pages("token", base_url, "/orgs/acme/repos", "items")

    assert result == [{"id": 1}, {"id": 2}]
    assert mock_requests_get.call_args_list[1].args[0] == expected_second_request


def _server_error() -> Mock:
    response = Mock(status_code=500, headers={})
    response.raise_for_status = Mock(side_effect=HTTPError(response=response))
    return response


@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rest_rate_limit_sleep")
@patch("cartography.intel.github.util.requests.get", return_value=_server_error())
def test_get_repo_secrets_skips_ghes_without_actions(
    mock_requests_get: Mock,
    mock_handle_rest_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    secrets = get_repo_secrets(
        "token", "https://ghe.example.com/api/graphql", "org", "repo"
    )

    assert secrets is None
    assert mock_requests_get.call_count == 1


@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.handle_rest_rate_limit_sleep")
@patch("cartography.intel.github.util.requests.get", return_value=_server_error())
def test_get_repo_secrets_retries_github_dotcom_server_errors(
    mock_requests_get: Mock,
    mock_handle_rest_rate_limit_sleep: Mock,
    mock_sleep: Mock,
) -> None:
    with pytest.raises(HTTPError):
        get_repo_secrets("token", "https://api.github.com/graphql", "org", "repo")

    assert mock_requests_get.call_count == 5


def _contents_response(body: typing.Any) -> Response:
    response = Response()
    response.status_code = 200
    response._content = json.dumps(body).encode()
    return response


@pytest.mark.parametrize(  # type: ignore[misc]
    "body, expected",
    [
        (
            {
                "type": "file",
                "encoding": "base64",
                "content": b64encode(b"FROM alpine\n").decode(),
            },
            "FROM alpine\n",
        ),
        ([{"type": "file", "name": "Dockerfile", "path": "app/Dockerfile"}], None),
    ],
    ids=["file", "directory"],
)
@patch("cartography.intel.github.util.requests.get")
def test_get_file_content_returns_none_for_a_directory(
    mock_requests_get: Mock,
    body: typing.Any,
    expected: str | None,
) -> None:
    mock_requests_get.return_value = _contents_response(body)

    assert get_file_content("token", "org", "repo", "app") == expected


@pytest.mark.parametrize(
    "api_url,rate_url",
    [
        ("https://api.github.com/graphql", "https://api.github.com/rate_limit"),
        (
            "https://github.example.com/api/graphql",
            "https://github.example.com/api/v3/rate_limit",
        ),
    ],
)
@typing.no_type_check
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.datetime")
@patch("cartography.intel.github.util.requests.get")
def test_handle_rate_limit_sleep(
    mock_requests_get: Mock,
    mock_datetime: Mock,
    mock_sleep: Mock,
    api_url,
    rate_url,
) -> None:
    """
    Ensure we sleep to avoid the rate limit
    """
    # Arrange
    mock_datetime.fromtimestamp = datetime.fromtimestamp
    now = datetime(
        year=2040,
        month=1,
        day=1,
        hour=19,
        minute=0,
        second=0,
        tzinfo=tz.utc,
    )
    mock_datetime.now = Mock(return_value=now)
    reset = (now + timedelta(minutes=47)).timestamp()
    # sleep for one extra minute for safety
    expected_sleep_seconds = timedelta(minutes=48).seconds

    # above threshold
    resp_0 = deepcopy(RATE_LIMIT_RESPONSE_JSON)
    resp_0["resources"]["graphql"]["remaining"] = (
        _GRAPHQL_RATE_LIMIT_REMAINING_THRESHOLD + 1
    )
    resp_0["resources"]["graphql"]["reset"] = reset

    # below threshold
    resp_1 = deepcopy(RATE_LIMIT_RESPONSE_JSON)
    resp_1["resources"]["graphql"]["remaining"] = (
        _GRAPHQL_RATE_LIMIT_REMAINING_THRESHOLD - 1
    )
    resp_1["resources"]["graphql"]["reset"] = reset

    mock_requests_get.side_effect = [
        Mock(json=Mock(return_value=resp_0)),
        Mock(json=Mock(return_value=resp_1)),
    ]

    # Act
    handle_rate_limit_sleep("my-token", api_url)
    # Assert
    mock_datetime.now.assert_not_called()
    mock_sleep.assert_not_called()

    # reset mocks
    mock_datetime.reset_mock()
    mock_sleep.reset_mock()

    # Act
    handle_rate_limit_sleep("my-token", api_url)
    # Assert
    mock_datetime.now.assert_called_once_with(tz.utc)
    mock_sleep.assert_called_once_with(expected_sleep_seconds)
    mock_requests_get.assert_called_with(
        rate_url, headers={"Authorization": "Bearer my-token"}, timeout=(60, 60)
    )


def _not_found() -> Response:
    response = Response()
    response.status_code = 404
    response._content = b'{"message": "Not Found"}'
    return response


@patch("cartography.intel.github.util._RATE_LIMITING_OFF", new_callable=set)
@patch("cartography.intel.github.util.requests.get", return_value=_not_found())
def test_a_server_with_rate_limiting_off_is_asked_once(mock_requests_get, _off):
    handle_rate_limit_sleep("my-token", "https://ghe.example.com/api/graphql")
    handle_rest_rate_limit_sleep("my-token", "https://ghe.example.com/api/v3")
    handle_rest_rate_limit_sleep("my-token", "https://ghe.example.com/api/v3")

    assert mock_requests_get.call_count == 1


@pytest.mark.parametrize(
    "check_rate_limit,url,rate_limiting_off",
    [
        (handle_rate_limit_sleep, "https://ghe.example.com/api/graphql", True),
        (handle_rest_rate_limit_sleep, "https://ghe.example.com/api/v3", True),
        (handle_rate_limit_sleep, "https://api.github.com/graphql", False),
        (handle_rest_rate_limit_sleep, "https://api.github.com", False),
    ],
    ids=["ghes-graphql", "ghes-rest", "github-com-graphql", "github-com-rest"],
)
@patch("cartography.intel.github.util._RATE_LIMITING_OFF", new_callable=set)
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.requests.get", return_value=_not_found())
def test_rate_limit_404_means_rate_limiting_is_off_only_on_ghes(
    mock_requests_get, mock_sleep, _off, check_rate_limit, url, rate_limiting_off
):
    if rate_limiting_off:
        check_rate_limit("my-token", url)
        mock_sleep.assert_not_called()
    else:
        with pytest.raises(HTTPError):
            check_rate_limit("my-token", url)


def test_per_repo_fetches_stay_serial_on_a_rate_limited_server():
    """
    GitHub asks clients not to send concurrent requests, and overlapping them only
    reaches the secondary rate limit sooner.
    """
    fetch_threads = map_per_repo(
        lambda _repo: threading.current_thread(),
        ["repo-a", "repo-b", "repo-c"],
        "https://api.github.com/graphql",
    )

    assert set(fetch_threads) == {threading.current_thread()}


@patch(
    "cartography.intel.github.util._RATE_LIMITING_OFF",
    new={"https://ghe.example.com/api/v3"},
)
def test_a_failed_per_repo_fetch_drops_the_fetches_not_yet_started():
    # Arrange
    repos = list(range(50))
    started = []
    hold = threading.Event()

    def fetch(repo: int) -> int:
        started.append(repo)
        if repo == 0:
            raise ValueError("refused")
        hold.wait(timeout=0.2)
        return repo

    # Act
    with pytest.raises(ValueError, match="refused"):
        map_per_repo(fetch, repos, "https://ghe.example.com/api/graphql")

    # Assert
    assert len(started) < len(repos)


@pytest.mark.parametrize("status", [401, 403, 404])
@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.time.sleep")
@patch("cartography.intel.github.util.requests.post")
def test_fetch_all_does_not_retry_permanent_http_errors(
    mock_post, mock_sleep, mock_gate, status
):
    # Arrange
    response = Response()
    response.status_code = status
    response._content = b'{"message": "Access denied"}'
    mock_post.return_value = response

    # Act and assert
    with pytest.raises(HTTPError):
        fetch_all(
            "test-token",
            "https://api.github.com/graphql",
            "example-org",
            "query",
            "repositories",
        )
    mock_post.assert_called_once()
    mock_sleep.assert_not_called()


def test_identity_failure_does_not_stop_later_resources_or_organizations() -> None:
    # Arrange
    from cartography.intel.github import start_github_ingestion

    config = Mock(
        github_config=b64encode(
            json.dumps(
                {
                    "organization": [
                        {
                            "name": name,
                            "url": "https://api.github.com/graphql",
                            "token": "test-token",
                        }
                        for name in ("org-1", "org-2")
                    ]
                }
            ).encode()
        ).decode(),
        github_enterprise_server_token_source=None,
        update_tag=123,
        github_commit_lookback_days=7,
    )
    identity_failure: Exception
    for identity_failure in (
        HTTPError("unavailable"),
        ExternalIdentitySnapshotError("incomplete"),
    ):
        with ExitStack() as stack:
            later_stages = {}
            for name in (
                "users.sync",
                "repos.sync",
                "personal_access_tokens.sync",
                "dependabot_alerts.sync",
                "teams.sync_github_teams",
                "codeowners.sync",
                "actions.sync",
                "commits.sync_github_commits",
                "repos.get",
                "_get_repos_from_graph",
                "packages.sync_packages",
                "cleanup_unscoped_github_resources",
            ):
                later_stages[name] = stack.enter_context(
                    patch(f"cartography.intel.github.{name}", return_value=[])
                )
            later_stages["repos.sync"].return_value = GitHubRepoSyncResult(
                [], [], True, True
            )
            later_stages["packages.sync_packages"].return_value = (
                cartography.intel.github.packages.ContainerPackagesFetchResult(
                    [], False
                )
            )
            fetch = stack.enter_context(
                patch(
                    "cartography.intel.github.external_identities.get_external_identities",
                    side_effect=identity_failure,
                )
            )
            stack.enter_context(
                patch(
                    "cartography.intel.github.make_credential",
                    return_value="test-token",
                )
            )

            # Act
            start_github_ingestion(Mock(), config)

            # Assert
            assert [c.args[-1] for c in fetch.call_args_list] == ["org-1", "org-2"]
            for name in (
                "repos.sync",
                "personal_access_tokens.sync",
                "dependabot_alerts.sync",
                "teams.sync_github_teams",
                "actions.sync",
            ):
                assert [c.args[4] for c in later_stages[name].call_args_list] == [
                    "org-1",
                    "org-2",
                ]
            assert later_stages["codeowners.sync"].call_count == 2
            assert later_stages["commits.sync_github_commits"].call_count == 2


@pytest.mark.parametrize("delay", [0, 2, 60, 2880])
@patch("cartography.intel.github.util.random.random", return_value=0.5)
@patch("cartography.intel.github.util.time.sleep")
def test_retry_jitter_never_shortens_provider_wait(mock_sleep, mock_random, delay):
    # Act
    sleep_with_jitter(delay)

    # Assert
    if delay == 0:
        mock_sleep.assert_not_called()
    else:
        mock_sleep.assert_called_once_with(delay * 1.125)


@pytest.mark.parametrize(
    "value",
    ["2024-01-02T03:04:05Z", "2024-01-02T03:04:05z", "2024-01-01T20:04:05.000-07:00"],
)
def test_parse_github_timestamp_accepts_rfc3339(value):
    # Act
    parsed = parse_github_timestamp(value)

    # Assert - every form GitHub sends resolves to the same aware instant.
    assert parsed == datetime(2024, 1, 2, 3, 4, 5, tzinfo=tz.utc)


def test_parse_github_timestamp_missing_is_none_but_malformed_raises():
    # Act and assert - absence is unknown; a format change must not look like absence.
    assert parse_github_timestamp(None) is None
    assert parse_github_timestamp("") is None
    with pytest.raises(ValueError):
        parse_github_timestamp("yesterday")
    with pytest.raises(ValueError):
        parse_github_timestamp("2024-01-02T03:04:05")  # no UTC offset
    with pytest.raises(TypeError):
        parse_github_timestamp(0)


@pytest.mark.parametrize("cleanup_safe", [True, False], ids=["listed", "refused"])
@patch(
    "cartography.intel.github.container_image_attestations.sync_container_image_attestations"
)
@patch("cartography.intel.github.container_image_tags.sync_container_image_tags")
@patch(
    "cartography.intel.github.container_images.sync_container_images",
    return_value=([{"digest": "sha256:1"}], [], [{"tag": "v1"}], {"sha256:2"}),
)
@patch("cartography.intel.github.packages.sync_packages")
@typing.no_type_check
def test_sync_ghcr_gates_images_tags_and_attestations_on_the_package_list(
    mock_packages_sync: Mock,
    mock_container_images_sync: Mock,
    mock_container_tags_sync: Mock,
    mock_attestations_sync: Mock,
    cleanup_safe: bool,
) -> None:
    mock_packages_sync.return_value = (
        cartography.intel.github.packages.ContainerPackagesFetchResult(
            packages=[{"name": "api"}],
            cleanup_safe=cleanup_safe,
        )
    )
    from cartography.intel.github import sync_ghcr

    neo4j_session = Mock()
    listed = sync_ghcr(
        neo4j_session, "token-1", "https://api.github.com/graphql", "org-1", 123, {}
    )

    assert listed is cleanup_safe
    mock_packages_sync.assert_called_once_with(
        neo4j_session, "token-1", "https://api.github.com/graphql", "org-1", 123, {}
    )
    if not cleanup_safe:
        mock_container_images_sync.assert_not_called()
        mock_container_tags_sync.assert_not_called()
        mock_attestations_sync.assert_not_called()
        return
    assert mock_container_images_sync.call_args.args[4] == [{"name": "api"}]
    assert mock_container_tags_sync.call_args.args[2] == [{"tag": "v1"}]
    assert mock_attestations_sync.call_args.args[4] == [{"digest": "sha256:1"}]
    assert mock_attestations_sync.call_args.kwargs["additional_observed_digests"] == {
        "sha256:2"
    }
