import logging
from copy import deepcopy
from unittest.mock import Mock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.github.repos
import cartography.intel.github.util
from cartography.intel.github.repos import _build_branch_data
from cartography.intel.github.repos import _create_git_url_from_ssh_url
from cartography.intel.github.repos import _fetch_manifest_page
from cartography.intel.github.repos import _get_repo_dep_manifests
from cartography.intel.github.repos import _get_repo_rulesets_by_url
from cartography.intel.github.repos import _merge_repos_with_privileged_details
from cartography.intel.github.repos import _normalize_rest_ruleset
from cartography.intel.github.repos import _repos_need_privileged_details
from cartography.intel.github.repos import _transform_dependency_graph
from cartography.intel.github.repos import _transform_dependency_manifests
from cartography.intel.github.repos import _transform_python_requirements
from cartography.intel.github.repos import _transform_rulesets
from cartography.intel.github.repos import DependencyGraphForbiddenError
from cartography.intel.github.repos import enrich_dependencies_with_lockfile_versions
from cartography.intel.github.repos import reconcile_dependency_version_conflicts
from cartography.intel.github.repos import transform
from cartography.intel.github.repos import UserAffiliationAndRepoPermission
from tests.data.github.repos import DEP_MANIFESTS_BY_URL
from tests.data.github.repos import DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS
from tests.data.github.repos import GET_REPOS
from tests.data.github.rulesets import RULESET_PRODUCTION

TEST_UPDATE_TAG = 123456789

_DEFAULT_REPO_URL = "https://github.com/test-org/test-repo"


def _make_dep(
    dep_id,
    name,
    *,
    ecosystem="npm",
    repo_url=_DEFAULT_REPO_URL,
    manifest_path="/package.json",
    version=None,
    pkg_type=None,
    purl=None,
    normalized_id=None,
    source="dependency_graph",
    version_confidence="range",
):
    """Build a transformed-dependency dict for the lockfile/reconcile tests."""
    return {
        "id": dep_id,
        "name": name,
        "original_name": name,
        "ecosystem": ecosystem,
        "repo_url": repo_url,
        "manifest_path": manifest_path,
        "manifest_repo_relative_path": manifest_path.lstrip("/"),
        "version": version,
        "type": pkg_type,
        "purl": purl,
        "normalized_id": normalized_id,
        "source": source,
        "version_confidence": version_confidence,
    }


REST_RULESET_PRODUCTION = {
    "id": 5351760,
    "node_id": "RRS_lACkVXNlcs4AXenizgBRqVA",
    "name": "production-ruleset",
    "target": "branch",
    "source_type": "Organization",
    "source": "simpsoncorp",
    "enforcement": "active",
    "created_at": "2025-05-07T21:04:33Z",
    "updated_at": "2025-05-07T21:04:33Z",
    "conditions": {
        "ref_name": {
            "include": ["~DEFAULT_BRANCH"],
            "exclude": [],
        },
        "repository_name": {
            "include": ["important-*"],
            "exclude": ["important-archive"],
            "protected": False,
        },
        "repository_id": {
            "repository_ids": [123456789],
        },
        "repository_property": {
            "include": [
                {
                    "name": "visibility",
                    "property_values": ["private"],
                    "source": "custom",
                },
            ],
            "exclude": [],
        },
        "organization_property": {
            "include": [
                {
                    "name": "environment",
                    "property_values": ["prod"],
                },
            ],
            "exclude": [
                {
                    "name": "lifecycle",
                    "property_values": ["deprecated"],
                },
            ],
        },
    },
    "rules": [
        {
            "type": "deletion",
        },
        {
            "type": "pull_request",
            "parameters": {
                "required_approving_review_count": 2,
                "dismiss_stale_reviews_on_push": True,
                "require_code_owner_review": True,
            },
        },
        {
            "type": "required_status_checks",
            "parameters": {
                "required_status_checks": [
                    {"context": "ci/tests"},
                ],
            },
        },
    ],
}


def test_transform_dependency_manifests_converts_to_expected_format():
    """
    Test that the manifest transformation function correctly processes GitHub API data
    into the format expected for loading manifest nodes into the database.
    """
    # Arrange
    repo_url = "https://github.com/test-org/test-repo"
    output_list = []

    # Act
    _transform_dependency_manifests(
        DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS, repo_url, output_list
    )

    # Assert: Check that 3 manifests were transformed
    assert len(output_list) == 3

    # Assert: Check that expected manifest IDs are present
    manifest_ids = {manifest["id"] for manifest in output_list}
    expected_ids = {
        "https://github.com/test-org/test-repo#/package.json",
        "https://github.com/test-org/test-repo#/requirements.txt",
        "https://github.com/test-org/test-repo#/pom.xml",
    }
    assert manifest_ids == expected_ids

    # Assert: Check that a specific manifest has expected properties
    package_json_manifest = next(
        manifest for manifest in output_list if manifest["filename"] == "package.json"
    )
    assert (
        package_json_manifest["id"]
        == "https://github.com/test-org/test-repo#/package.json"
    )
    assert package_json_manifest["blob_path"] == "/package.json"
    assert package_json_manifest["filename"] == "package.json"
    assert package_json_manifest["dependencies_count"] == 2  # react and lodash
    assert package_json_manifest["repo_url"] == repo_url

    # Assert: Check requirements.txt manifest
    requirements_manifest = next(
        manifest
        for manifest in output_list
        if manifest["filename"] == "requirements.txt"
    )
    assert requirements_manifest["dependencies_count"] == 1  # Django
    assert requirements_manifest["blob_path"] == "/requirements.txt"

    # Assert: Check pom.xml manifest
    pom_manifest = next(
        manifest for manifest in output_list if manifest["filename"] == "pom.xml"
    )
    assert pom_manifest["dependencies_count"] == 1  # spring-core
    assert pom_manifest["blob_path"] == "/pom.xml"


def test_transform_dependency_manifests_uses_filename_for_repo_relative_path():
    # Arrange
    repo_url = "https://github.com/test-org/test-repo"
    dependency_manifests = {
        "nodes": [
            {
                "blobPath": "/test-org/test-repo/blob/release/2026/services/api/go.mod",
                "filename": "services/api/go.mod",
                "dependencies": {"nodes": []},
            },
        ],
    }
    output_list = []

    # Act
    _transform_dependency_manifests(dependency_manifests, repo_url, output_list)

    # Assert
    assert output_list == [
        {
            "id": (
                "https://github.com/test-org/test-repo"
                "#/test-org/test-repo/blob/release/2026/services/api/go.mod"
            ),
            "blob_path": "/test-org/test-repo/blob/release/2026/services/api/go.mod",
            "repo_relative_path": "services/api/go.mod",
            "filename": "go.mod",
            "dependencies_count": 0,
            "repo_url": repo_url,
        },
    ]


def test_transform_dependency_converts_to_expected_format():
    """
    Test that the dependency transformation function correctly processes GitHub API data
    into the format expected for loading into the database.
    """
    # Arrange
    repo_url = "https://github.com/test-org/test-repo"
    output_list = []

    # Act
    _transform_dependency_graph(
        DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS, repo_url, output_list
    )

    # Assert: Check that 4 dependencies were transformed
    assert len(output_list) == 4

    # Assert: Check that expected dependency IDs are present (now using raw requirements)
    dependency_ids = {dep["id"] for dep in output_list}
    expected_ids = {
        "react|18.2.0",
        "lodash",
        "django|= 4.2.0",
        "org.springframework:spring-core|5.3.21",
    }
    assert dependency_ids == expected_ids

    # Assert: Check that a specific dependency has expected properties
    react_dep = next(dep for dep in output_list if dep["original_name"] == "react")
    assert react_dep["id"] == "react|18.2.0"
    assert react_dep["name"] == "react"
    assert react_dep["requirements"] == "18.2.0"
    assert react_dep["ecosystem"] == "npm"
    assert react_dep["package_manager"] == "NPM"
    assert react_dep["manifest_path"] == "/package.json"
    assert react_dep["repo_url"] == repo_url
    assert react_dep["manifest_file"] == "package.json"

    # Assert: An exact-version PURL yields populated ontology fields
    assert react_dep["version"] == "18.2.0"
    assert react_dep["type"] == "npm"
    assert react_dep["purl"] == "pkg:npm/react@18.2.0"
    assert react_dep["normalized_id"] == "npm|react|18.2.0"
    assert react_dep["source"] == "dependency_graph"
    assert react_dep["version_confidence"] == "exact"

    # Assert: A range-only dep (no PURL) intentionally leaves ontology fields null.
    # lodash has neither an exact version nor a requirements string -> "unknown".
    lodash_dep = next(dep for dep in output_list if dep["original_name"] == "lodash")
    assert lodash_dep["version"] is None
    assert lodash_dep["type"] is None
    assert lodash_dep["purl"] is None
    assert lodash_dep["normalized_id"] is None
    assert lodash_dep["source"] == "dependency_graph"
    assert lodash_dep["version_confidence"] == "unknown"


def test_transform_dependency_version_confidence_range():
    """
    A dependency with a requirements range but no exact-version PURL is tagged
    with version_confidence="range" and leaves the ontology fields null.
    """
    repo_url = "https://github.com/test-org/test-repo"
    output_list = []
    dependency_manifests = {
        "nodes": [
            {
                "blobPath": "/package.json",
                "filename": "package.json",
                "dependencies": {
                    "nodes": [
                        {
                            "packageName": "lodash",
                            "packageUrl": "",
                            "requirements": "^4.17.21",
                            "packageManager": "NPM",
                        },
                    ],
                },
            },
        ],
    }

    _transform_dependency_graph(dependency_manifests, repo_url, output_list)

    assert len(output_list) == 1
    lodash_dep = output_list[0]
    assert lodash_dep["version"] is None
    assert lodash_dep["normalized_id"] is None
    assert lodash_dep["source"] == "dependency_graph"
    assert lodash_dep["version_confidence"] == "range"


def test_transform_dependency_graph_logs_coverage_summary(caplog):
    """
    The dependency transform logs a structured coverage summary. The mixed batch
    has 4 deps, 3 with an exact version / normalized_id / purl (react, django,
    spring-core) and 1 without (lodash), i.e. 75% coverage.
    """
    repo_url = "https://github.com/test-org/test-repo"
    output_list = []

    with caplog.at_level(logging.INFO, logger="cartography.intel.github.repos"):
        _transform_dependency_graph(
            DEPENDENCY_GRAPH_WITH_MULTIPLE_ECOSYSTEMS, repo_url, output_list
        )

    assert "Found 4 dependencies" in caplog.text
    assert "3 exact (75%)" in caplog.text
    assert "3 normalized_id (75%)" in caplog.text
    assert "3 with purl" in caplog.text


def test_get_repo_dep_manifests_marks_manifest_fetch_failure_unsafe_for_cleanup(
    caplog,
):
    # Arrange
    manifest_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {
                            "endCursor": "manifest-cursor-1",
                            "hasNextPage": True,
                        },
                        "nodes": [
                            {
                                "blobPath": "/package.json",
                                "dependencies": {
                                    "pageInfo": {
                                        "endCursor": None,
                                        "hasNextPage": False,
                                    },
                                    "nodes": [],
                                },
                            },
                        ],
                    },
                },
            },
        },
    }

    with patch.object(
        cartography.intel.github.repos,
        "_fetch_manifest_page",
        side_effect=[manifest_page, None],
    ) as mock_fetch_manifest_page:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = _get_repo_dep_manifests(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
            )

    # Assert
    assert result == [
        {
            "blobPath": "/package.json",
            "dependencies": {"nodes": []},
        },
    ]
    assert cleanup_safe is False
    assert mock_fetch_manifest_page.call_count == 2
    assert "No data fetching manifest for repo test-repo" in caplog.text


def test_get_repo_dep_manifests_skips_first_page_null_manifest_node(caplog):
    # Arrange
    null_manifest_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {
                            "endCursor": "manifest-cursor-1",
                            "hasNextPage": False,
                        },
                        "nodes": [None],
                    },
                },
            },
        },
    }

    with patch.object(
        cartography.intel.github.repos,
        "_fetch_manifest_page",
        return_value=null_manifest_page,
    ) as mock_fetch_manifest_page:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = _get_repo_dep_manifests(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
            )

    # Assert
    assert result == []
    assert cleanup_safe is False
    mock_fetch_manifest_page.assert_called_once_with(
        "token",
        "https://api.github.com/graphql",
        "test-org",
        "test-repo",
        None,
    )
    assert "inaccessible/null dependency manifest node" in caplog.text
    assert "skipping manifest page" in caplog.text


def test_get_repo_dep_manifests_marks_dependency_fetch_failure_unsafe_for_cleanup(
    caplog,
):
    # Arrange
    dependency = {
        "packageName": "react",
        "packageUrl": "pkg:npm/react@18.2.0",
        "requirements": "18.2.0",
        "packageManager": "NPM",
    }
    manifest_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {
                            "endCursor": "manifest-cursor-1",
                            "hasNextPage": False,
                        },
                        "nodes": [
                            {
                                "blobPath": "/package.json",
                                "dependencies": {
                                    "pageInfo": {
                                        "endCursor": "dep-cursor-1",
                                        "hasNextPage": True,
                                    },
                                    "nodes": [dependency],
                                },
                            },
                        ],
                    },
                },
            },
        },
    }

    with patch.object(
        cartography.intel.github.repos,
        "_fetch_manifest_page",
        side_effect=[manifest_page, None],
    ) as mock_fetch_manifest_page:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = _get_repo_dep_manifests(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
            )

    # Assert
    assert result == [
        {
            "blobPath": "/package.json",
            "dependencies": {"nodes": [dependency]},
        },
    ]
    assert cleanup_safe is False
    assert mock_fetch_manifest_page.call_count == 2
    assert "Failed to fetch dependency page" in caplog.text
    assert "keeping 1 deps already fetched" in caplog.text


def test_get_repo_dep_manifests_keeps_existing_deps_when_dep_page_node_is_null(
    caplog,
):
    # Arrange
    dependency = {
        "packageName": "react",
        "packageUrl": "pkg:npm/react@18.2.0",
        "requirements": "18.2.0",
        "packageManager": "NPM",
    }
    manifest_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {
                            "endCursor": "manifest-cursor-1",
                            "hasNextPage": False,
                        },
                        "nodes": [
                            {
                                "blobPath": "/package.json",
                                "dependencies": {
                                    "pageInfo": {
                                        "endCursor": "dep-cursor-1",
                                        "hasNextPage": True,
                                    },
                                    "nodes": [dependency],
                                },
                            },
                        ],
                    },
                },
            },
        },
    }
    null_dep_node_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {
                            "endCursor": "manifest-cursor-1",
                            "hasNextPage": False,
                        },
                        "nodes": [None],
                    },
                },
            },
        },
    }

    with patch.object(
        cartography.intel.github.repos,
        "_fetch_manifest_page",
        side_effect=[manifest_page, null_dep_node_page],
    ) as mock_fetch_manifest_page:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = _get_repo_dep_manifests(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
            )

    # Assert
    assert result == [
        {
            "blobPath": "/package.json",
            "dependencies": {"nodes": [dependency]},
        },
    ]
    assert cleanup_safe is False
    assert mock_fetch_manifest_page.call_count == 2
    assert "null dependency manifest node on dependency page" in caplog.text
    assert "keeping 1 deps already fetched" in caplog.text


def test_get_dep_manifests_for_repos_marks_request_exception_unsafe_for_cleanup(
    caplog,
):
    # Arrange
    repos = [{"name": "test-repo", "url": "https://github.com/test-org/test-repo"}]
    with patch.object(
        cartography.intel.github.repos,
        "_get_repo_dep_manifests",
        side_effect=cartography.intel.github.repos.requests.exceptions.ConnectionError,
    ) as mock_get_repo_dep_manifests:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = (
                cartography.intel.github.repos._get_dep_manifests_for_repos(
                    repos,
                    "test-org",
                    "https://api.github.com/graphql",
                    "token",
                )
            )

    # Assert
    assert result == {}
    assert cleanup_safe is False
    mock_get_repo_dep_manifests.assert_called_once_with(
        "token",
        "https://api.github.com/graphql",
        "test-org",
        "test-repo",
    )
    assert "Skipped dependency manifests for 1 of 1 repos" in caplog.text


def test_fetch_manifest_page_retries_resolver_timeout_without_paying_backoff(caplog):
    """
    The first request for a manifest position primes GitHub's lazily-computed
    dependency graph and the retry hits a warm result, so the first retry must not
    sleep. Across a large org that first sleep is the bulk of the retry overhead.
    """
    # Arrange
    timeout_page = {
        "data": {"organization": {"repository": {"dependencyGraphManifests": None}}},
        "errors": [{"message": "timedout"}],
    }
    success_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {"endCursor": None, "hasNextPage": False},
                        "nodes": [],
                    },
                },
            },
        },
    }

    with (
        patch.object(
            cartography.intel.github.repos,
            "fetch_page",
            side_effect=[timeout_page, success_page],
        ),
        patch.object(cartography.intel.github.repos, "handle_rate_limit_sleep"),
        patch("cartography.intel.github.util.time.sleep") as mock_sleep,
    ):
        # Act
        resp = _fetch_manifest_page(
            "token",
            "https://api.github.com/graphql",
            "test-org",
            "test-repo",
            None,
        )

    # Assert
    assert resp == success_page
    mock_sleep.assert_not_called()


def test_fetch_manifest_page_does_not_retry_forbidden():
    # Arrange
    forbidden_page = {
        "data": {"organization": {"repository": {"dependencyGraphManifests": None}}},
        "errors": [
            {
                "type": "FORBIDDEN",
                "message": "Although you appear to have the correct authorization "
                "credentials, the `test-org` organization has an IP allow list enabled.",
            },
        ],
    }

    with (
        patch.object(
            cartography.intel.github.repos,
            "fetch_page",
            return_value=forbidden_page,
        ) as mock_fetch_page,
        patch.object(cartography.intel.github.repos, "handle_rate_limit_sleep"),
        patch("cartography.intel.github.util.time.sleep") as mock_sleep,
    ):
        # Act + Assert
        with pytest.raises(DependencyGraphForbiddenError, match="IP allow list"):
            _fetch_manifest_page(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
                None,
            )

    mock_fetch_page.assert_called_once()
    mock_sleep.assert_not_called()


def test_get_repo_dep_manifests_marks_errors_on_usable_page_unsafe_for_cleanup(
    caplog,
):
    """
    GitHub can refuse or time out a nested field while still returning a usable
    page, which yields a manifest whose dependencies are silently missing. Keep the
    partial data but never let cleanup delete what we could not read.
    """
    # Arrange
    partial_page = {
        "data": {
            "organization": {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {"endCursor": None, "hasNextPage": False},
                        "nodes": [
                            {
                                "blobPath": "/package.json",
                                "dependencies": {
                                    "pageInfo": {
                                        "endCursor": None,
                                        "hasNextPage": False,
                                    },
                                    "nodes": [],
                                },
                            },
                        ],
                    },
                },
            },
        },
        "errors": [
            {
                "type": "FORBIDDEN",
                "message": "Resource not accessible by integration",
                "path": ["organization", "repository", "dependencyGraphManifests"],
            },
        ],
    }

    with patch.object(
        cartography.intel.github.repos,
        "_fetch_manifest_page",
        return_value=partial_page,
    ):
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = _get_repo_dep_manifests(
                "token",
                "https://api.github.com/graphql",
                "test-org",
                "test-repo",
            )

    # Assert: the partial manifest is kept, but cleanup must not run.
    assert result == [{"blobPath": "/package.json", "dependencies": {"nodes": []}}]
    assert cleanup_safe is False
    assert "the page may be incomplete" in caplog.text


def test_get_dep_manifests_for_repos_keeps_going_after_repo_scoped_forbidden(caplog):
    """
    The dependency graph is enabled per repository and token permissions can differ
    per repo, so one refusal must not cost the following repos their dependencies.
    """
    # Arrange
    manifests = [{"blobPath": "/package.json", "dependencies": {"nodes": []}}]
    repos = [
        {"name": "repo-a", "url": "https://github.com/test-org/repo-a"},
        {"name": "repo-b", "url": "https://github.com/test-org/repo-b"},
        {"name": "repo-c", "url": "https://github.com/test-org/repo-c"},
    ]
    with patch.object(
        cartography.intel.github.repos,
        "_get_repo_dep_manifests",
        side_effect=[
            (manifests, True),
            DependencyGraphForbiddenError("Resource not accessible by integration"),
            (manifests, True),
        ],
    ) as mock_get_repo_dep_manifests:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = (
                cartography.intel.github.repos._get_dep_manifests_for_repos(
                    repos,
                    "test-org",
                    "https://api.github.com/graphql",
                    "token",
                )
            )

    # Assert
    assert mock_get_repo_dep_manifests.call_count == 3
    assert result == {
        "https://github.com/test-org/repo-a": {"nodes": manifests},
        "https://github.com/test-org/repo-c": {"nodes": manifests},
    }
    # We could not read repo-b, so its manifests must not be cleaned up.
    assert cleanup_safe is False
    assert (
        "refused the dependency graph for 1 of 3 repos in org test-org" in caplog.text
    )
    assert "not attempted" not in caplog.text


def test_get_dep_manifests_for_repos_stops_the_org_on_ip_allow_list_forbidden(caplog):
    """
    An org-wide IP allow list refuses every repo identically, so walking the rest of
    the batch only spends a GraphQL request per repo to be refused again.
    """
    # Arrange
    manifests = [{"blobPath": "/package.json", "dependencies": {"nodes": []}}]
    repos = [
        {"name": "repo-a", "url": "https://github.com/test-org/repo-a"},
        {"name": "repo-b", "url": "https://github.com/test-org/repo-b"},
        {"name": "repo-c", "url": "https://github.com/test-org/repo-c"},
    ]
    with patch.object(
        cartography.intel.github.repos,
        "_get_repo_dep_manifests",
        side_effect=[
            (manifests, True),
            DependencyGraphForbiddenError(
                "Although you appear to have the correct authorization credentials, "
                "the `test-org` organization has an IP allow list enabled, and "
                "203.0.113.1 is not permitted to access this resource.",
            ),
        ],
    ) as mock_get_repo_dep_manifests:
        # Act
        with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
            result, cleanup_safe = (
                cartography.intel.github.repos._get_dep_manifests_for_repos(
                    repos,
                    "test-org",
                    "https://api.github.com/graphql",
                    "token",
                )
            )

    # Assert
    assert mock_get_repo_dep_manifests.call_count == 2
    assert result == {"https://github.com/test-org/repo-a": {"nodes": manifests}}
    assert cleanup_safe is False
    assert "the remaining 1 of 3 repos in this batch were not attempted" in caplog.text
    assert "Skipped dependency manifests" not in caplog.text


@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
def test_collaborator_sync_skips_a_repo_github_no_longer_returns(
    mock_fetch_page,
    mock_handle_rate_limit_sleep,
    caplog,
):
    """
    A repo deleted after it is listed comes back as a null repository. The other
    repos keep their collaborators, and no repo is requested a second time.
    """
    # Arrange
    repos = [
        {
            "name": "repo-a",
            "url": "https://github.com/test-org/repo-a",
            "directCollaborators": {"totalCount": 1},
        },
        {
            "name": "repo-deleted",
            "url": "https://github.com/test-org/repo-deleted",
            "directCollaborators": {"totalCount": 1},
        },
        {
            "name": "repo-c",
            "url": "https://github.com/test-org/repo-c",
            "directCollaborators": {"totalCount": 1},
        },
    ]
    pages_by_repo = {
        "repo-a": {
            "data": {
                "organization": {
                    "url": "https://github.com/test-org",
                    "login": "test-org",
                    "repository": {
                        "name": "repo-a",
                        "collaborators": {
                            "edges": [{"permission": "ADMIN"}],
                            "nodes": [{"url": "https://github.com/alice"}],
                            "pageInfo": {"endCursor": None, "hasNextPage": False},
                        },
                    },
                },
            },
        },
        "repo-deleted": {
            "data": {
                "organization": {
                    "url": "https://github.com/test-org",
                    "login": "test-org",
                    "repository": None,
                },
            },
            "errors": [
                {
                    "type": "NOT_FOUND",
                    "path": ["organization", "repository"],
                    "message": "Could not resolve to a Repository with the name "
                    "'test-org/repo-deleted'.",
                },
            ],
        },
        "repo-c": {
            "data": {
                "organization": {
                    "url": "https://github.com/test-org",
                    "login": "test-org",
                    "repository": {
                        "name": "repo-c",
                        "collaborators": {
                            "edges": [{"permission": "WRITE"}],
                            "nodes": [{"url": "https://github.com/carol"}],
                            "pageInfo": {"endCursor": None, "hasNextPage": False},
                        },
                    },
                },
            },
        },
    }
    mock_fetch_page.side_effect = (
        lambda _token, _api_url, _org, _query, _cursor, **variables: pages_by_repo[
            variables["repo"]
        ]
    )

    # Act
    with caplog.at_level(logging.WARNING, logger="cartography.intel.github.repos"):
        collaborators = (
            cartography.intel.github.repos._get_repo_collaborators_for_multiple_repos(
                repos,
                "DIRECT",
                "test-org",
                "https://api.github.com/graphql",
                "token",
            )
        )

    # Assert
    assert collaborators == {
        "https://github.com/test-org/repo-a": [
            UserAffiliationAndRepoPermission(
                {"url": "https://github.com/alice"},
                "ADMIN",
                "DIRECT",
            ),
        ],
        "https://github.com/test-org/repo-c": [
            UserAffiliationAndRepoPermission(
                {"url": "https://github.com/carol"},
                "WRITE",
                "DIRECT",
            ),
        ],
    }
    assert mock_fetch_page.call_count == 3
    assert (
        "Could not resolve to a Repository with the name 'test-org/repo-deleted'."
        in caplog.text
    )


@patch("cartography.intel.github.util.handle_rate_limit_sleep")
@patch("cartography.intel.github.util.fetch_page")
def test_collaborator_sync_stops_at_an_error_that_is_not_a_missing_repo(
    mock_fetch_page,
    mock_handle_rate_limit_sleep,
):
    """
    Only a repo GitHub no longer returns is skipped. Any other failure could hit
    every repo, so the sync stops instead of sending a request for each of them.
    """
    # Arrange
    repos = [
        {
            "name": "repo-a",
            "url": "https://github.com/test-org/repo-a",
            "directCollaborators": {"totalCount": 1},
        },
        {
            "name": "repo-b",
            "url": "https://github.com/test-org/repo-b",
            "directCollaborators": {"totalCount": 1},
        },
    ]
    mock_fetch_page.side_effect = TypeError("unexpected response shape")

    # Act
    with pytest.raises(TypeError, match="unexpected response shape"):
        cartography.intel.github.repos._get_repo_collaborators_for_multiple_repos(
            repos,
            "DIRECT",
            "test-org",
            "https://api.github.com/graphql",
            "token",
        )

    # Assert
    assert mock_fetch_page.call_count == 1


def test_enrich_dependencies_with_lockfile_versions():
    """
    Range-only deps present in the repo lockfile are upgraded to exact versions
    (with a recovered normalized_id and lockfile provenance), while exact deps and
    range-only deps absent from the lockfile are left untouched.
    """
    dependencies = [
        # Exact pip dep: must be left untouched.
        _make_dep(
            "requests|2.31.0",
            "requests",
            ecosystem="pip",
            manifest_path="/requirements.txt",
            version="2.31.0",
            pkg_type="pypi",
            purl="pkg:pypi/requests@2.31.0",
            normalized_id="pypi|requests|2.31.0",
            version_confidence="exact",
        ),
        # Range-only pip dep present in uv.lock: must be upgraded.
        _make_dep(
            "django|>=4.0", "django", ecosystem="pip", manifest_path="/requirements.txt"
        ),
        # Range-only pip dep absent from uv.lock: must stay null.
        _make_dep(
            "flask|>=2.0", "flask", ecosystem="pip", manifest_path="/requirements.txt"
        ),
        # Range-only npm dep present in package-lock.json: must be upgraded.
        _make_dep("lodash|^4.0.0", "lodash"),
    ]

    uv_lock = '[[package]]\nname = "django"\nversion = "4.2.0"\n'
    npm_lock = '{"packages": {"node_modules/lodash": {"version": "4.17.21"}}}'

    def fake_get_file_content(token, owner, repo, path, base_url):
        return {"uv.lock": uv_lock, "package-lock.json": npm_lock}.get(path)

    with patch.object(
        cartography.intel.github.repos,
        "get_file_content",
        side_effect=fake_get_file_content,
    ):
        enrich_dependencies_with_lockfile_versions(
            dependencies, "fake-token", "https://api.github.com/graphql"
        )

    by_name = {dep["name"]: dep for dep in dependencies}

    # Exact dep untouched
    assert by_name["requests"]["source"] == "dependency_graph"
    assert by_name["requests"]["normalized_id"] == "pypi|requests|2.31.0"

    # Range dep present in uv.lock upgraded to exact
    assert by_name["django"]["version"] == "4.2.0"
    assert by_name["django"]["type"] == "pypi"
    assert by_name["django"]["normalized_id"] == "pypi|django|4.2.0"
    assert by_name["django"]["source"] == "lockfile"
    assert by_name["django"]["version_confidence"] == "exact"

    # Range dep absent from lockfile stays null
    assert by_name["flask"]["version"] is None
    assert by_name["flask"]["normalized_id"] is None
    assert by_name["flask"]["source"] == "dependency_graph"

    # Range npm dep present in package-lock.json upgraded to exact
    assert by_name["lodash"]["version"] == "4.17.21"
    assert by_name["lodash"]["normalized_id"] == "npm|lodash|4.17.21"
    assert by_name["lodash"]["source"] == "lockfile"


@pytest.mark.parametrize(
    "default_branch, blob_prefix",
    [
        ("release/v1", "/test-org/monorepo/blob/release/v1"),
        ("main", "/Test-Org/MonoRepo/blob/main"),
        ("main", "/test-org/monorepo/blob/release/v1"),
    ],
    ids=["slashed-default-branch", "owner-repo-casing", "slashed-other-ref"],
)
def test_enrich_dependencies_uses_colocated_lockfile(default_branch, blob_prefix):
    """
    In a monorepo each dependency is enriched only from the lockfile co-located
    with its own manifest. The root lockfile must not leak its version into a
    dependency declared under a subdirectory manifest. GitHub reports each
    manifest's `blobPath` as a web path whose owner, repo, and ref need not
    match the repo URL or default branch, so the lockfile is fetched next to
    the manifest's repo-relative `filename`.
    """
    repo = deepcopy(GET_REPOS[0])
    repo["url"] = "https://github.com/test-org/monorepo"
    repo["defaultBranchRef"] = {"name": default_branch, "id": "branch_ref_id=="}
    lodash = {"packageName": "lodash", "packageUrl": "pkg:npm/lodash"}
    repo["dependencyGraphManifests"] = {
        "nodes": [
            # Root project: lodash@^4.0.0 locked to 4.17.21 in package-lock.json.
            {
                "blobPath": f"{blob_prefix}/package.json",
                "filename": "package.json",
                "dependencies": {
                    "nodes": [
                        {**lodash, "requirements": "^4.0.0", "packageManager": "NPM"}
                    ]
                },
            },
            # Sub-project: lodash@^3.0.0 (distinct id, distinct node) locked to
            # 3.10.1 in services/api/package-lock.json.
            {
                "blobPath": f"{blob_prefix}/services/api/package.json",
                "filename": "services/api/package.json",
                "dependencies": {
                    "nodes": [
                        {**lodash, "requirements": "^3.0.0", "packageManager": "NPM"}
                    ]
                },
            },
        ]
    }
    dependencies = transform([repo], {}, {})["dependencies"]

    lockfiles = {
        "package-lock.json": '{"packages": {"node_modules/lodash": {"version": "4.17.21"}}}',
        "services/api/package-lock.json": '{"packages": {"node_modules/lodash": {"version": "3.10.1"}}}',
    }

    requested_paths = []

    def fake_get_file_content(token, owner, repo, path, base_url):
        requested_paths.append(path)
        return lockfiles.get(path)

    with patch.object(
        cartography.intel.github.repos,
        "get_file_content",
        side_effect=fake_get_file_content,
    ):
        enrich_dependencies_with_lockfile_versions(
            dependencies, "fake-token", "https://api.github.com/graphql"
        )

    # Each manifest's lockfile was fetched co-located, not just the repo root.
    assert set(requested_paths) == {
        "package-lock.json",
        "services/api/package-lock.json",
    }

    by_manifest = {dep["manifest_path"]: dep for dep in dependencies}
    root = by_manifest[f"{blob_prefix}/package.json"]
    assert root["version"] == "4.17.21"
    assert root["normalized_id"] == "npm|lodash|4.17.21"
    api = by_manifest[f"{blob_prefix}/services/api/package.json"]
    assert api["version"] == "3.10.1"
    assert api["normalized_id"] == "npm|lodash|3.10.1"


def test_enrich_declines_conflicting_versions_for_shared_id():
    """
    A Dependency node is keyed by name|requirements, so two manifests pinning the
    same `lodash|^4.0.0` to different exact versions would collide on one node.
    Enrichment must decline both rather than let one version win.
    """
    repo_url = "https://github.com/test-org/monorepo"
    shared_id = "lodash|^4.0.0"
    dependencies = [
        _make_dep(shared_id, "lodash", repo_url=repo_url),
        _make_dep(
            shared_id,
            "lodash",
            repo_url=repo_url,
            manifest_path="/services/api/package.json",
        ),
    ]

    lockfiles = {
        "package-lock.json": '{"packages": {"node_modules/lodash": {"version": "4.17.21"}}}',
        "services/api/package-lock.json": '{"packages": {"node_modules/lodash": {"version": "3.10.1"}}}',
    }

    def fake_get_file_content(token, owner, repo, path, base_url):
        return lockfiles.get(path)

    with patch.object(
        cartography.intel.github.repos,
        "get_file_content",
        side_effect=fake_get_file_content,
    ):
        enrich_dependencies_with_lockfile_versions(
            dependencies, "fake-token", "https://api.github.com/graphql"
        )

    # Both share one node id with conflicting locked versions, so neither is
    # enriched: the node is left without a (wrong) exact version.
    for dep in dependencies:
        assert dep["version"] is None
        assert dep["normalized_id"] is None
        assert dep["source"] == "dependency_graph"
        assert dep["version_confidence"] == "range"


def test_enrich_declines_when_lockfile_conflicts_with_existing_exact():
    """
    One manifest already resolves `lodash|^4.0.0` to an exact 4.17.21 from the
    dependency graph; another manifest with the same id resolves to 3.10.1 from
    its lockfile. They merge into one node, so the lockfile version must not be
    applied: the exact row already pins the node and the range row stays null.
    """
    repo_url = "https://github.com/test-org/monorepo"
    shared_id = "lodash|^4.0.0"
    dependencies = [
        # Already exact from the dependency graph (a different manifest).
        _make_dep(
            shared_id,
            "lodash",
            repo_url=repo_url,
            version="4.17.21",
            pkg_type="npm",
            purl="pkg:npm/lodash@4.17.21",
            normalized_id="npm|lodash|4.17.21",
            version_confidence="exact",
        ),
        # Range-only, same id, lockfile would pin a conflicting version.
        _make_dep(
            shared_id,
            "lodash",
            repo_url=repo_url,
            manifest_path="/services/api/package.json",
        ),
    ]

    npm_lock = '{"packages": {"node_modules/lodash": {"version": "3.10.1"}}}'

    def fake_get_file_content(token, owner, repo, path, base_url):
        return npm_lock if path == "services/api/package-lock.json" else None

    with patch.object(
        cartography.intel.github.repos,
        "get_file_content",
        side_effect=fake_get_file_content,
    ):
        enrich_dependencies_with_lockfile_versions(
            dependencies, "fake-token", "https://api.github.com/graphql"
        )

    by_manifest = {dep["manifest_path"]: dep for dep in dependencies}
    # Exact row untouched.
    assert by_manifest["/package.json"]["normalized_id"] == "npm|lodash|4.17.21"
    # Range row declined (would have conflicted with the exact row's version).
    assert by_manifest["/services/api/package.json"]["version"] is None
    assert by_manifest["/services/api/package.json"]["normalized_id"] is None
    assert by_manifest["/services/api/package.json"]["source"] == "dependency_graph"


def test_reconcile_dependency_version_conflicts_clears_conflicting_exact_versions():
    """
    Two manifests resolve the same `lodash|^4.0.0` to different exact versions
    straight from the dependency graph (no lockfile). They merge into one node,
    so both rows are cleared, while an unrelated, non-conflicting dependency is
    left untouched.
    """
    shared_id = "lodash|^4.0.0"
    dependencies = [
        _make_dep(
            shared_id,
            "lodash",
            version="4.17.21",
            pkg_type="npm",
            purl="pkg:npm/lodash@4.17.21",
            normalized_id="npm|lodash|4.17.21",
            version_confidence="exact",
        ),
        _make_dep(
            shared_id,
            "lodash",
            manifest_path="/services/api/package.json",
            version="3.10.1",
            pkg_type="npm",
            purl="pkg:npm/lodash@3.10.1",
            normalized_id="npm|lodash|3.10.1",
            version_confidence="exact",
        ),
        # Unrelated, single-version dep: must be left untouched.
        _make_dep(
            "react|18.2.0",
            "react",
            version="18.2.0",
            pkg_type="npm",
            purl="pkg:npm/react@18.2.0",
            normalized_id="npm|react|18.2.0",
            version_confidence="exact",
        ),
    ]

    reconcile_dependency_version_conflicts(dependencies)

    # Both conflicting rows are cleared so the shared node carries no version.
    for dep in dependencies[:2]:
        assert dep["version"] is None
        assert dep["type"] is None
        assert dep["purl"] is None
        assert dep["normalized_id"] is None
        assert dep["version_confidence"] == "unknown"

    # The unrelated dependency is preserved.
    assert dependencies[2]["normalized_id"] == "npm|react|18.2.0"
    assert dependencies[2]["version"] == "18.2.0"


def test_reconcile_dependency_version_conflicts_keeps_consistent_versions():
    """A shared id with the same exact version across manifests is not cleared."""
    shared_id = "lodash|^4.0.0"
    exact_lodash = dict(
        version="4.17.21",
        pkg_type="npm",
        purl="pkg:npm/lodash@4.17.21",
        normalized_id="npm|lodash|4.17.21",
        version_confidence="exact",
    )
    dependencies = [
        _make_dep(shared_id, "lodash", **exact_lodash),
        _make_dep(shared_id, "lodash", **exact_lodash),
    ]

    reconcile_dependency_version_conflicts(dependencies)

    for dep in dependencies:
        assert dep["normalized_id"] == "npm|lodash|4.17.21"
        assert dep["version"] == "4.17.21"


def test_transform_python_requirements_skips_flags_and_continuations():
    repo_url = "https://github.com/test-org/test-repo"
    output_list = []
    requirements_list = [
        "requests==2.31.0 \\",
        "    --hash=sha256:1111111111111111111111111111111111111111111111111111111111111111 \\",
        "    --hash=sha256:2222222222222222222222222222222222222222222222222222222222222222",
        "--extra-index-url https://example.com/simple",
        "-r base.txt",
        "boto3==1.34.0 \\",
        '    ; python_version >= "3.9"',
        "pytest==8.0.2",
    ]

    _transform_python_requirements(requirements_list, repo_url, output_list)

    deps_by_name = {dep["name"]: dep for dep in output_list}

    assert set(deps_by_name) == {"boto3", "pytest", "requests"}

    requests_dep = deps_by_name["requests"]
    assert requests_dep["version"] == "2.31.0"
    assert requests_dep["specifier"] == "==2.31.0"
    assert requests_dep["id"] == "requests|2.31.0"
    assert requests_dep["repo_url"] == repo_url

    boto3_dep = deps_by_name["boto3"]
    assert boto3_dep["version"] == "1.34.0"
    assert boto3_dep["specifier"] == "==1.34.0"

    pytest_dep = deps_by_name["pytest"]
    assert pytest_dep["version"] == "8.0.2"
    assert pytest_dep["specifier"] == "==8.0.2"


def test_create_git_url_from_ssh_url():
    """
    Test that _create_git_url_from_ssh_url correctly converts SSH URLs to git:// format.
    """
    # Arrange
    ssh_url = "git@github.com:cartography-cncf/cartography.git"
    expected_result = "git://github.com/cartography-cncf/cartography.git"

    # Act
    result = _create_git_url_from_ssh_url(ssh_url)

    # Assert
    assert result == expected_result

    # Test with nested path (monorepo case)
    ssh_url_nested = "git@github.com:user/nested/path/repo.git"
    expected_nested = "git://github.com/user/nested/path/repo.git"
    result_nested = _create_git_url_from_ssh_url(ssh_url_nested)
    assert result_nested == expected_nested


def test_transform_skips_null_repository_entries():
    repo_with_collab_counts = GET_REPOS[0]

    result = transform(
        [None, repo_with_collab_counts],
        {repo_with_collab_counts["url"]: []},
        {repo_with_collab_counts["url"]: []},
    )

    assert len(result["repos"]) == 1
    assert result["repos"][0]["id"] == repo_with_collab_counts["url"]


def test_transform_includes_branch_protection_rules():
    """
    Test that the transform function includes branch protection rules in the output.
    """
    # Arrange - GET_REPOS[2] has branchProtectionRules
    repo_with_branch_protection_rules = GET_REPOS[2]

    # Act
    result = transform(
        [repo_with_branch_protection_rules],
        {repo_with_branch_protection_rules["url"]: []},
        {repo_with_branch_protection_rules["url"]: []},
    )

    # Assert: Check that branch_protection_rules key is present in the result
    assert "branch_protection_rules" in result

    # Assert: Check that we have 1 branch protection rule from the test data
    assert len(result["branch_protection_rules"]) == 1

    # Assert: Check the branch protection rule has expected properties
    rule = result["branch_protection_rules"][0]
    assert rule["id"] == "BPR_kwDOAbc123=="
    assert rule["pattern"] == "main"
    assert rule["allows_deletions"] is False
    assert rule["requires_approving_reviews"] is True
    assert rule["required_approving_review_count"] == 2
    assert rule["repo_url"] == repo_with_branch_protection_rules["url"]


def _with_truncated_branch_protection_rules(repo):
    repo = deepcopy(repo)
    repo["branchProtectionRules"]["totalCount"] = 51
    return repo


@pytest.mark.parametrize(
    "repo,branch_protection_rules_visible,rulesets_visible",
    [
        (GET_REPOS[2], True, True),
        # Without administration access GitHub returns null for both connections.
        (GET_REPOS[0], False, False),
        # A page that left rules out cannot show which rule protects the branch.
        (_with_truncated_branch_protection_rules(GET_REPOS[2]), False, True),
    ],
)
def test_transform_records_whether_protection_was_visible(
    repo, branch_protection_rules_visible, rulesets_visible
):
    result = transform([repo], {repo["url"]: []}, {repo["url"]: []})

    assert (
        result["repos"][0]["branch_protection_rules_visible"]
        is branch_protection_rules_visible
    )
    assert result["repos"][0]["rulesets_visible"] is rulesets_visible


@pytest.mark.parametrize(
    "default_branch_rule,default_branch_ruleset_ids,applies",
    [
        ({"id": "BPR_kwDOAbc123=="}, [5351760], True),
        (None, [], False),
    ],
)
def test_transform_marks_controls_github_applies_to_the_default_branch(
    default_branch_rule, default_branch_ruleset_ids, applies
):
    repo = deepcopy(GET_REPOS[2])
    repo["defaultBranchProtectionRule"] = default_branch_rule
    repo["rulesets"]["defaultBranchRulesetIds"] = default_branch_ruleset_ids

    result = transform([repo], {repo["url"]: []}, {repo["url"]: []})

    assert result["branch_protection_rules"][0]["protects_default_branch"] is applies
    assert result["rulesets"][0]["applies_to_default_branch"] is applies


def test_transform_includes_rulesets():
    """
    Test that the transform function includes rulesets in the output.
    """
    repo_with_rulesets = GET_REPOS[2]

    result = transform(
        [repo_with_rulesets],
        {repo_with_rulesets["url"]: []},
        {repo_with_rulesets["url"]: []},
    )

    assert "rulesets" in result
    assert "ruleset_rules" in result

    assert len(result["rulesets"]) == 1
    assert len(result["ruleset_rules"]) == 3

    ruleset = result["rulesets"][0]
    assert ruleset["id"] == "RRS_lACkVXNlcs4AXenizgBRqVA"
    assert ruleset["name"] == "production-ruleset"
    assert ruleset["target"] == "BRANCH"
    assert ruleset["enforcement"] == "ACTIVE"
    assert ruleset["repo_url"] == repo_with_rulesets["url"]


def test_normalize_rest_ruleset_converts_to_transform_shape():
    normalized = _normalize_rest_ruleset(REST_RULESET_PRODUCTION)

    assert normalized["id"] == "RRS_lACkVXNlcs4AXenizgBRqVA"
    assert normalized["databaseId"] == 5351760
    assert normalized["target"] == "BRANCH"
    assert normalized["enforcement"] == "ACTIVE"
    assert normalized["conditions"]["repositoryId"]["repositoryIds"] == [123456789]
    assert normalized["conditions"]["repositoryProperty"]["include"] == [
        {
            "name": "visibility",
            "propertyValues": ["private"],
            "source": "custom",
        },
    ]

    rule_ids = [rule["id"] for rule in normalized["rules"]["nodes"]]
    assert rule_ids[0].startswith("RRS_lACkVXNlcs4AXenizgBRqVA:rule:0:")
    assert rule_ids == [
        rule["id"]
        for rule in _normalize_rest_ruleset(REST_RULESET_PRODUCTION)["rules"]["nodes"]
    ]
    assert normalized["rules"]["nodes"][1]["type"] == "PULL_REQUEST"
    assert normalized["rules"]["nodes"][1]["parameters"] == {
        "requiredApprovingReviewCount": 2,
        "dismissStaleReviewsOnPush": True,
        "requireCodeOwnerReview": True,
    }


@patch.object(cartography.intel.github.repos, "call_github_rest_api")
@patch.object(cartography.intel.github.repos, "fetch_all_rest_api_pages")
def test_get_repo_rulesets_by_url_fetches_rest_ruleset_details_and_reuses_cache(
    mock_fetch_all_rest_api_pages,
    mock_call_github_rest_api,
):
    repos = [
        {
            "name": "repo-one",
            "url": "https://github.com/simpsoncorp/repo-one",
            "defaultBranchRef": {"name": "release/v1"},
        },
        {
            "name": "repo-two",
            "url": "https://github.com/simpsoncorp/repo-two",
            "defaultBranchRef": None,
        },
        {
            "name": "repo-three",
            "url": "https://github.com/simpsoncorp/repo-three",
            "defaultBranchRef": {"name": "main"},
        },
    ]
    ruleset_summary = {
        "id": 5351760,
        "node_id": "RRS_lACkVXNlcs4AXenizgBRqVA",
        "source_type": "Organization",
        "source": "simpsoncorp",
    }
    mock_fetch_all_rest_api_pages.side_effect = [
        [ruleset_summary],
        # Rules GitHub applies to repo-one's default branch.
        [
            {"type": "deletion", "ruleset_id": 5351760},
            {"type": "pull_request", "ruleset_id": 5351760},
        ],
        [ruleset_summary],
        # repo-three has no rulesets, so its default branch is not queried.
        [],
    ]
    mock_call_github_rest_api.return_value = REST_RULESET_PRODUCTION

    result = _get_repo_rulesets_by_url(
        "token",
        "https://api.github.com/graphql",
        "simpsoncorp",
        repos,
    )

    assert set(result) == {
        "https://github.com/simpsoncorp/repo-one",
        "https://github.com/simpsoncorp/repo-two",
        "https://github.com/simpsoncorp/repo-three",
    }
    assert result["https://github.com/simpsoncorp/repo-one"]["totalCount"] == 1
    assert result["https://github.com/simpsoncorp/repo-two"]["nodes"][0]["id"] == (
        "RRS_lACkVXNlcs4AXenizgBRqVA"
    )
    assert result["https://github.com/simpsoncorp/repo-one"][
        "defaultBranchRulesetIds"
    ] == [5351760]
    assert (
        result["https://github.com/simpsoncorp/repo-two"]["defaultBranchRulesetIds"]
        == []
    )
    assert (
        result["https://github.com/simpsoncorp/repo-three"]["defaultBranchRulesetIds"]
        == []
    )
    assert mock_fetch_all_rest_api_pages.call_count == 4
    assert mock_fetch_all_rest_api_pages.call_args_list[1].args[2] == (
        "/repos/simpsoncorp/repo-one/rules/branches/release%2Fv1"
    )
    assert mock_fetch_all_rest_api_pages.call_args_list[0].args == (
        "token",
        "https://api.github.com",
        "/repos/simpsoncorp/repo-one/rulesets",
    )
    assert mock_fetch_all_rest_api_pages.call_args_list[0].kwargs["result_key"] == (
        "rulesets"
    )
    assert mock_fetch_all_rest_api_pages.call_args_list[0].kwargs["params"] == {
        "per_page": 100,
        "includes_parents": "true",
    }
    assert mock_fetch_all_rest_api_pages.call_args_list[0].kwargs[
        "raise_on_status"
    ] == (403, 404)
    mock_call_github_rest_api.assert_called_once_with(
        "/repos/simpsoncorp/repo-one/rulesets/5351760",
        "token",
        "https://api.github.com",
        params={"includes_parents": "true"},
    )


@patch.object(cartography.intel.github.repos, "fetch_all_rest_api_pages")
def test_get_repo_rulesets_by_url_skips_only_the_repo_github_refuses(
    mock_fetch_all_rest_api_pages,
):
    forbidden = requests.exceptions.HTTPError(response=Mock(status_code=403))
    mock_fetch_all_rest_api_pages.side_effect = [forbidden, [], []]

    result = _get_repo_rulesets_by_url(
        "token",
        "https://api.github.com/graphql",
        "simpsoncorp",
        [
            {"name": "locked", "url": "https://github.com/simpsoncorp/locked"},
            {
                "name": "open",
                "url": "https://github.com/simpsoncorp/open",
                "defaultBranchRef": {"name": "main"},
            },
        ],
    )

    assert set(result) == {"https://github.com/simpsoncorp/open"}


def test_transform_rulesets_requires_ruleset_id():
    out_rulesets = []
    out_rules = []

    with pytest.raises(KeyError):
        _transform_rulesets(
            [
                {
                    "rules": {"nodes": []},
                }
            ],
            "https://github.com/simpsoncorp/repo",
            out_rulesets,
            out_rules,
        )


def test_transform_rulesets_requires_rule_id():
    ruleset = deepcopy(RULESET_PRODUCTION)
    del ruleset["rules"]["nodes"][0]["id"]
    out_rulesets = []
    out_rules = []

    with pytest.raises(KeyError):
        _transform_rulesets(
            [ruleset],
            "https://github.com/simpsoncorp/repo",
            out_rulesets,
            out_rules,
        )


def test_transform_rulesets_skips_null_rulesets_and_rules():
    ruleset = deepcopy(RULESET_PRODUCTION)
    ruleset["rules"]["nodes"] = [None]
    out_rulesets = []
    out_rules = []

    _transform_rulesets(
        [None, ruleset],
        "https://github.com/simpsoncorp/repo",
        out_rulesets,
        out_rules,
    )

    assert [ruleset["id"] for ruleset in out_rulesets] == [RULESET_PRODUCTION["id"]]
    assert out_rules == []


def test_transform_prefers_dependency_graph_over_requirements_txt():
    repo = dict(GET_REPOS[2])
    repo_url = repo["url"]
    # Simulate what sync() does: inject dep manifests fetched separately
    repo["dependencyGraphManifests"] = DEP_MANIFESTS_BY_URL[repo_url]

    result = transform(
        [repo],
        {repo_url: []},
        {repo_url: []},
    )

    # Dependency graph is present; requirements files are used only as fallback
    assert result["python_requirements"] == []
    # Dependencies should still come from the dependency graph data
    dependency_ids = {dep["id"] for dep in result["dependencies"]}
    assert dependency_ids == {
        "react|18.2.0",
        "lodash",
        "django|= 4.2.0",
        "org.springframework:spring-core|5.3.21",
    }


def test_transform_uses_requirements_when_dependency_graph_missing():
    repo = GET_REPOS[0]
    repo_url = repo["url"]

    result = transform(
        [repo],
        {repo_url: []},
        {repo_url: []},
    )

    # No dependency graph data, so requirements parsing should run
    requirement_names = {req["name"] for req in result["python_requirements"]}
    assert {"cartography", "httplib2", "jinja2", "lxml"}.issubset(requirement_names)


def test_merge_repos_with_privileged_details_merges_by_url():
    base_repos = deepcopy(GET_REPOS[:2])
    for repo in base_repos:
        repo.pop("directCollaborators", None)
        repo.pop("outsideCollaborators", None)
        repo.pop("branchProtectionRules", None)
        repo.pop("rulesets", None)

    privileged_repo_data = {
        base_repos[0]["url"]: {
            "directCollaborators": {"totalCount": 0},
            "outsideCollaborators": {"totalCount": 0},
            "branchProtectionRules": {"nodes": []},
            "rulesets": {"nodes": []},
        },
        "https://github.com/simpsoncorp/non_matching_repo": {
            "directCollaborators": {"totalCount": 99},
            "outsideCollaborators": {"totalCount": 99},
            "branchProtectionRules": {"nodes": []},
            "rulesets": {"nodes": []},
        },
    }

    merged_repos, merged_repo_count, missing_repo_count = (
        _merge_repos_with_privileged_details(base_repos, privileged_repo_data)
    )

    assert merged_repo_count == 1
    assert missing_repo_count == 1
    assert merged_repos[0]["directCollaborators"] == {"totalCount": 0}
    assert merged_repos[0]["outsideCollaborators"] == {"totalCount": 0}
    assert merged_repos[0]["branchProtectionRules"] == {"nodes": []}
    assert merged_repos[0]["rulesets"] == {"nodes": []}
    assert "directCollaborators" not in merged_repos[1]
    assert "outsideCollaborators" not in merged_repos[1]
    assert "branchProtectionRules" not in merged_repos[1]
    assert "rulesets" not in merged_repos[1]
    # Ensure input repos are not mutated by merge.
    assert "directCollaborators" not in base_repos[0]


def test_repos_need_privileged_details_when_fields_missing():
    repo = deepcopy(GET_REPOS[0])
    repo.pop("directCollaborators", None)
    repo.pop("outsideCollaborators", None)
    repo.pop("branchProtectionRules", None)
    repo.pop("rulesets", None)

    assert _repos_need_privileged_details([repo]) is True


def test_repos_need_privileged_details_when_fields_present():
    assert _repos_need_privileged_details([GET_REPOS[0], GET_REPOS[2]]) is False


def test_build_branch_data_includes_owner_org_id():
    transformed_repo = {
        "id": "https://github.com/simpsoncorp/sample_repo",
        "defaultbranch": "main",
        "defaultbranchid": "branch_ref_id==",
        "owner_org_id": "https://github.com/simpsoncorp",
    }

    assert _build_branch_data([transformed_repo]) == [
        {
            "id": "branch_ref_id==",
            "name": "main",
            "repo_id": "https://github.com/simpsoncorp/sample_repo",
            "owner_org_id": "https://github.com/simpsoncorp",
        }
    ]


@patch.object(
    cartography.intel.github.repos,
    "migrate_dependency_graph_manifest_label",
)
@patch.object(cartography.intel.github.repos, "run_analysis_job")
@patch.object(cartography.intel.github.repos, "cleanup_rulesets")
@patch.object(cartography.intel.github.repos, "cleanup_branch_protection_rules")
@patch.object(cartography.intel.github.repos, "cleanup_github_manifests")
@patch.object(cartography.intel.github.repos, "cleanup_github_dependencies")
@patch.object(cartography.intel.github.repos, "cleanup_python_requirements")
@patch.object(cartography.intel.github.repos, "cleanup_github_collaborators")
@patch.object(cartography.intel.github.repos, "cleanup_github_owners")
@patch.object(cartography.intel.github.repos, "cleanup_github_languages")
@patch.object(cartography.intel.github.repos, "cleanup_github_branches")
@patch.object(cartography.intel.github.repos, "cleanup_github_repos")
@patch.object(cartography.intel.github.repos, "load")
@patch.object(
    cartography.intel.github.repos,
    "_get_repo_collaborators_for_multiple_repos",
    return_value={},
)
@patch.object(
    cartography.intel.github.repos,
    "_get_dep_manifests_for_repos",
    return_value=({}, True),
)
@patch.object(cartography.intel.github.repos, "get", return_value=[])
def test_sync_cleans_up_branches_when_org_has_no_repos(
    mock_get,
    mock_get_dep_manifests,
    mock_get_repo_collaborators,
    mock_load,
    mock_cleanup_github_repos,
    mock_cleanup_github_branches,
    mock_cleanup_github_languages,
    mock_cleanup_github_owners,
    mock_cleanup_github_collaborators,
    mock_cleanup_python_requirements,
    mock_cleanup_github_dependencies,
    mock_cleanup_github_manifests,
    mock_cleanup_branch_protection_rules,
    mock_cleanup_rulesets,
    mock_run_analysis_job,
    mock_migrate_dependency_graph_manifest_label,
):
    cartography.intel.github.repos.sync(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "token",
        "https://api.github.com/graphql",
        "example-org",
    )

    mock_cleanup_github_repos.assert_not_called()
    mock_cleanup_github_branches.assert_called_once_with(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "https://github.com/example-org",
    )
    mock_cleanup_github_languages.assert_not_called()
    mock_cleanup_github_owners.assert_not_called()
    mock_cleanup_github_collaborators.assert_not_called()
    mock_cleanup_python_requirements.assert_not_called()
    # cleanup_github_dependencies runs in cleanup_global_resources (once per
    # sync cycle), not from per-org sync(); see GitHubDependencySchema.
    mock_cleanup_github_dependencies.assert_not_called()
    mock_cleanup_github_manifests.assert_called_once_with(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "https://github.com/example-org",
    )
    mock_cleanup_branch_protection_rules.assert_called_once_with(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "https://github.com/example-org",
    )
    mock_cleanup_rulesets.assert_called_once_with(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "https://github.com/example-org",
    )
    mock_migrate_dependency_graph_manifest_label.assert_called_once_with(
        None,
        "https://github.com/example-org",
    )


@patch.object(
    cartography.intel.github.repos,
    "migrate_dependency_graph_manifest_label",
)
@patch.object(cartography.intel.github.repos, "run_analysis_job")
@patch.object(cartography.intel.github.repos, "cleanup_rulesets")
@patch.object(cartography.intel.github.repos, "cleanup_branch_protection_rules")
@patch.object(cartography.intel.github.repos, "cleanup_github_manifests")
@patch.object(cartography.intel.github.repos, "cleanup_github_branches")
@patch.object(cartography.intel.github.repos, "load")
@patch.object(
    cartography.intel.github.repos,
    "_get_repo_collaborators_for_multiple_repos",
    return_value={},
)
@patch.object(
    cartography.intel.github.repos,
    "_get_dep_manifests_for_repos",
    return_value=({}, False),
)
@patch.object(cartography.intel.github.repos, "get", return_value=[])
def test_sync_skips_manifest_cleanup_when_dependency_manifest_fetch_is_incomplete(
    mock_get,
    mock_get_dep_manifests,
    mock_get_repo_collaborators,
    mock_load,
    mock_cleanup_github_branches,
    mock_cleanup_github_manifests,
    mock_cleanup_branch_protection_rules,
    mock_cleanup_rulesets,
    mock_run_analysis_job,
    mock_migrate_dependency_graph_manifest_label,
):
    cartography.intel.github.repos.sync(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "token",
        "https://api.github.com/graphql",
        "example-org",
    )

    mock_cleanup_github_branches.assert_called_once()
    mock_cleanup_github_manifests.assert_not_called()
    mock_cleanup_branch_protection_rules.assert_called_once()
    mock_cleanup_rulesets.assert_called_once()
    mock_migrate_dependency_graph_manifest_label.assert_called_once_with(
        None,
        "https://github.com/example-org",
    )


@patch.object(
    cartography.intel.github.repos,
    "get_repo_privileged_details_by_url",
    side_effect=ValueError("privileged fetch failed"),
)
@patch.object(
    cartography.intel.github.repos,
    "migrate_dependency_graph_manifest_label",
)
@patch.object(cartography.intel.github.repos, "run_analysis_job")
@patch.object(cartography.intel.github.repos, "cleanup_rulesets")
@patch.object(cartography.intel.github.repos, "cleanup_branch_protection_rules")
@patch.object(cartography.intel.github.repos, "cleanup_github_manifests")
@patch.object(cartography.intel.github.repos, "cleanup_github_dependencies")
@patch.object(cartography.intel.github.repos, "cleanup_python_requirements")
@patch.object(cartography.intel.github.repos, "cleanup_github_collaborators")
@patch.object(cartography.intel.github.repos, "cleanup_github_owners")
@patch.object(cartography.intel.github.repos, "cleanup_github_languages")
@patch.object(cartography.intel.github.repos, "cleanup_github_branches")
@patch.object(cartography.intel.github.repos, "cleanup_github_repos")
@patch.object(cartography.intel.github.repos, "load")
@patch.object(
    cartography.intel.github.repos,
    "_get_repo_collaborators_for_multiple_repos",
    return_value={},
)
@patch.object(
    cartography.intel.github.repos,
    "_get_dep_manifests_for_repos",
    return_value=({}, True),
)
@patch.object(cartography.intel.github.repos, "get")
def test_sync_continues_when_privileged_fetch_fails(
    mock_get,
    mock_get_dep_manifests,
    mock_get_repo_collaborators,
    mock_load,
    mock_cleanup_github_repos,
    mock_cleanup_github_branches,
    mock_cleanup_github_languages,
    mock_cleanup_github_owners,
    mock_cleanup_github_collaborators,
    mock_cleanup_python_requirements,
    mock_cleanup_github_dependencies,
    mock_cleanup_github_manifests,
    mock_cleanup_branch_protection_rules,
    mock_cleanup_rulesets,
    mock_run_analysis_job,
    mock_migrate_dependency_graph_manifest_label,
    mock_get_privileged,
):
    repo = deepcopy(GET_REPOS[0])
    repo.pop("directCollaborators", None)
    repo.pop("outsideCollaborators", None)
    repo.pop("branchProtectionRules", None)
    repo.pop("rulesets", None)
    mock_get.return_value = [repo]

    cartography.intel.github.repos.sync(
        None,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
        "token",
        "https://api.github.com/graphql",
        "example-org",
    )

    mock_get_privileged.assert_called_once_with(
        "token",
        "https://api.github.com/graphql",
        "example-org",
    )
    assert mock_get_repo_collaborators.call_count == 2
    mock_load.assert_called_once()
    mock_cleanup_github_repos.assert_not_called()
    mock_cleanup_github_branches.assert_called_once()
    mock_cleanup_github_languages.assert_not_called()
    mock_cleanup_github_owners.assert_not_called()
    mock_cleanup_github_collaborators.assert_not_called()
    mock_cleanup_python_requirements.assert_not_called()
    # cleanup_github_dependencies runs in cleanup_global_resources (once per
    # sync cycle), not from per-org sync(); see GitHubDependencySchema.
    mock_cleanup_github_dependencies.assert_not_called()
    mock_cleanup_github_manifests.assert_called_once()
    # The failed fetch returned no rules, so cleaning up would delete them all.
    mock_cleanup_branch_protection_rules.assert_not_called()
    mock_cleanup_rulesets.assert_not_called()
    mock_migrate_dependency_graph_manifest_label.assert_called_once_with(
        None,
        "https://github.com/simpsoncorp",
    )
