from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.github.supply_chain
import cartography.intel.supply_chain
from tests.data.github.dockerfiles import DEMO_ORG_REPOS
from tests.data.github.dockerfiles import DOCKERFILE_CONTENT
from tests.data.github.dockerfiles import DOCKERFILE_DEV_CONTENT
from tests.data.github.dockerfiles import DOCKERFILE_PROD_CONTENT
from tests.data.github.dockerfiles import FILE_CONTENT_DOCKERFILE
from tests.data.github.dockerfiles import FILE_CONTENT_DOCKERFILE_DEV
from tests.data.github.dockerfiles import FILE_CONTENT_DOCKERFILE_PROD
from tests.data.github.dockerfiles import MULTI_ORG_REST_RESPONSES
from tests.data.github.dockerfiles import PLATFORM_IMAGE_LAYER_HISTORY
from tests.data.github.dockerfiles import PLATFORM_ORG_REPOS
from tests.data.github.dockerfiles import SEARCH_DOCKERFILES_EMPTY_RESPONSE
from tests.data.github.dockerfiles import SEARCH_DOCKERFILES_ORG_RESPONSE
from tests.data.github.dockerfiles import TEST_REPOS

TEST_UPDATE_TAG = 123456789
TEST_JOB_PARAMS = {"UPDATE_TAG": TEST_UPDATE_TAG}
TEST_GITHUB_URL = "https://api.github.com/graphql"


@pytest.fixture
def isolated_neo4j_session(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    yield neo4j_session
    neo4j_session.run("MATCH (n) DETACH DELETE n")


@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_search_dockerfiles_in_org(mock_rest_api):
    """
    Test that search_dockerfiles_in_org correctly calls the GitHub Code Search API
    with org-wide query and returns the expected results.
    """
    # Arrange
    mock_rest_api.return_value = SEARCH_DOCKERFILES_ORG_RESPONSE

    # Act
    results = cartography.intel.github.supply_chain.search_dockerfiles_in_org(
        token="test_token",
        org="testorg",
        base_url="https://api.github.com",
    )

    # Assert
    assert len(results) == 3
    assert results[0]["path"] == "Dockerfile"
    assert results[0]["repository"]["full_name"] == "testorg/testrepo"


@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_search_dockerfiles_in_org_with_pagination(mock_rest_api):
    """
    Test that search_dockerfiles_in_org handles pagination correctly.
    """
    # Arrange - simulate 2 pages of results
    # Page 1 must have exactly 100 items to trigger pagination
    page1_items = [SEARCH_DOCKERFILES_ORG_RESPONSE["items"][0]] * 100
    page1_response = {
        "total_count": 150,
        "incomplete_results": False,
        "items": page1_items,
    }
    # Page 2 has fewer than 100 items, so pagination stops
    page2_response = {
        "total_count": 150,
        "incomplete_results": False,
        "items": [SEARCH_DOCKERFILES_ORG_RESPONSE["items"][0]] * 50,
    }
    mock_rest_api.side_effect = [page1_response, page2_response]

    # Act
    results = cartography.intel.github.supply_chain.search_dockerfiles_in_org(
        token="test_token",
        org="testorg",
        base_url="https://api.github.com",
    )

    # Assert - pagination should have collected all items from both pages
    assert len(results) == 150  # 100 + 50 items


def _http_error(status_code, headers=None):
    import requests

    response = requests.Response()
    response.status_code = status_code
    response.headers.update(headers or {})
    response._content = b"{}"
    return requests.exceptions.HTTPError(response=response)


@pytest.mark.parametrize(
    "status_code,headers",
    [
        (403, {"x-ratelimit-remaining": "0"}),
        (403, {"retry-after": "60"}),
        (500, {}),
    ],
)
@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_search_dockerfiles_in_org_propagates_rate_limits_and_outages(
    mock_rest_api, status_code, headers
):
    import requests

    mock_rest_api.side_effect = _http_error(status_code, headers)

    with pytest.raises(requests.exceptions.HTTPError):
        cartography.intel.github.supply_chain.search_dockerfiles_in_org(
            token="test_token",
            org="testorg",
            base_url="https://api.github.com",
        )


@pytest.mark.parametrize("status_code", [403, 404])
@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_search_dockerfiles_in_org_skips_when_code_search_is_denied(
    mock_rest_api, status_code
):
    """
    A credential without the contents permission, or a proxy that blocks code
    search, gets 403 or 404 without rate-limit headers. The Dockerfile step is
    skipped instead of failing the organization's sync.
    """
    mock_rest_api.side_effect = _http_error(status_code)

    results = cartography.intel.github.supply_chain.search_dockerfiles_in_org(
        token="test_token",
        org="testorg",
        base_url="https://api.github.com",
    )

    assert results == []


@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_get_file_content(mock_rest_api):
    """
    Test that get_file_content correctly downloads and decodes file content.
    """
    # Arrange
    mock_rest_api.return_value = FILE_CONTENT_DOCKERFILE

    # Act
    content = cartography.intel.github.supply_chain.get_file_content(
        token="test_token",
        owner="testorg",
        repo="testrepo",
        path="Dockerfile",
        base_url="https://api.github.com",
    )

    # Assert
    assert content == DOCKERFILE_CONTENT


@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_get_dockerfiles_for_repos_with_org_search(mock_rest_api):
    """
    Test that get_dockerfiles_for_repos uses org-wide search when org is specified.
    """

    # Arrange
    def mock_api_response(endpoint, token, base_url, params=None):
        if "/search/code" in endpoint:
            # Org-wide search
            if "org:testorg" in params.get("q", ""):
                return SEARCH_DOCKERFILES_ORG_RESPONSE
            return SEARCH_DOCKERFILES_EMPTY_RESPONSE
        elif "/contents/Dockerfile" in endpoint and "Dockerfile.dev" not in endpoint:
            return FILE_CONTENT_DOCKERFILE
        elif "/contents/docker/Dockerfile.dev" in endpoint:
            return FILE_CONTENT_DOCKERFILE_DEV
        elif "/contents/deploy/production.dockerfile" in endpoint:
            return FILE_CONTENT_DOCKERFILE_PROD
        return {}

    mock_rest_api.side_effect = mock_api_response

    # Act
    results = cartography.intel.github.supply_chain.get_dockerfiles_for_repos(
        token="test_token",
        repos=TEST_REPOS,
        org="testorg",
        base_url="https://api.github.com",
    )

    # Assert
    assert len(results) == 3

    # Check first Dockerfile
    dockerfile = next(r for r in results if r["path"] == "Dockerfile")
    assert dockerfile["repo_name"] == "testorg/testrepo"
    assert dockerfile["repo_url"] == "https://github.com/testorg/testrepo"
    assert dockerfile["content"] == DOCKERFILE_CONTENT

    # Check Dockerfile.dev
    dockerfile_dev = next(r for r in results if r["path"] == "docker/Dockerfile.dev")
    assert dockerfile_dev["content"] == DOCKERFILE_DEV_CONTENT

    # Check production.dockerfile
    dockerfile_prod = next(
        r for r in results if r["path"] == "deploy/production.dockerfile"
    )
    assert dockerfile_prod["content"] == DOCKERFILE_PROD_CONTENT


@patch("cartography.intel.github.supply_chain.get_dockerfiles_for_repos")
@patch(
    "cartography.intel.github.supply_chain.get_unmatched_container_images_with_history"
)
@patch("cartography.intel.github.supply_chain.match_images_to_dockerfiles")
def test_sync_with_dockerfiles(
    mock_match,
    mock_get_unmatched_images,
    mock_get_dockerfiles,
    neo4j_session,
):
    """
    Test the full sync function when Dockerfiles are found.
    """
    # Arrange
    mock_dockerfiles = [
        {
            "repo_url": "https://github.com/testorg/testrepo",
            "repo_name": "testorg/testrepo",
            "path": "Dockerfile",
            "content": DOCKERFILE_CONTENT,
        }
    ]
    mock_get_dockerfiles.return_value = mock_dockerfiles
    mock_get_unmatched_images.return_value = []  # No unmatched container images
    mock_match.return_value = []  # No matches

    # Act - sync now returns None
    cartography.intel.github.supply_chain.sync(
        neo4j_session=neo4j_session,
        token="test_token",
        api_url=TEST_GITHUB_URL,
        organization="testorg",
        update_tag=TEST_UPDATE_TAG,
        common_job_parameters=TEST_JOB_PARAMS,
        repos=TEST_REPOS,
    )

    # Assert - dockerfiles were fetched (unmatched images empty, so no matching called)
    mock_get_dockerfiles.assert_not_called()  # No unmatched images → no dockerfile search


def test_get_unmatched_container_images_applies_limit_before_layer_history(
    isolated_neo4j_session,
):
    prefix = "github-supply-chain-limit-regression"
    isolated_neo4j_session.run(
        """
        UNWIND range(0, 2) AS i
        CREATE (repo:ContainerRegistry {
            uri: $prefix + '/repo-' + toString(i),
            name: 'repo-' + toString(i)
        })
        CREATE (tag:ImageTag {
            tag: 'latest',
            uri: $prefix + '/repo-' + toString(i) + ':latest',
            image_pushed_at: i
        })
        CREATE (img:Image {
            digest: $prefix + '-image-' + toString(i),
            layer_diff_ids: [
                $prefix + '-layer-' + toString(i) + '-0',
                $prefix + '-layer-' + toString(i) + '-1'
            ],
            type: 'image',
            architecture: 'amd64',
            os: 'linux'
        })
        CREATE (repo)-[:REPO_IMAGE]->(tag)-[:IMAGE]->(img)
        WITH img, i
        UNWIND range(0, 1) AS layer_index
        CREATE (:ImageLayer {
            id: $prefix + '-layer-' + toString(i) + '-' + toString(layer_index),
            diff_id: $prefix + '-layer-' + toString(i) + '-' + toString(layer_index),
            history: 'RUN echo ' + toString(layer_index),
            is_empty: false
        })
        """,
        prefix=prefix,
    )

    with patch.object(
        isolated_neo4j_session,
        "execute_read",
        wraps=isolated_neo4j_session.execute_read,
    ) as execute_read:
        images = cartography.intel.github.supply_chain.get_unmatched_container_images_with_history(
            isolated_neo4j_session,
            org_url="https://github.com/example",
            update_tag=TEST_UPDATE_TAG,
            limit=2,
        )

    assert len(images) == 2
    assert len({image.digest for image in images}) == 2
    assert all(len(image.layer_history) == 2 for image in images)
    query = next(
        call.args[1]
        for call in execute_read.call_args_list
        if "UNWIND range" in call.args[1]
    )
    assert query.index("LIMIT 2") < query.index("UNWIND range")


@patch(
    "cartography.intel.github.supply_chain.get_unmatched_container_images_with_history"
)
def test_sync_no_unmatched_images(mock_get_unmatched_images, neo4j_session):
    """
    Test that sync skips dockerfile search when there are no unmatched images.
    """
    # Arrange
    mock_get_unmatched_images.return_value = []

    # Act - sync now returns None
    cartography.intel.github.supply_chain.sync(
        neo4j_session=neo4j_session,
        token="test_token",
        api_url=TEST_GITHUB_URL,
        organization="testorg",
        update_tag=TEST_UPDATE_TAG,
        common_job_parameters=TEST_JOB_PARAMS,
        repos=TEST_REPOS,
    )


@pytest.mark.parametrize(
    "api_url,rest_base",
    [
        ("https://api.github.com/graphql", "https://api.github.com"),
        ("https://ghe.example.com/api/graphql", "https://ghe.example.com/api/v3"),
    ],
    ids=["github-com", "ghes"],
)
@patch(
    "cartography.intel.github.supply_chain.get_dockerfiles_for_repos", return_value=[]
)
@patch(
    "cartography.intel.github.supply_chain.get_unmatched_container_images_with_history"
)
def test_sync_searches_dockerfiles_on_the_rest_api(
    mock_get_unmatched_images, mock_get_dockerfiles, neo4j_session, api_url, rest_base
):
    mock_get_unmatched_images.return_value = [MagicMock()]

    cartography.intel.github.supply_chain.sync(
        neo4j_session=neo4j_session,
        token="test_token",
        api_url=api_url,
        organization="testorg",
        update_tag=TEST_UPDATE_TAG,
        common_job_parameters=TEST_JOB_PARAMS,
        repos=TEST_REPOS,
    )

    mock_get_dockerfiles.assert_called_once_with(
        "test_token", TEST_REPOS, "testorg", rest_base
    )


@patch("cartography.intel.github.supply_chain.call_github_rest_api")
def test_get_file_content_handles_not_found(mock_rest_api):
    """
    Test that get_file_content returns None when file is not found.
    """
    import requests

    # Arrange - simulate a 404 not found error
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_rest_api.side_effect = requests.exceptions.HTTPError(response=mock_response)

    # Act
    content = cartography.intel.github.supply_chain.get_file_content(
        token="test_token",
        owner="testorg",
        repo="testrepo",
        path="nonexistent/Dockerfile",
        base_url="https://api.github.com",
    )

    # Assert
    assert content is None


def _route_rest_call(endpoint: str, token: str, base_url: str, params=None):
    if endpoint == "/search/code":
        org_filter = params["q"].split()[-1]
        return MULTI_ORG_REST_RESPONSES[org_filter]
    return MULTI_ORG_REST_RESPONSES[endpoint]


@pytest.mark.parametrize(
    "stored_source_uri",
    [
        "https://github.com/example-platform/api",
        # Stored by an earlier version that kept the label's monorepo folder URL.
        "https://github.com/example-platform/api/tree/main/services/api",
        "https://github.com/example-platform/api.git/tree/main/services/api",
        "https://github.com/example-platform/api/-/tree/main/services/api",
    ],
    ids=["repo-url", "folder-url", "dot-git-folder-url", "gitlab-style-folder-url"],
)
@patch(
    "cartography.intel.github.supply_chain.call_github_rest_api",
    side_effect=_route_rest_call,
)
def test_sync_links_labeled_image_to_its_source_repo_across_orgs(
    mock_rest_api, isolated_neo4j_session, stored_source_uri
):
    # Arrange: the platform image carries an OCI source label; the demo org
    # syncs first and holds a stale Dockerfile link from an earlier version,
    # scoped by the organization's login.
    session = isolated_neo4j_session
    session.run(
        """
        CREATE (:GitHubRepository {id: 'https://github.com/example-demos/node-starter'})
        CREATE (:GitHubRepository {id: 'https://github.com/example-platform/api'})
        CREATE (registry:ContainerRegistry {id: 'registry', uri: 'registry'})
            -[:REPO_IMAGE]->(:ImageTag {id: 'registry/api:latest', tag: 'latest'})
            -[:IMAGE]->(img:Image {
                id: 'sha256:platform', digest: 'sha256:platform',
                source_uri: $stored_source_uri,
                _ont_source_uri: $stored_source_uri,
                layer_diff_ids: [i IN range(0, size($history) - 1) | 'sha256:layer-' + toString(i)]
            })
        WITH img
        UNWIND range(0, size($history) - 1) AS i
        CREATE (:ImageLayer {
            id: 'sha256:layer-' + toString(i), diff_id: 'sha256:layer-' + toString(i),
            history: $history[i], is_empty: false
        })
        WITH DISTINCT img
        MATCH (demo:GitHubRepository {id: 'https://github.com/example-demos/node-starter'})
        CREATE (img)-[:PACKAGED_FROM {
            lastupdated: $stale_tag, match_method: 'dockerfile_analysis',
            _sub_resource_label: 'GitHubOrganization', _sub_resource_id: 'example-demos'
        }]->(demo)
        """,
        history=PLATFORM_IMAGE_LAYER_HISTORY,
        stale_tag=TEST_UPDATE_TAG - 1,
        stored_source_uri=stored_source_uri,
    ).consume()

    # Act
    cartography.intel.supply_chain.migrate_source_folder_urls(session, TEST_JOB_PARAMS)
    for organization, repos in (
        ("example-demos", DEMO_ORG_REPOS),
        ("example-platform", PLATFORM_ORG_REPOS),
    ):
        cartography.intel.github.supply_chain.sync(
            session,
            "test_token",
            TEST_GITHUB_URL,
            organization,
            TEST_UPDATE_TAG,
            TEST_JOB_PARAMS,
            repos,
        )

    # Assert
    links = session.run(
        """
        MATCH (:Image {id: 'sha256:platform'})-[rel:PACKAGED_FROM]->(repo:GitHubRepository)
        RETURN repo.id AS repo, rel.match_method AS method
        """
    ).data()
    assert links == [
        {"repo": "https://github.com/example-platform/api", "method": "provenance"},
    ]
    stored = session.run(
        """
        MATCH (img:Image {id: 'sha256:platform'})
        RETURN img.source_uri AS source_uri, img._ont_source_uri AS ont_source_uri
        """
    ).single()
    assert (stored["source_uri"], stored["ont_source_uri"]) == (
        "https://github.com/example-platform/api",
        "https://github.com/example-platform/api",
    )


def test_sync_keeps_each_hosts_provenance_for_the_same_login(isolated_neo4j_session):
    # Arrange: github.com and a GitHub Enterprise server each have an organization
    # named acme, and each one's api repository built an image.
    session = isolated_neo4j_session
    hosts = {
        "https://api.github.com/graphql": "https://github.com/acme/api",
        "https://ghes.example.com/api/graphql": "https://ghes.example.com/acme/api",
    }
    session.run(
        """
        UNWIND $repos AS url
        CREATE (:GitHubRepository {id: url})
        CREATE (:Image {id: url + '@sha256', digest: url + '@sha256', source_uri: url})
        """,
        repos=list(hosts.values()),
    ).consume()

    # Act: each organization syncs on its own, with its own update tag.
    for update_tag, (api_url, repo_url) in enumerate(hosts.items(), TEST_UPDATE_TAG):
        cartography.intel.github.supply_chain.sync(
            session,
            "test_token",
            api_url,
            "acme",
            update_tag,
            {"UPDATE_TAG": update_tag},
            [{"url": repo_url}],
        )

    # Assert: the Enterprise sync's cleanup left github.com's link in place.
    assert (
        session.run(
            """
        MATCH (:Image)-[rel:PACKAGED_FROM]->(repo:GitHubRepository)
        RETURN repo.id, rel._sub_resource_id ORDER BY repo.id
        """
        ).values()
        == [
            ["https://ghes.example.com/acme/api", "https://ghes.example.com/acme"],
            ["https://github.com/acme/api", "https://github.com/acme"],
        ]
    )
