from typing import Any
from unittest.mock import call
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.baseten.apikeys
import cartography.intel.baseten.environment_groups
import cartography.intel.baseten.models
import cartography.intel.baseten.organization
import cartography.intel.baseten.secrets
import cartography.intel.baseten.users
from cartography.config import Config
from cartography.intel.baseten import start_baseten_ingestion
from cartography.intel.baseten.util import paginated_get
from cartography.intel.baseten.util import TIMEOUT
from tests.data.baseten.apikeys import BASETEN_API_KEYS
from tests.data.baseten.environment_groups import BASETEN_ENVIRONMENT_GROUPS_BY_TEAM
from tests.data.baseten.organization import BASETEN_ORGANIZATION

BASE_URL = "https://api.baseten.co"


def _session(bodies: dict[tuple[str, str | None], dict[str, Any]]) -> MagicMock:
    """Build a fake requests session that answers GETs by (URL, cursor)."""

    def get(url: str, params: dict[str, Any] | None = None, timeout=None):
        response = MagicMock(spec=requests.Response)
        response.json.return_value = bodies[(url, (params or {}).get("cursor"))]
        response.raise_for_status.return_value = None
        return response

    session = MagicMock(spec=requests.Session)
    session.get.side_effect = get
    return session


def test_paginated_get_follows_cursor():
    # Arrange
    url = f"{BASE_URL}/v1/users"
    session = _session(
        {
            (url, None): {
                "items": [{"user_id": "u1"}],
                "pagination": {"has_more": True, "cursor": "c1"},
            },
            (url, "c1"): {
                "items": [{"user_id": "u2"}],
                "pagination": {"has_more": False, "cursor": None},
            },
        },
    )

    # Act
    result = paginated_get(session, url)

    # Assert
    assert result == [{"user_id": "u1"}, {"user_id": "u2"}]


@pytest.mark.parametrize("pagination", [None, {}, {"has_more": "false"}])
def test_paginated_get_rejects_partial_page_without_valid_pagination(pagination):
    # Arrange
    url = f"{BASE_URL}/v1/users"
    second_page = {"items": [{"user_id": "u2"}]}
    if pagination is not None:
        second_page["pagination"] = pagination
    session = _session(
        {
            (url, None): {
                "items": [{"user_id": "u1"}],
                "pagination": {"has_more": True, "cursor": "c1"},
            },
            (url, "c1"): second_page,
        },
    )

    # Act and assert
    with pytest.raises(ValueError, match="invalid paginated response"):
        paginated_get(session, url)


@pytest.mark.parametrize(
    "pagination", [{"has_more": True}, {"has_more": True, "cursor": ""}]
)
def test_paginated_get_rejects_missing_cursor(pagination):
    # Arrange
    url = f"{BASE_URL}/v1/users"
    session = _session({(url, None): {"items": [], "pagination": pagination}})

    # Act and assert
    with pytest.raises(ValueError, match="without a valid cursor"):
        paginated_get(session, url)


def test_paginated_get_rejects_cursor_cycles():
    # Arrange
    url = f"{BASE_URL}/v1/users"
    session = _session(
        {
            (url, current): {
                "items": [],
                "pagination": {"has_more": True, "cursor": next_cursor},
            }
            for current, next_cursor in [(None, "c1"), ("c1", "c2"), ("c2", "c1")]
        },
    )
    # Bound the requests so a regression fails instead of hanging the test.
    session.get.side_effect = iter(
        [
            session.get.side_effect(url, {"cursor": cursor})
            for cursor in (None, "c1", "c2")
        ],
    )

    # Act and assert
    with pytest.raises(ValueError, match="repeated cursor"):
        paginated_get(session, url)


def test_environment_groups_get_reads_each_team():
    # Arrange
    default_url = f"{BASE_URL}/v1/teams/team_default01/environment_groups"
    research_url = f"{BASE_URL}/v1/teams/team_research01/environment_groups"
    default, research = (
        BASETEN_ENVIRONMENT_GROUPS_BY_TEAM[team_id]
        for team_id in ("team_default01", "team_research01")
    )
    session = _session(
        {
            (default_url, None): {
                "items": default["items"][:1],
                "pagination": {"has_more": True, "cursor": "next-page"},
            },
            (default_url, "next-page"): {
                "items": default["items"][1:],
                "pagination": default["pagination"],
            },
            (research_url, None): research,
        },
    )

    # Act
    groups = cartography.intel.baseten.environment_groups.get(
        session,
        BASE_URL,
        ["team_default01", "team_research01"],
    )

    # Assert
    assert [group["name"] for group in groups] == ["production", "staging"]
    assert session.get.call_args_list == [
        call(default_url, params={}, timeout=TIMEOUT),
        call(default_url, params={"cursor": "next-page"}, timeout=TIMEOUT),
        call(research_url, params={}, timeout=TIMEOUT),
    ]


def test_secrets_get_and_transform_attach_team_id():
    # Arrange
    session = _session(
        {
            (f"{BASE_URL}/v1/teams/team_a/secrets", None): {
                "secrets": [{"id": "s1", "name": "one", "team_name": "A"}],
            },
            (f"{BASE_URL}/v1/teams/team_b/secrets", None): {
                "secrets": [{"id": "s2", "name": "two", "team_name": "B"}],
            },
        },
    )

    # Act
    secrets = cartography.intel.baseten.secrets.transform(
        cartography.intel.baseten.secrets.get(
            session,
            BASE_URL,
            [{"id": "team_a"}, {"id": "team_b"}],
        ),
    )

    # Assert
    assert secrets == [
        {"id": "s1", "name": "one", "team_name": "A", "team_id": "team_a"},
        {"id": "s2", "name": "two", "team_name": "B", "team_id": "team_b"},
    ]


def test_transform_organization_omits_external_id():
    # Act
    organization = cartography.intel.baseten.organization.transform(
        BASETEN_ORGANIZATION,
    )

    # Assert
    assert organization["aws_assume_role_enabled"] is True
    assert "ext-springfield" not in organization.values()


def test_transform_organization_without_aws_assume_role():
    # Act
    organization = cartography.intel.baseten.organization.transform(
        {**BASETEN_ORGANIZATION, "aws_assume_role": None},
    )

    # Assert
    assert organization["aws_assume_role_enabled"] is False
    assert organization["aws_assume_role_baseten_role_arn"] is None


@pytest.mark.parametrize("record", [{}, {"org_id": ""}, {"org_id": 123}])
def test_transform_organization_rejects_invalid_id(record):
    # Act and assert
    with pytest.raises(ValueError, match="non-empty org_id"):
        cartography.intel.baseten.organization.transform(record)


@pytest.mark.parametrize("record", [{}, {"id": ""}, {"id": 123}])
def test_transform_models_rejects_invalid_id(record):
    # Act and assert
    with pytest.raises(ValueError, match="non-empty id"):
        cartography.intel.baseten.models.transform([record], {})


def test_transform_apikeys_resolves_team_and_owner():
    # Act
    apikeys = cartography.intel.baseten.apikeys.transform(
        BASETEN_API_KEYS["keys"],
        {"Default": "team_default01"},
        [],
    )

    # Assert
    by_prefix = {apikey["prefix"]: apikey for apikey in apikeys}
    assert by_prefix["abCD1234"]["owner_user_id"] == "user_homer01"
    assert by_prefix["abCD1234"]["team_id"] is None
    assert by_prefix["efGH5678"]["team_id"] == "team_default01"
    # A team the API key can't see stays unlinked rather than guessed.
    assert by_prefix["ijKL9012"]["team_id"] is None


@pytest.mark.parametrize(
    ("key_type", "model_ids", "expected"),
    [
        ("WORKSPACE_MANAGE_ALL", None, ["m1", "m2"]),
        ("WORKSPACE_INVOKE", None, ["m1", "m2"]),
        ("WORKSPACE_EXPORT_METRICS", None, ["m1", "m2"]),
        ("WORKSPACE_INVOKE", ["m2"], ["m2"]),
        ("WORKSPACE_INVOKE", [], []),
        ("WORKSPACE_MANAGE_API_KEYS", None, None),
    ],
)
def test_transform_apikeys_model_scope(key_type, model_ids, expected):
    # Arrange
    keys = [
        {"prefix": "test", "type": key_type, "team_name": "A", "model_ids": model_ids}
    ]
    models = [
        {"id": "m1", "team_id": "team_a"},
        {"id": "m2", "team_id": "team_a"},
        {"id": "m3", "team_id": "team_b"},
        {"id": "m4", "team_id": None},
    ]

    # Act
    result = cartography.intel.baseten.apikeys.transform(keys, {"A": "team_a"}, models)

    # Assert
    assert result[0]["model_ids"] == expected


def test_start_baseten_ingestion_skips_without_api_key():
    # Arrange
    neo4j_session = MagicMock()
    config = Config(neo4j_uri="bolt://localhost:7687", update_tag=1)

    # Act
    start_baseten_ingestion(neo4j_session, config)

    # Assert
    neo4j_session.run.assert_not_called()


@pytest.mark.parametrize(
    ("subject_type", "granted_via", "team_id", "role", "allowed"),
    [
        ("USER", "MEMBERSHIP", None, "Admin", True),
        ("USER", "MEMBERSHIP", "team_a", "Admin", False),
        ("USER", "MEMBERSHIP", None, "Member", False),
        ("USER", "ASSIGNMENT", None, "Admin", False),
        ("SERVICE_ACCOUNT", "MEMBERSHIP", None, "Admin", False),
    ],
)
def test_require_organization_admin(subject_type, granted_via, team_id, role, allowed):
    # Arrange
    url = f"{BASE_URL}/v1/users/me/access"
    session = _session(
        {
            (url, None): {
                "subject_type": subject_type,
                "assignments": [
                    {"granted_via": granted_via, "team_id": team_id, "role_name": role},
                ],
            },
        },
    )

    # Act and assert
    if allowed:
        cartography.intel.baseten.users.require_organization_admin(session, BASE_URL)
    else:
        with pytest.raises(PermissionError, match="organization Admin"):
            cartography.intel.baseten.users.require_organization_admin(
                session, BASE_URL
            )


def test_start_baseten_ingestion_stops_on_limited_access():
    # Arrange
    url = f"{BASE_URL}/v1/users/me/access"
    session = _session({(url, None): {"subject_type": "USER", "assignments": []}})
    session.__enter__.return_value = session
    session.headers = {}
    neo4j_session = MagicMock()
    config = Config(
        neo4j_uri="bolt://localhost:7687", update_tag=1, baseten_api_key="test-key"
    )

    # Act
    with (
        patch("cartography.intel.baseten.requests.session", return_value=session),
        pytest.raises(PermissionError, match="organization Admin"),
    ):
        start_baseten_ingestion(neo4j_session, config)

    # Assert
    session.get.assert_called_once_with(url, params=None, timeout=TIMEOUT)
    assert neo4j_session.mock_calls == []
