from unittest.mock import Mock

import pytest
import requests

from cartography.intel.devin import validate_api_url
from cartography.intel.devin.git import transform_grants
from cartography.intel.devin.members import transform_memberships
from cartography.intel.devin.util import get_pages


def response(payload, status=200):
    result = Mock(spec=requests.Response)
    result.status_code = status
    result.json.return_value = payload
    return result


def test_get_pages_passes_opaque_cursor_without_redirects():
    # Arrange
    url = "https://api.example.invalid/v3/enterprise/organizations"
    api = Mock(spec=requests.Session)
    api.get.side_effect = [
        response(
            {"items": [{"org_id": "a"}], "has_next_page": True, "end_cursor": "x/+=="}
        ),
        response({"items": [{"org_id": "b"}], "has_next_page": False, "total": 2}),
    ]

    # Act
    pages = list(get_pages(api, url))

    # Assert
    assert pages == [[{"org_id": "a"}], [{"org_id": "b"}]]
    assert [call.kwargs["params"] for call in api.get.call_args_list] == [
        {"first": 100},
        {"first": 100, "after": "x/+=="},
    ]
    assert all(not call.kwargs["allow_redirects"] for call in api.get.call_args_list)


@pytest.mark.parametrize("status", [206, 302])
def test_get_pages_rejects_partial_content_and_redirects(status):
    # Arrange
    api = Mock(spec=requests.Session)
    api.get.return_value = response(
        {"items": [], "has_next_page": False}, status=status
    )

    # Act and assert
    with pytest.raises(ValueError, match=f"Unexpected Devin response status {status}"):
        list(get_pages(api, "https://api.example.invalid"))


@pytest.mark.parametrize(
    "payload",
    [
        {"items": []},
        {"items": None, "has_next_page": False},
        {"items": [], "has_next_page": True},
        {"items": [], "has_next_page": False, "total": 2},
    ],
)
def test_missing_or_partial_collection_is_not_an_empty_snapshot(payload):
    # Arrange
    api = Mock(spec=requests.Session)
    api.get.return_value = response(payload)

    # Act and assert
    with pytest.raises(ValueError):
        list(get_pages(api, "https://api.example.invalid"))


def test_repeated_cursor_fails_instead_of_looping():
    # Arrange
    api = Mock(spec=requests.Session)
    api.get.return_value = response(
        {"items": [], "has_next_page": True, "end_cursor": "repeat"}
    )

    # Act and assert
    with pytest.raises(ValueError, match="repeated Devin pagination cursor"):
        list(get_pages(api, "https://api.example.invalid"))


@pytest.mark.parametrize("read_only", [True, False, None])
def test_grant_does_not_infer_write_when_read_only_is_absent(read_only):
    # Arrange
    row = {
        "git_permission_id": "p",
        "git_connection_id": "conn",
        "group_prefix": "team",
    }
    if read_only is not None:
        row["read_only"] = read_only

    # Act
    [result] = transform_grants([row], "tenant", "org")

    # Assert
    assert result["read_only"] is read_only
    assert result["repo_path"] is None
    assert result["group_prefix"] == "team"


def test_idp_roles_keep_group_provenance_and_exclude_other_org():
    # Arrange
    user = {
        "user_id": "u",
        "idp_role_assignments": [
            {
                "org_id": org,
                "idp_group_name": group,
                "role": {"role_id": role, "role_type": "org"},
            }
            for org, group, role in [
                ("a", "g1", "r1"),
                ("a", "g2", "r2"),
                ("b", "g1", "r3"),
            ]
        ],
    }

    # Act
    result = transform_memberships([user], "tenant", "a", "idp")

    # Assert
    assert {r["group_name"]: r["role_keys"] for r in result} == {
        "g1": ["tenant/org/r1"],
        "g2": ["tenant/org/r2"],
    }
    assert len({r["id"] for r in result}) == 2


@pytest.mark.parametrize(
    "url",
    [
        "http://api.example.invalid",
        "https://secret@api.example.invalid",
        "https://api.example.invalid/v3",
        "https://api.example.invalid?mode=read",
    ],
)
def test_api_url_requires_https_origin(url):
    # Act and assert
    with pytest.raises(ValueError, match="HTTPS origin"):
        validate_api_url(url)
