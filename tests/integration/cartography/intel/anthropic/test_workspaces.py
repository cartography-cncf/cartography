from unittest.mock import patch

import pytest
import requests
import responses

import cartography.intel.anthropic.apikeys
import cartography.intel.anthropic.users
import cartography.intel.anthropic.workspaces
import tests.data.anthropic.apikeys
import tests.data.anthropic.workspaces
from tests.integration.cartography.intel.anthropic.test_users import (
    _ensure_local_neo4j_has_test_users,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "8834c225-ea27-405a-aea9-5ed5f07f4858"


def _ensure_local_neo4j_has_test_workspaces(neo4j_session):
    cartography.intel.anthropic.workspaces.load_workspaces(
        neo4j_session,
        tests.data.anthropic.workspaces.ANTHROPIC_WORKSPACES,
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.anthropic.workspaces,
    "get_workspace_users",
    return_value=tests.data.anthropic.workspaces.ANTHROPIC_WORKSPACES_MEMBERS,
)
@patch.object(
    cartography.intel.anthropic.workspaces,
    "get",
    return_value=(
        TEST_ORG_ID,
        tests.data.anthropic.workspaces.ANTHROPIC_WORKSPACES,
        True,
    ),
)
def test_load_anthropic_workspaces(mock_api, mock_api_members, neo4j_session):
    """
    Ensure that workspaces actually get loaded
    """

    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": "https://api.anthropic.com/v1",
    }
    _ensure_local_neo4j_has_test_users(neo4j_session)

    # Act
    cartography.intel.anthropic.workspaces.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
    )

    # Assert Workspaces exist
    expected_nodes = {
        (
            "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
            "Springfield Nuclear Power Plant",
        ),
    }
    assert (
        check_nodes(neo4j_session, "AnthropicWorkspace", ["id", "name"])
        == expected_nodes
    )
    assert check_nodes(
        neo4j_session,
        "AnthropicWorkspace",
        [
            "id",
            "workspace_geo",
            "default_inference_geo",
            "external_key_id",
            "human_review",
            "safeguards_storage",
            "safeguards_external_storage_id",
            "transcripts_storage",
        ],
    ) == {
        (
            "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
            "us",
            "us",
            "ekey_01SDCCSbTxrXDpWc1phhtcfK",
            "disabled",
            "external",
            "estrg_01SDCCSbTxrXDpWc1phhtcfK",
            "internal",
        ),
    }
    assert neo4j_session.run(
        "MATCH (w:AnthropicWorkspace) RETURN w.allowed_inference_geos AS geos",
    ).single()["geos"] == ["us"]

    # Assert workspaces are linked to the correct org
    expected_rels = {
        ("wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ", TEST_ORG_ID),
    }
    assert (
        check_rels(
            neo4j_session,
            "AnthropicWorkspace",
            "id",
            "AnthropicOrganization",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        )
        == expected_rels
    )

    # Assert workspaces are linked to the correct users
    expected_rels = {
        (
            f"{TEST_ORG_ID}/user_EneequohSheesh3Ohtaefu8we2aite",
            "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        ),
        (
            f"{TEST_ORG_ID}/user_Oov3aYewo6ZuoGh8thaiV1uNoy1aXe",
            "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "AnthropicUser",
            "id",
            "AnthropicWorkspace",
            "id",
            "MEMBER_OF",
            rel_direction_right=True,
        )
        == expected_rels
    )
    expected_rels = {
        (
            f"{TEST_ORG_ID}/user_EneequohSheesh3Ohtaefu8we2aite",
            "wrkspc_01JwQvzr7rXLA5AGx3HKfFUJ",
        )
    }
    assert (
        check_rels(
            neo4j_session,
            "AnthropicUser",
            "id",
            "AnthropicWorkspace",
            "id",
            "ADMIN_OF",
            rel_direction_right=True,
        )
        == expected_rels
    )


ORGANIZATIONS_URL = "https://api.anthropic.com/v1/organizations/workspaces"
TOKEN_URL = "https://api.anthropic.com/v1/oauth/token"
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG + 1,
    "BASE_URL": "https://api.anthropic.com/v1",
    "ORG_ID": TEST_ORG_ID,
}


def _http_error(status_code: int, url: str) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    response.url = url
    return requests.HTTPError(response=response)


def _ensure_local_neo4j_has_test_apikeys(neo4j_session):
    cartography.intel.anthropic.apikeys.load_apikeys(
        neo4j_session,
        tests.data.anthropic.apikeys.ANTHROPIC_APIKEYS,
        TEST_ORG_ID,
        TEST_UPDATE_TAG,
    )


@pytest.mark.parametrize(
    ("module", "seed", "label", "ids"),
    [
        (
            cartography.intel.anthropic.workspaces,
            _ensure_local_neo4j_has_test_workspaces,
            "AnthropicWorkspace",
            {(w["id"],) for w in tests.data.anthropic.workspaces.ANTHROPIC_WORKSPACES},
        ),
        (
            cartography.intel.anthropic.apikeys,
            _ensure_local_neo4j_has_test_apikeys,
            "AnthropicApiKey",
            {(k["id"],) for k in tests.data.anthropic.apikeys.ANTHROPIC_APIKEYS},
        ),
    ],
)
@pytest.mark.parametrize("status_code", [403, 404])
def test_sync_skips_endpoints_an_enterprise_org_lacks(
    module, seed, label, ids, status_code, neo4j_session
):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _ensure_local_neo4j_has_test_users(neo4j_session)
    seed(neo4j_session)

    with patch.object(
        module, "get", side_effect=_http_error(status_code, ORGANIZATIONS_URL)
    ):
        module.sync(neo4j_session, requests.Session(), dict(COMMON_JOB_PARAMETERS))

    assert check_nodes(neo4j_session, label, ["id"]) == ids


@pytest.mark.parametrize(
    ("status_code", "url"),
    [(401, ORGANIZATIONS_URL), (403, TOKEN_URL)],
)
def test_sync_raises_when_the_credential_is_rejected(status_code, url, neo4j_session):
    with (
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get",
            side_effect=_http_error(status_code, url),
        ),
        pytest.raises(requests.HTTPError),
    ):
        cartography.intel.anthropic.workspaces.sync(
            neo4j_session, requests.Session(), dict(COMMON_JOB_PARAMETERS)
        )


ORG_A_ID = "org-a-0000-0000-0000-000000000001"
ORG_B_ID = "org-b-0000-0000-0000-000000000002"


def _make_user(user_id: str, email: str) -> dict:
    return {
        "id": user_id,
        "type": "user",
        "email": email,
        "name": email.split("@")[0],
        "role": "developer",
        "added_at": "2024-10-30T23:58:27.427722Z",
    }


def _make_workspace(workspace_id: str, name: str, **extra) -> dict:
    return {
        "id": workspace_id,
        "type": "workspace",
        "name": name,
        "created_at": "2024-10-30T23:58:27.427722Z",
        "archived_at": None,
        "display_color": "#6C5BB9",
        **extra,
    }


def _seed_two_orgs(neo4j_session) -> None:
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    cartography.intel.anthropic.users.load_users(
        neo4j_session,
        cartography.intel.anthropic.users.transform(
            [
                _make_user("user_a1", "a1@orga.example"),
                _make_user("user_a2", "a2@orga.example"),
            ],
            ORG_A_ID,
        ),
        ORG_A_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.anthropic.users.load_users(
        neo4j_session,
        cartography.intel.anthropic.users.transform(
            [
                _make_user("user_b1", "b1@orgb.example"),
                _make_user("user_b2", "b2@orgb.example"),
            ],
            ORG_B_ID,
        ),
        ORG_B_ID,
        TEST_UPDATE_TAG,
    )

    org_a_workspaces = [_make_workspace("wrkspc_a1", "Org A Primary")]
    org_b_workspaces = [
        _make_workspace("wrkspc_b1", "Org B Primary"),
        _make_workspace("wrkspc_b2", "Org B Stale"),
    ]
    members_by_workspace = {
        "wrkspc_a1": [
            {
                "type": "workspace_member",
                "user_id": "user_a1",
                "workspace_id": "wrkspc_a1",
                "workspace_role": "workspace_admin",
            },
            {
                "type": "workspace_member",
                "user_id": "user_a2",
                "workspace_id": "wrkspc_a1",
                "workspace_role": "workspace_user",
            },
        ],
        "wrkspc_b1": [
            {
                "type": "workspace_member",
                "user_id": "user_b1",
                "workspace_id": "wrkspc_b1",
                "workspace_role": "workspace_admin",
            },
            {
                "type": "workspace_member",
                "user_id": "user_b2",
                "workspace_id": "wrkspc_b1",
                "workspace_role": "workspace_admin",
            },
        ],
        "wrkspc_b2": [
            {
                "type": "workspace_member",
                "user_id": "user_b2",
                "workspace_id": "wrkspc_b2",
                "workspace_role": "workspace_user",
            },
        ],
    }

    for org_id, workspaces in [
        (ORG_A_ID, org_a_workspaces),
        (ORG_B_ID, org_b_workspaces),
    ]:
        with (
            patch.object(
                cartography.intel.anthropic.workspaces,
                "get",
                return_value=(org_id, workspaces, True),
            ),
            patch.object(
                cartography.intel.anthropic.workspaces,
                "get_workspace_users",
                side_effect=lambda _session, _base, ws_id: members_by_workspace[ws_id],
            ),
        ):
            cartography.intel.anthropic.workspaces.sync(
                neo4j_session,
                requests.Session(),
                {
                    "UPDATE_TAG": TEST_UPDATE_TAG,
                    "BASE_URL": "https://api.anthropic.com/v1",
                },
            )


def test_load_anthropic_workspaces_cmek_user_profile_and_efs_variants(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _ensure_local_neo4j_has_test_users(neo4j_session)

    workspaces = [
        _make_workspace(
            "wrkspc_cmek_efs",
            "CMEK + EFS",
            data_residency={
                "allowed_inference_geos": ["us"],
                "default_inference_geo": "us",
                "workspace_geo": "us",
            },
            external_key_id="ekey_cmek_1",
            user_profile_id="uprof_1",
            inference_data_privacy={
                "human_review": {"type": "enabled"},
                "safeguards_storage": {
                    "type": "external",
                    "external_storage_id": "estrg_sg_1",
                },
                "transcripts_storage": {
                    "type": "external",
                    "external_storage_id": "estrg_tr_1",
                },
            },
        ),
        _make_workspace(
            "wrkspc_missing_efs",
            "Missing EFS",
            data_residency={
                "allowed_inference_geos": "unrestricted",
                "default_inference_geo": "global",
                "workspace_geo": "us",
            },
            external_key_id=None,
            user_profile_id=None,
        ),
        _make_workspace(
            "wrkspc_false_null_efs",
            "False and Null EFS",
            data_residency=None,
            inference_data_privacy={
                "human_review": False,
                "safeguards_storage": None,
                "transcripts_storage": {"type": "internal"},
            },
        ),
    ]

    with (
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get",
            return_value=(TEST_ORG_ID, workspaces, True),
        ),
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get_workspace_users",
            return_value=[],
        ),
    ):
        cartography.intel.anthropic.workspaces.sync(
            neo4j_session,
            requests.Session(),
            {
                "UPDATE_TAG": TEST_UPDATE_TAG,
                "BASE_URL": "https://api.anthropic.com/v1",
            },
        )

    assert check_nodes(
        neo4j_session,
        "AnthropicWorkspace",
        [
            "id",
            "workspace_geo",
            "default_inference_geo",
            "external_key_id",
            "user_profile_id",
            "human_review",
            "safeguards_storage",
            "safeguards_external_storage_id",
            "transcripts_storage",
            "transcripts_external_storage_id",
        ],
    ) == {
        (
            "wrkspc_cmek_efs",
            "us",
            "us",
            "ekey_cmek_1",
            "uprof_1",
            "enabled",
            "external",
            "estrg_sg_1",
            "external",
            "estrg_tr_1",
        ),
        (
            "wrkspc_missing_efs",
            "us",
            "global",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
        (
            "wrkspc_false_null_efs",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "internal",
            None,
        ),
    }

    geos_by_id = {
        row["id"]: row["geos"]
        for row in neo4j_session.run(
            "MATCH (w:AnthropicWorkspace) RETURN w.id AS id, w.allowed_inference_geos AS geos"
        )
    }
    assert geos_by_id == {
        "wrkspc_cmek_efs": ["us"],
        "wrkspc_missing_efs": ["unrestricted"],
        "wrkspc_false_null_efs": None,
    }


@pytest.mark.parametrize("beta_rejected", [True, False])
@responses.activate
def test_resync_updates_privacy_only_after_beta_read(neo4j_session, beta_rejected):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    privacy = {
        "human_review": {"type": "enabled"},
        "safeguards_storage": {"type": "external", "external_storage_id": "sg"},
        "transcripts_storage": {"type": "external", "external_storage_id": "tr"},
    }
    workspace = _make_workspace("w1", "Original", inference_data_privacy=privacy)
    headers = {"anthropic-organization-id": TEST_ORG_ID}
    responses.get(
        ORGANIZATIONS_URL,
        json={"data": [workspace], "has_more": False},
        headers=headers,
    )
    responses.get(
        f"{ORGANIZATIONS_URL}/w1/members", json={"data": [], "has_more": False}
    )
    params = {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": TEST_UPDATE_TAG}
    with requests.Session() as session:
        cartography.intel.anthropic.workspaces.sync(neo4j_session, session, params)
        if beta_rejected:
            beta = cartography.intel.anthropic.workspaces.EFS_BETA
            responses.get(
                ORGANIZATIONS_URL,
                status=400,
                json={
                    "type": "error",
                    "error": {
                        "type": "invalid_request_error",
                        "message": f"Unexpected value(s) `{beta}` for the `anthropic-beta` header.",
                    },
                },
            )
        responses.get(
            ORGANIZATIONS_URL,
            json={
                "data": [_make_workspace("w1", "Renamed")],
                "has_more": False,
            },
            headers=headers,
        )

        # Act
        cartography.intel.anthropic.workspaces.sync(
            neo4j_session, session, {**params, "UPDATE_TAG": TEST_UPDATE_TAG + 1}
        )

    # Assert
    expected = (
        ("enabled", "external", "sg", "external", "tr")
        if beta_rejected
        else (None,) * 5
    )
    assert check_nodes(
        neo4j_session,
        "AnthropicWorkspace",
        [
            "name",
            "lastupdated",
            "human_review",
            "safeguards_storage",
            "safeguards_external_storage_id",
            "transcripts_storage",
            "transcripts_external_storage_id",
        ],
    ) == {("Renamed", TEST_UPDATE_TAG + 1, *expected)}


@pytest.mark.parametrize(
    ("org_a_error", "expects_raise"),
    [
        (requests.ReadTimeout("timed out"), True),
        (_http_error(500, ORGANIZATIONS_URL), True),
        (_http_error(403, ORGANIZATIONS_URL), False),
        (_http_error(404, ORGANIZATIONS_URL), False),
    ],
)
def test_two_org_resync_preserves_edges_on_org_failure_and_cleans_stale_on_success(
    org_a_error, expects_raise, neo4j_session
):
    _seed_two_orgs(neo4j_session)
    next_tag = TEST_UPDATE_TAG + 1

    with (
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get",
            return_value=(
                ORG_B_ID,
                [_make_workspace("wrkspc_b1", "Org B Primary")],
                True,
            ),
        ),
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get_workspace_users",
            return_value=[
                {
                    "type": "workspace_member",
                    "user_id": "user_b1",
                    "workspace_id": "wrkspc_b1",
                    "workspace_role": "workspace_admin",
                }
            ],
        ),
    ):
        cartography.intel.anthropic.workspaces.sync(
            neo4j_session,
            requests.Session(),
            {"UPDATE_TAG": next_tag, "BASE_URL": "https://api.anthropic.com/v1"},
        )

    with patch.object(
        cartography.intel.anthropic.workspaces,
        "get",
        side_effect=org_a_error,
    ):
        if expects_raise:
            with pytest.raises(requests.RequestException):
                cartography.intel.anthropic.workspaces.sync(
                    neo4j_session,
                    requests.Session(),
                    {
                        "UPDATE_TAG": next_tag,
                        "BASE_URL": "https://api.anthropic.com/v1",
                    },
                )
        else:
            result = cartography.intel.anthropic.workspaces.sync(
                neo4j_session,
                requests.Session(),
                {"UPDATE_TAG": next_tag, "BASE_URL": "https://api.anthropic.com/v1"},
            )
            assert result == []

    assert check_nodes(neo4j_session, "AnthropicWorkspace", ["id"]) == {
        ("wrkspc_a1",),
        ("wrkspc_b1",),
    }
    assert check_rels(
        neo4j_session,
        "AnthropicWorkspace",
        "id",
        "AnthropicOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("wrkspc_a1", ORG_A_ID),
        ("wrkspc_b1", ORG_B_ID),
    }
    assert check_rels(
        neo4j_session,
        "AnthropicUser",
        "user_id",
        "AnthropicWorkspace",
        "id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        ("user_a1", "wrkspc_a1"),
        ("user_a2", "wrkspc_a1"),
        ("user_b1", "wrkspc_b1"),
    }
    assert check_rels(
        neo4j_session,
        "AnthropicUser",
        "user_id",
        "AnthropicWorkspace",
        "id",
        "ADMIN_OF",
        rel_direction_right=True,
    ) == {
        ("user_a1", "wrkspc_a1"),
        ("user_b1", "wrkspc_b1"),
    }


def test_two_org_resync_preserves_edges_when_member_read_fails(neo4j_session):
    _seed_two_orgs(neo4j_session)
    next_tag = TEST_UPDATE_TAG + 1

    with (
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get",
            return_value=(
                ORG_A_ID,
                [_make_workspace("wrkspc_a1", "Org A Primary")],
                True,
            ),
        ),
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get_workspace_users",
            side_effect=requests.ReadTimeout("members timeout"),
        ),
        pytest.raises(requests.ReadTimeout),
    ):
        cartography.intel.anthropic.workspaces.sync(
            neo4j_session,
            requests.Session(),
            {"UPDATE_TAG": next_tag, "BASE_URL": "https://api.anthropic.com/v1"},
        )

    assert check_rels(
        neo4j_session,
        "AnthropicWorkspace",
        "id",
        "AnthropicOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("wrkspc_a1", ORG_A_ID),
        ("wrkspc_b1", ORG_B_ID),
        ("wrkspc_b2", ORG_B_ID),
    }
    assert check_rels(
        neo4j_session,
        "AnthropicUser",
        "user_id",
        "AnthropicWorkspace",
        "id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        ("user_a1", "wrkspc_a1"),
        ("user_a2", "wrkspc_a1"),
        ("user_b1", "wrkspc_b1"),
        ("user_b2", "wrkspc_b1"),
        ("user_b2", "wrkspc_b2"),
    }
    assert check_rels(
        neo4j_session,
        "AnthropicUser",
        "user_id",
        "AnthropicWorkspace",
        "id",
        "ADMIN_OF",
        rel_direction_right=True,
    ) == {
        ("user_a1", "wrkspc_a1"),
        ("user_b1", "wrkspc_b1"),
        ("user_b2", "wrkspc_b1"),
    }


@pytest.mark.parametrize(
    "pages",
    [
        [{"has_more": False}],
        [
            {
                "data": [_make_workspace("wrkspc_a1", "Incomplete update")],
                "has_more": True,
                "last_id": "wrkspc_a1",
            },
            {"data": []},
        ],
        [{"data": [], "has_more": False}],
    ],
    ids=["missing-data", "truncated-second-page", "complete-empty"],
)
@responses.activate
def test_two_org_resync_only_cleans_up_after_complete_listing(pages, neo4j_session):
    # Arrange
    _seed_two_orgs(neo4j_session)
    for payload in pages:
        responses.get(
            ORGANIZATIONS_URL,
            json=payload,
            headers={"anthropic-organization-id": ORG_A_ID},
        )
    complete = pages[-1] == {"data": [], "has_more": False}
    common_job_parameters = {**COMMON_JOB_PARAMETERS, "ORG_ID": ORG_A_ID}

    # Act
    with requests.Session() as api_session:
        if complete:
            cartography.intel.anthropic.workspaces.sync(
                neo4j_session, api_session, common_job_parameters
            )
        else:
            with pytest.raises(ValueError, match="invalid page"):
                cartography.intel.anthropic.workspaces.sync(
                    neo4j_session, api_session, common_job_parameters
                )

    # Assert
    assert check_nodes(
        neo4j_session, "AnthropicWorkspace", ["id", "name", "lastupdated"]
    ) == {
        ("wrkspc_b1", "Org B Primary", TEST_UPDATE_TAG),
        ("wrkspc_b2", "Org B Stale", TEST_UPDATE_TAG),
    } | (
        set() if complete else {("wrkspc_a1", "Org A Primary", TEST_UPDATE_TAG)}
    )
    assert check_rels(
        neo4j_session,
        "AnthropicWorkspace",
        "id",
        "AnthropicOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("wrkspc_b1", ORG_B_ID),
        ("wrkspc_b2", ORG_B_ID),
    } | (
        set() if complete else {("wrkspc_a1", ORG_A_ID)}
    )
    assert check_rels(
        neo4j_session,
        "AnthropicUser",
        "user_id",
        "AnthropicWorkspace",
        "id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        ("user_b1", "wrkspc_b1"),
        ("user_b2", "wrkspc_b1"),
        ("user_b2", "wrkspc_b2"),
    } | (
        set() if complete else {("user_a1", "wrkspc_a1"), ("user_a2", "wrkspc_a1")}
    )


@responses.activate
def test_each_organization_holds_its_own_user_node(neo4j_session):
    # Arrange: one user belongs to both organizations, with a different role in each.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    org_a_user = {
        **_make_user("user_shared", "shared@example.com"),
        "role": "admin",
        "added_at": "2024-01-01T00:00:00Z",
    }
    org_b_user = {
        **_make_user("user_shared", "shared@example.com"),
        "role": "user",
        "added_at": "2025-01-01T00:00:00Z",
    }
    query = """
        MATCH (u:AnthropicUser {user_id: 'user_shared'})
        OPTIONAL MATCH (org:AnthropicOrganization)-[:RESOURCE]->(u)
        OPTIONAL MATCH (u)-[:MEMBER_OF]->(member:AnthropicWorkspace)
        OPTIONAL MATCH (u)-[:ADMIN_OF]->(admin:AnthropicWorkspace)
        RETURN u.id, org.id, u.role, u.added_at, member.id, admin.id ORDER BY u.id
    """

    def member(workspace_id, workspace_role):
        return {
            "type": "workspace_member",
            "user_id": "user_shared",
            "workspace_id": workspace_id,
            "workspace_role": workspace_role,
        }

    def sync(org_id, workspace_id, users, members, tag):
        # Each organization's admin key gets its organization ID back in a response header.
        responses.reset()
        headers = {"anthropic-organization-id": org_id}
        responses.get(
            "https://api.anthropic.com/v1/organizations/users",
            json={"data": users, "has_more": False},
            headers=headers,
        )
        responses.get(
            ORGANIZATIONS_URL,
            json={
                "data": [_make_workspace(workspace_id, workspace_id)],
                "has_more": False,
            },
            headers=headers,
        )
        responses.get(
            f"{ORGANIZATIONS_URL}/{workspace_id}/members",
            json={"data": members, "has_more": False},
            headers=headers,
        )
        params = {"UPDATE_TAG": tag, "BASE_URL": "https://api.anthropic.com/v1"}
        with requests.Session() as api_session:
            cartography.intel.anthropic.users.sync(neo4j_session, api_session, params)
            cartography.intel.anthropic.workspaces.sync(
                neo4j_session, api_session, params
            )

    # Act: each organization syncs on its own, with its own update tag.
    sync(
        ORG_A_ID,
        "wrkspc_a1",
        [org_a_user],
        [member("wrkspc_a1", "workspace_admin")],
        1,
    )
    sync(
        ORG_B_ID,
        "wrkspc_b1",
        [org_b_user],
        [member("wrkspc_b1", "workspace_user")],
        2,
    )

    # Assert: each organization holds its own node with its own role and workspaces.
    assert neo4j_session.run(query).values() == [
        [
            f"{ORG_A_ID}/user_shared",
            ORG_A_ID,
            "admin",
            "2024-01-01T00:00:00Z",
            "wrkspc_a1",
            "wrkspc_a1",
        ],
        [
            f"{ORG_B_ID}/user_shared",
            ORG_B_ID,
            "user",
            "2025-01-01T00:00:00Z",
            "wrkspc_b1",
            None,
        ],
    ]

    # Act and assert: dropping the user from one organization deletes only that organization's node.
    sync(ORG_A_ID, "wrkspc_a1", [], [], 3)
    assert neo4j_session.run(query).values() == [
        [
            f"{ORG_B_ID}/user_shared",
            ORG_B_ID,
            "user",
            "2025-01-01T00:00:00Z",
            "wrkspc_b1",
            None,
        ],
    ]
