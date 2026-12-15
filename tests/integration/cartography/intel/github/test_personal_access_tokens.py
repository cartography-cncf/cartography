from unittest.mock import Mock
from unittest.mock import patch

import requests

import cartography.intel.github.personal_access_token_snapshots
import cartography.intel.github.personal_access_tokens
from tests.data.github.personal_access_tokens import FINE_GRAINED_PAT_REPOSITORIES
from tests.data.github.personal_access_tokens import FINE_GRAINED_PERSONAL_ACCESS_TOKENS
from tests.data.github.personal_access_tokens import GHES_SERVER_URL
from tests.data.github.personal_access_tokens import GHES_TOKEN_SNAPSHOT
from tests.data.github.personal_access_tokens import SAML_CREDENTIAL_AUTHORIZATIONS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_JOB_PARAMS = {"UPDATE_TAG": TEST_UPDATE_TAG}
TEST_GITHUB_URL = "https://api.github.com/graphql"
TEST_ORGANIZATION = "simpsoncorp"
FAKE_TOKEN = "fake-pat"

ORG_URL = "https://github.com/simpsoncorp"
USER_URL = "https://github.com/hjsimpson"
SECOND_USER_URL = "https://github.com/mbsimpson"
CLASSIC_PAT_ID = "https://github.com/classic-personal-access-tokens/98765"
REPO_URL = "https://github.com/simpsoncorp/sample_repo"
SECOND_REPO_URL = "https://github.com/simpsoncorp/another_repo"


def _reset_and_seed_graph(neo4j_session):
    neo4j_session.run("MATCH (n:GitHubPersonalAccessToken) DETACH DELETE n")
    neo4j_session.run(
        """
        MERGE (org:GitHubOrganization {id: $org_url})
        SET org.username = $org_login
        MERGE (user:GitHubUser {id: $user_url})
        SET user.username = "hjsimpson"
        MERGE (second_user:GitHubUser {id: $second_user_url})
        SET second_user.username = "mbsimpson"
        MERGE (repo:GitHubRepository {id: $repo_url})
        SET repo.name = "sample_repo"
        MERGE (second_repo:GitHubRepository {id: $second_repo_url})
        SET second_repo.name = "another_repo"
        MERGE (repo)-[:OWNER]->(org)
        MERGE (second_repo)-[:OWNER]->(org)
        """,
        org_url=ORG_URL,
        org_login=TEST_ORGANIZATION,
        user_url=USER_URL,
        second_user_url=SECOND_USER_URL,
        repo_url=REPO_URL,
        second_repo_url=SECOND_REPO_URL,
    )


def _seed_stale_tokens(neo4j_session):
    neo4j_session.run(
        """
        MATCH (org:GitHubOrganization {id: $org_url})
        MERGE (repo:GitHubRepository {id: $repo_url})
        MERGE (user:GitHubUser {id: $user_url})
        MERGE (fine:GitHubFineGrainedPersonalAccessToken:GitHubPersonalAccessToken {
            id: $org_url + "/personal-access-tokens/stale"
        })
        SET fine.lastupdated = 1,
            fine.token_kind = "fine_grained"
        MERGE (classic:GitHubClassicPersonalAccessToken:GitHubPersonalAccessToken {
            id: $org_url + "/credential-authorizations/stale"
        })
        SET classic.lastupdated = 1,
            classic.token_kind = "classic"
        MERGE (org)-[:RESOURCE {lastupdated: 1}]->(fine)
        MERGE (org)-[:RESOURCE {lastupdated: 1}]->(classic)
        MERGE (fine)-[:CAN_ACCESS {lastupdated: 1}]->(repo)
        MERGE (user)-[:OWNS {lastupdated: 1}]->(fine)
        """,
        org_url=ORG_URL,
        repo_url=REPO_URL,
        user_url=USER_URL,
    )


def _github_pages_side_effect(token, base_url, endpoint, result_key, **kwargs):
    if endpoint.endswith("/personal-access-tokens"):
        return FINE_GRAINED_PERSONAL_ACCESS_TOKENS
    if endpoint.endswith("/credential-authorizations"):
        return SAML_CREDENTIAL_AUTHORIZATIONS
    if "/personal-access-tokens/" in endpoint and endpoint.endswith("/repositories"):
        pat_id = int(endpoint.split("/personal-access-tokens/")[1].split("/")[0])
        return FINE_GRAINED_PAT_REPOSITORIES[pat_id]
    return []


@patch(
    "cartography.intel.github.personal_access_tokens.fetch_all_rest_api_pages",
    side_effect=_github_pages_side_effect,
)
def test_sync_github_personal_access_tokens(mock_pages, neo4j_session):
    # Arrange
    _reset_and_seed_graph(neo4j_session)
    _seed_stale_tokens(neo4j_session)

    # Act
    cartography.intel.github.personal_access_tokens.sync(
        neo4j_session,
        TEST_JOB_PARAMS,
        FAKE_TOKEN,
        TEST_GITHUB_URL,
        TEST_ORGANIZATION,
    )

    # Assert
    called_endpoints = [call.args[2] for call in mock_pages.call_args_list]
    assert called_endpoints == [
        "/orgs/simpsoncorp/personal-access-tokens",
        "/orgs/simpsoncorp/personal-access-tokens/25381/repositories",
        "/orgs/simpsoncorp/personal-access-tokens/25382/repositories",
        "/orgs/simpsoncorp/credential-authorizations",
    ]
    assert all("api_version" not in call.kwargs for call in mock_pages.call_args_list)
    assert check_nodes(
        neo4j_session,
        "GitHubPersonalAccessToken",
        ["id", "token_kind", "token_name", "owner_login"],
    ) == {
        (
            f"{ORG_URL}/personal-access-tokens/25381",
            "fine_grained",
            "cartography-readonly",
            "hjsimpson",
        ),
        (
            f"{ORG_URL}/personal-access-tokens/25382",
            "fine_grained",
            "all-repos-readonly",
            "mbsimpson",
        ),
        (
            CLASSIC_PAT_ID,
            "classic",
            "hjsimpson (classic PAT)",
            "hjsimpson",
        ),
    }
    assert check_nodes(neo4j_session, "APIKey", ["id"]) >= {
        (f"{ORG_URL}/personal-access-tokens/25381",),
        (CLASSIC_PAT_ID,),
    }
    assert (
        {
            row["id"]: (
                row["source"],
                row["has_created_at"],
                row["created_at_matches"],
                row["expires_at_matches"],
                row["has_last_used_at"],
                row["last_used_at_matches"],
            )
            for row in neo4j_session.run(
                """
            MATCH (k:GitHubPersonalAccessToken)
            RETURN k.id AS id,
                k._ont_source AS source,
                k._ont_created_at IS NOT NULL AS has_created_at,
                k._ont_created_at = coalesce(
                    k.access_granted_at,
                    k.credential_authorized_at
                ) AS created_at_matches,
                k._ont_expires_at = k.expires_at AS expires_at_matches,
                k._ont_last_used_at IS NOT NULL AS has_last_used_at,
                CASE
                    WHEN coalesce(k.last_used_at, k.credential_accessed_at) IS NULL
                    THEN k._ont_last_used_at IS NULL
                    ELSE k._ont_last_used_at = coalesce(
                        k.last_used_at,
                        k.credential_accessed_at
                    )
                END AS last_used_at_matches
            """
            )
        }
        == {
            f"{ORG_URL}/personal-access-tokens/25381": (
                "github",
                True,
                True,
                True,
                True,
                True,
            ),
            f"{ORG_URL}/personal-access-tokens/25382": (
                "github",
                True,
                True,
                True,
                False,
                True,
            ),
            CLASSIC_PAT_ID: (
                "github",
                True,
                True,
                True,
                True,
                True,
            ),
        }
    )
    assert check_nodes(
        neo4j_session, "GitHubFineGrainedPersonalAccessToken", ["id"]
    ) == {
        (f"{ORG_URL}/personal-access-tokens/25381",),
        (f"{ORG_URL}/personal-access-tokens/25382",),
    }
    assert check_nodes(neo4j_session, "GitHubClassicPersonalAccessToken", ["id"]) == {
        (CLASSIC_PAT_ID,),
    }
    assert check_rels(
        neo4j_session,
        "GitHubOrganization",
        "id",
        "GitHubPersonalAccessToken",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (ORG_URL, f"{ORG_URL}/personal-access-tokens/25381"),
        (ORG_URL, f"{ORG_URL}/personal-access-tokens/25382"),
    }
    assert check_rels(
        neo4j_session,
        "GitHubOrganization",
        "id",
        "GitHubPersonalAccessToken",
        "id",
        "AUTHORIZED_CREDENTIAL",
        rel_direction_right=True,
    ) == {(ORG_URL, CLASSIC_PAT_ID)}
    assert check_rels(
        neo4j_session,
        "GitHubUser",
        "id",
        "GitHubPersonalAccessToken",
        "id",
        "OWNS",
        rel_direction_right=True,
    ) == {
        (USER_URL, f"{ORG_URL}/personal-access-tokens/25381"),
        (SECOND_USER_URL, f"{ORG_URL}/personal-access-tokens/25382"),
        (USER_URL, CLASSIC_PAT_ID),
    }
    # Canonical ontology edge: (:APIKey)-[:OWNED_BY]->(:UserAccount)
    assert check_rels(
        neo4j_session,
        "GitHubPersonalAccessToken",
        "id",
        "GitHubUser",
        "id",
        "OWNED_BY",
        rel_direction_right=True,
    ) == {
        (f"{ORG_URL}/personal-access-tokens/25381", USER_URL),
        (f"{ORG_URL}/personal-access-tokens/25382", SECOND_USER_URL),
        (CLASSIC_PAT_ID, USER_URL),
    }
    assert check_rels(
        neo4j_session,
        "GitHubPersonalAccessToken",
        "id",
        "GitHubRepository",
        "id",
        "CAN_ACCESS",
        rel_direction_right=True,
    ) == {
        (f"{ORG_URL}/personal-access-tokens/25381", REPO_URL),
        (f"{ORG_URL}/personal-access-tokens/25382", SECOND_REPO_URL),
    }


_CREDENTIAL_IDS_BY_ORG = {"simpsoncorp": 901, "simpsoncorp-labs": 902}


def _sync_orgs_authorizing_classic_pat(
    neo4j_session, update_tag, orgs, authorizing, forbidden=()
):
    def _pages(token, base_url, endpoint, result_key, **kwargs):
        org = endpoint.split("/")[2]
        if endpoint.endswith("/credential-authorizations") and org in forbidden:
            raise requests.exceptions.HTTPError(response=Mock(status_code=403))
        if endpoint.endswith("/credential-authorizations") and org in authorizing:
            return [
                {
                    **SAML_CREDENTIAL_AUTHORIZATIONS[0],
                    "credential_id": _CREDENTIAL_IDS_BY_ORG[org],
                }
            ]
        return []

    with patch(
        "cartography.intel.github.personal_access_tokens.fetch_all_rest_api_pages",
        side_effect=_pages,
    ):
        for organization in orgs:
            cartography.intel.github.personal_access_tokens.sync(
                neo4j_session,
                {"UPDATE_TAG": update_tag},
                FAKE_TOKEN,
                TEST_GITHUB_URL,
                organization,
            )


def _classic_pat_authorizations(neo4j_session):
    return {
        (row["org"], row["credential_id"])
        for row in neo4j_session.run(
            """
            MATCH (o:GitHubOrganization)-[r:AUTHORIZED_CREDENTIAL]->(t:GitHubClassicPersonalAccessToken)
            RETURN o.id AS org, r.credential_id AS credential_id
            """
        )
    }


def test_classic_pat_shared_by_two_orgs_survives_until_the_last_authorization_goes(
    neo4j_session,
):
    # Arrange
    _reset_and_seed_graph(neo4j_session)
    second_org_url = "https://github.com/simpsoncorp-labs"
    neo4j_session.run("MERGE (:GitHubOrganization {id: $id})", id=second_org_url)
    both_orgs = {TEST_ORGANIZATION, "simpsoncorp-labs"}

    # Act and assert: both organizations authorize the token.
    _sync_orgs_authorizing_classic_pat(
        neo4j_session, 1, [TEST_ORGANIZATION, "simpsoncorp-labs"], both_orgs
    )
    assert check_nodes(neo4j_session, "GitHubClassicPersonalAccessToken", ["id"]) == {
        (CLASSIC_PAT_ID,),
    }
    assert _classic_pat_authorizations(neo4j_session) == {
        (ORG_URL, 901),
        (second_org_url, 902),
    }

    # Act and assert: the first organization revokes it and syncs on its own.
    _sync_orgs_authorizing_classic_pat(
        neo4j_session, 2, [TEST_ORGANIZATION], {"simpsoncorp-labs"}
    )
    assert _classic_pat_authorizations(neo4j_session) == {(second_org_url, 902)}

    # Act and assert: GitHub refuses the second organization's inventory, which
    # is unknown rather than empty.
    _sync_orgs_authorizing_classic_pat(
        neo4j_session, 3, ["simpsoncorp-labs"], set(), forbidden={"simpsoncorp-labs"}
    )
    assert _classic_pat_authorizations(neo4j_session) == {(second_org_url, 902)}

    # Act and assert: the second organization revokes it too. The token outlives
    # each organization's sync and goes in the cleanup that runs once all have
    # synced; that cleanup spares a token loaded this run whose edge is pending.
    _sync_orgs_authorizing_classic_pat(neo4j_session, 4, ["simpsoncorp-labs"], set())
    neo4j_session.run(
        "CREATE (:GitHubPersonalAccessToken:GitHubClassicPersonalAccessToken "
        "{id: 'loaded-this-run', lastupdated: 4})"
    )
    assert check_nodes(neo4j_session, "GitHubClassicPersonalAccessToken", ["id"]) == {
        (CLASSIC_PAT_ID,),
        ("loaded-this-run",),
    }
    cartography.intel.github.personal_access_tokens.cleanup_orphaned_classic_personal_access_tokens(
        neo4j_session, {"UPDATE_TAG": 4}
    )
    assert check_nodes(neo4j_session, "GitHubClassicPersonalAccessToken", ["id"]) == {
        ("loaded-this-run",),
    }


def test_ghes_token_snapshot_links_tokens_to_their_owners_organizations(
    neo4j_session,
):
    # Arrange
    neo4j_session.run("MATCH (n:GitHubPersonalAccessToken) DETACH DELETE n")
    org_url = f"{GHES_SERVER_URL}/springfield"
    owner_url = f"{GHES_SERVER_URL}/hjsimpson"
    neo4j_session.run(
        "MERGE (:GitHubOrganization {id: $org_url}) MERGE (:GitHubUser {id: $owner_url})",
        org_url=org_url,
        owner_url=owner_url,
    )
    org_members = {org_url: {owner_url}}
    token_url = f"{GHES_SERVER_URL}/classic-personal-access-tokens"

    # Act
    cartography.intel.github.personal_access_token_snapshots.sync(
        neo4j_session,
        {GHES_SERVER_URL: GHES_TOKEN_SNAPSHOT},
        org_members,
        {"UPDATE_TAG": 1},
    )

    # Assert: both tokens load, and only the member's token reaches the
    # organization, where the classic PAT rule can see it.
    assert check_nodes(
        neo4j_session,
        "GitHubClassicPersonalAccessToken",
        ["id", "token_id", "token_name", "owner_login"],
    ) == {
        (f"{token_url}/501", 501, "release automation", "hjsimpson"),
        (f"{token_url}/502", 502, "outsider (classic PAT)", "outsider"),
    }
    assert check_rels(
        neo4j_session,
        "GitHubOrganization",
        "id",
        "GitHubPersonalAccessToken",
        "id",
        "AUTHORIZED_CREDENTIAL",
    ) == {(org_url, f"{token_url}/501")}
    assert check_rels(
        neo4j_session,
        "GitHubUser",
        "id",
        "GitHubPersonalAccessToken",
        "id",
        "OWNS",
    ) == {(owner_url, f"{token_url}/501")}

    # Act: the token is revoked, so the next snapshot omits it.
    revoked = {**GHES_TOKEN_SNAPSHOT, "personal_access_tokens": []}
    cartography.intel.github.personal_access_token_snapshots.sync(
        neo4j_session,
        {GHES_SERVER_URL: revoked},
        org_members,
        {"UPDATE_TAG": 2},
    )
    cartography.intel.github.personal_access_tokens.cleanup_orphaned_classic_personal_access_tokens(
        neo4j_session, {"UPDATE_TAG": 2}
    )

    # Assert
    assert (
        check_nodes(neo4j_session, "GitHubClassicPersonalAccessToken", ["id"]) == set()
    )
