import json
from unittest.mock import patch

import pytest
import requests

import cartography.intel.anthropic
import cartography.intel.anthropic.apikeys
import cartography.intel.anthropic.compliance
import cartography.intel.anthropic.users
import cartography.intel.anthropic.workspaces
import tests.data.anthropic.compliance
import tests.data.anthropic.users
from cartography.config import Config
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "8834c225-ea27-405a-aea9-5ed5f07f4858"


@patch.object(
    cartography.intel.anthropic.compliance,
    "get_settings",
    return_value=tests.data.anthropic.compliance.ANTHROPIC_COMPLIANCE_SETTINGS,
)
@patch.object(
    cartography.intel.anthropic.compliance,
    "get_organizations",
    return_value=tests.data.anthropic.compliance.ANTHROPIC_COMPLIANCE_ORGANIZATIONS,
)
@patch.object(
    cartography.intel.anthropic.apikeys, "get", return_value=(TEST_ORG_ID, [])
)
@patch.object(
    cartography.intel.anthropic.workspaces,
    "get",
    return_value=(TEST_ORG_ID, [], True),
)
@patch.object(
    cartography.intel.anthropic.users,
    "get",
    return_value=(TEST_ORG_ID, tests.data.anthropic.users.ANTHROPIC_USERS),
)
def test_compliance_settings_are_set_on_the_admin_api_organization(
    mock_users,
    mock_workspaces,
    mock_apikeys,
    mock_organizations,
    mock_settings,
    neo4j_session,
):
    """
    Ensure the Compliance API settings land on the organization that the Admin
    API sync creates, and the users sync doesn't clear them.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    config = Config(
        neo4j_uri="bolt://unused",
        update_tag=TEST_UPDATE_TAG,
        anthropic_apikey="sk-ant-admin01-test",
        anthropic_compliance_apikey="sk-ant-api01-test",
    )

    # Act
    cartography.intel.anthropic.start_anthropic_ingestion(neo4j_session, config)

    # Assert
    assert check_nodes(
        neo4j_session,
        "AnthropicOrganization",
        [
            "id",
            "api_zero_data_retention_enabled",
            "claude_code_zero_data_retention_enabled",
        ],
    ) == {(TEST_ORG_ID, True, None)}


@patch.object(
    cartography.intel.anthropic.compliance,
    "get_settings",
    return_value=tests.data.anthropic.compliance.ANTHROPIC_COMPLIANCE_SETTINGS,
)
@patch.object(
    cartography.intel.anthropic.compliance,
    "get_organizations",
    return_value=tests.data.anthropic.compliance.ANTHROPIC_COMPLIANCE_ORGANIZATIONS,
)
@patch.object(cartography.intel.anthropic.users, "get")
def test_compliance_key_alone_syncs_organization_settings(
    mock_users,
    mock_organizations,
    mock_settings,
    neo4j_session,
):
    """
    Ensure a Compliance Access Key works without an Admin API key and doesn't
    call the Admin API.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    config = Config(
        neo4j_uri="bolt://unused",
        update_tag=TEST_UPDATE_TAG,
        anthropic_compliance_apikey="sk-ant-api01-test",
    )

    # Act
    cartography.intel.anthropic.start_anthropic_ingestion(neo4j_session, config)

    # Assert
    mock_users.assert_not_called()
    assert check_nodes(
        neo4j_session,
        "AnthropicOrganization",
        [
            "id",
            "api_zero_data_retention_enabled",
            "hipaa_compliance_enabled",
            "cmek_enabled",
            "sso_enabled",
            "account_session_duration_seconds",
            "sso_provisioning_mode",
        ],
    ) == {(TEST_ORG_ID, True, False, None, True, 86400, "scim_advanced")}
    record = neo4j_session.run(
        "MATCH (o:AnthropicOrganization {id: $id}) RETURN o",
        id=TEST_ORG_ID,
    ).single()["o"]
    assert record["ip_allowlist_ip_ranges"] == ["203.0.113.0/24"]
    assert record["data_retention_periods"] == ["all:30 day"]
    assert record["verified_domains"] == ["springfield.example"]
    assert record["sso_claude_ai_enforced_domains"] == ["springfield.example"]
    assert record["sso_console_enforced_domains"] == []
    assert record["sso_identity_provider_ids"] == ["idp_1"]
    assert record["firstseen"] is not None
    assert record["_module_name"] == "cartography:anthropic"
    assert record["_module_version"] is not None
    assert "Tenant" in record.labels


ORG_A = TEST_ORG_ID
ORG_B = "1f0e2d3c-4b5a-4968-8776-5a4b3c2d1e0f"
BASE_URL = "https://api.anthropic.com/v1"


def _response(status_code: int, body: object) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(body).encode()
    return response


def _settings(org_uuid: str, hipaa: bool) -> requests.Response:
    return _response(
        200,
        {
            "organization_id": org_uuid,
            "settings": [
                {"name": "api_zero_data_retention_enabled", "value": True},
                {"name": "hipaa_compliance_enabled", "value": hipaa},
            ],
        },
    )


class FakeAnthropicSession:
    """Stands in for the HTTP session, answering by URL."""

    def __init__(self, responses: dict[str, object]) -> None:
        self.headers: dict[str, str] = {}
        self.responses = responses

    def get(self, url: str, **kwargs) -> requests.Response:
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        assert isinstance(response, requests.Response)
        return response


def _api_session(
    settings_a: object,
    settings_b: object,
    *,
    listing: dict | None = None,
) -> FakeAnthropicSession:
    return FakeAnthropicSession(
        {
            f"{BASE_URL}/compliance/organizations": _response(
                200,
                (
                    listing
                    if listing is not None
                    else {
                        "data": [{"uuid": ORG_A}, {"uuid": ORG_B}],
                        "has_more": False,
                        "next_page": None,
                    }
                ),
            ),
            f"{BASE_URL}/compliance/organizations/{ORG_A}/settings": settings_a,
            f"{BASE_URL}/compliance/organizations/{ORG_B}/settings": settings_b,
        },
    )


def _sync(
    neo4j_session,
    update_tag: int,
    api_session: FakeAnthropicSession,
) -> None:
    config = Config(
        neo4j_uri="bolt://unused",
        update_tag=update_tag,
        anthropic_apikey="sk-ant-admin01-test",
        anthropic_compliance_apikey="sk-ant-api01-test",
    )
    with (
        patch.object(
            cartography.intel.anthropic.users,
            "get",
            return_value=(ORG_A, tests.data.anthropic.users.ANTHROPIC_USERS),
        ),
        patch.object(
            cartography.intel.anthropic.workspaces,
            "get",
            return_value=(ORG_A, [], True),
        ),
        patch.object(
            cartography.intel.anthropic.apikeys, "get", return_value=(ORG_A, [])
        ),
        patch.object(
            cartography.intel.anthropic, "_api_session", return_value=api_session
        ),
    ):
        cartography.intel.anthropic.start_anthropic_ingestion(neo4j_session, config)


def _organizations(neo4j_session) -> set[tuple] | None:
    return check_nodes(
        neo4j_session,
        "AnthropicOrganization",
        ["id", "api_zero_data_retention_enabled", "hipaa_compliance_enabled"],
    )


def _user_edges(neo4j_session) -> set[tuple] | None:
    return check_rels(
        neo4j_session,
        "AnthropicOrganization",
        "id",
        "AnthropicUser",
        "email",
        "RESOURCE",
    )


def test_each_organization_gets_its_own_settings(neo4j_session):
    """
    Ensure settings land on the organization whose UUID they were fetched for.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AnthropicUser) DETACH DELETE n")

    # Act
    _sync(
        neo4j_session,
        1,
        _api_session(_settings(ORG_A, False), _settings(ORG_B, True)),
    )

    # Assert
    assert _organizations(neo4j_session) == {
        (ORG_A, True, False),
        (ORG_B, True, True),
    }


@pytest.mark.parametrize(
    "failed_settings",
    [
        _response(404, {}),
        _response(200, {"organization_id": ORG_A}),
        _response(200, {"organization_id": ORG_A, "settings": "unavailable"}),
        _response(200, {"organization_id": ORG_A, "settings": []}),
        _response(
            200,
            {
                "organization_id": ORG_A,
                "settings": [{"name": "future_setting", "value": True}],
            },
        ),
        _response(
            200, {"settings": [{"name": "hipaa_compliance_enabled", "value": True}]}
        ),
        _settings(ORG_B, True),
    ],
    ids=[
        "not-found",
        "missing-settings",
        "malformed-settings",
        "empty-settings",
        "unknown-settings-only",
        "missing-org",
        "other-org",
    ],
)
def test_an_organization_whose_settings_fail_keeps_its_last_values(
    neo4j_session,
    failed_settings,
):
    """
    Ensure a skipped organization keeps its settings and its Admin API edges
    on resync, while the other organization updates.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AnthropicUser) DETACH DELETE n")
    _sync(
        neo4j_session,
        1,
        _api_session(_settings(ORG_A, False), _settings(ORG_B, False)),
    )
    edges = _user_edges(neo4j_session)

    # Act
    _sync(neo4j_session, 2, _api_session(failed_settings, _settings(ORG_B, True)))

    # Assert
    assert _organizations(neo4j_session) == {
        (ORG_A, True, False),
        (ORG_B, True, True),
    }
    assert len(edges) == 2
    assert _user_edges(neo4j_session) == edges


@pytest.mark.parametrize(
    ("failed_settings", "error"),
    [
        (requests.exceptions.Timeout(), requests.exceptions.Timeout),
        (
            _response(
                200,
                {
                    "organization_id": ORG_B,
                    "settings": [{"name": "hipaa_compliance_enabled", "value": "true"}],
                },
            ),
            ValueError,
        ),
    ],
    ids=["timeout", "invalid-setting-value"],
)
def test_settings_error_aborts_before_writing(neo4j_session, failed_settings, error):
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AnthropicUser) DETACH DELETE n")
    _sync(
        neo4j_session,
        1,
        _api_session(_settings(ORG_A, False), _settings(ORG_B, False)),
    )
    edges = _user_edges(neo4j_session)

    # Act
    with pytest.raises(error):
        _sync(
            neo4j_session,
            2,
            _api_session(_settings(ORG_A, True), failed_settings),
        )

    # Assert
    assert _organizations(neo4j_session) == {
        (ORG_A, True, False),
        (ORG_B, True, False),
    }
    assert _user_edges(neo4j_session) == edges


def test_a_setting_the_api_omits_becomes_null(neo4j_session):
    """
    Ensure each successful read replaces every setting, so a setting the API
    stops reporting doesn't keep its old value.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    initial = tests.data.anthropic.compliance.ANTHROPIC_COMPLIANCE_SETTINGS
    _sync(
        neo4j_session,
        1,
        _api_session(
            _response(200, {"organization_id": ORG_A, "settings": initial}),
            _settings(ORG_B, False),
        ),
    )
    updated = [
        {"name": "hipaa_compliance_enabled", "value": True},
        {"name": "account_session_duration_seconds", "value": None},
        {"name": "ip_allowlist_ip_ranges", "value": []},
    ]

    # Act
    _sync(
        neo4j_session,
        2,
        _api_session(
            _response(200, {"organization_id": ORG_A, "settings": updated}),
            _settings(ORG_B, False),
        ),
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "AnthropicOrganization",
        [
            "id",
            "api_zero_data_retention_enabled",
            "hipaa_compliance_enabled",
            "account_session_duration_seconds",
            "sso_provisioning_mode",
        ],
    ) == {(ORG_A, None, True, None, None), (ORG_B, True, False, None, None)}
    record = neo4j_session.run(
        "MATCH (o:AnthropicOrganization {id: $id}) RETURN o",
        id=ORG_A,
    ).single()["o"]
    assert record["ip_allowlist_ip_ranges"] == []
    assert record["data_retention_periods"] is None
    assert record["verified_domains"] is None


def test_a_malformed_listing_aborts_before_writing(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    _sync(
        neo4j_session, 1, _api_session(_settings(ORG_A, False), _settings(ORG_B, False))
    )
    incomplete = {"data": [{"uuid": ORG_A}, {}], "has_more": False}

    # Act
    with pytest.raises(ValueError, match="invalid UUID"):
        _sync(
            neo4j_session,
            2,
            _api_session(
                _settings(ORG_A, True), _settings(ORG_B, True), listing=incomplete
            ),
        )

    # Assert
    assert _organizations(neo4j_session) == {(ORG_A, True, False), (ORG_B, True, False)}


@pytest.mark.parametrize("remaining", [[], [{"uuid": ORG_B}]], ids=["empty", "removed"])
def test_an_organization_the_key_does_not_cover_keeps_its_settings(
    neo4j_session, remaining
):
    """
    Ensure a sync whose key doesn't cover an organization, such as a key for
    another organization, leaves that organization's settings and Admin API
    edges alone.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AnthropicOrganization) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AnthropicUser) DETACH DELETE n")
    _sync(
        neo4j_session, 1, _api_session(_settings(ORG_A, False), _settings(ORG_B, False))
    )
    edges = _user_edges(neo4j_session)
    listing = {"data": remaining, "has_more": False}

    # Act
    _sync(neo4j_session, 2, _api_session(None, _settings(ORG_B, True), listing=listing))

    # Assert
    assert _organizations(neo4j_session) == {
        (ORG_A, True, False),
        (ORG_B, True, True) if remaining else (ORG_B, True, False),
    }
    assert len(edges) == 2
    assert _user_edges(neo4j_session) == edges
