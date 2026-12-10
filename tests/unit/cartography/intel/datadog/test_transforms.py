import pytest

from cartography.intel.datadog import authn_mappings
from cartography.intel.datadog import cloud_integrations
from cartography.intel.datadog import credentials
from cartography.intel.datadog import organization
from cartography.intel.datadog import roles
from cartography.intel.datadog import teams
from cartography.intel.datadog import users
from cartography.intel.datadog.util import DatadogIncompleteListError
from tests.data.datadog import api as fixtures


def test_users_transform_splits_service_accounts():
    # Act
    people, service_accounts = users.transform(fixtures.NAMED_USERS)

    # Assert
    assert [user["id"] for user in people] == [
        fixtures.ALICE_ID,
        fixtures.BOB_ID,
        fixtures.CAROL_ID,
    ]
    assert [sa["id"] for sa in service_accounts] == [
        fixtures.CI_SA_ID,
        fixtures.CARTOGRAPHY_SA_ID,
    ]
    assert people[0]["role_ids"] == sorted(
        [fixtures.ADMIN_ROLE_ID, fixtures.READ_ONLY_ROLE_ID],
    )
    assert service_accounts[1]["role_ids"] == [fixtures.AUDITOR_ROLE_ID]


def test_users_transform_keeps_identity_fields_only():
    # Act
    people, service_accounts = users.transform(fixtures.NAMED_USERS)

    # Assert
    assert {key for person in people for key in person} == {
        "id",
        "status",
        "disabled",
        "created_at",
        "modified_at",
        "role_ids",
    }
    assert {key for sa in service_accounts for key in sa} == {
        "id",
        "name",
        "email",
        "status",
        "disabled",
        "created_at",
        "modified_at",
        "role_ids",
    }
    values = {str(value) for person in people for value in person.values()}
    assert not values & set(fixtures.PROFILE_SENTINELS)
    assert not values & set(fixtures.HUMAN_EMAILS)
    assert not any("@" in value for value in values)


@pytest.mark.parametrize("count", [0, 101])
def test_get_permissions_reads_unpaginated_catalog(count):
    # Arrange
    permissions = [
        {"id": f"perm-{i}", "attributes": {"name": f"permission_{i}"}}
        for i in range(count)
    ]
    path = "/api/v2/permissions"
    fake_api = fixtures.FakeDatadogAPI(objects={path: {"data": permissions}})

    # Act
    result = roles.get_permissions(fake_api, fake_api.base_url)

    # Assert
    assert result == permissions
    assert fake_api.requests == [("GET", f"{fake_api.base_url}{path}", {})]
    if not permissions:
        transformed = roles.transform(fixtures.ROLES, result)
        standard = next(
            role for role in transformed if role["id"] == fixtures.STANDARD_ROLE_ID
        )
        assert standard["permissions"] == ["perm-0001", "perm-0006"]


@pytest.mark.parametrize("body", [{"data": {}}, {"data": ""}, {}, []])
def test_get_permissions_rejects_a_body_without_a_data_list(body):
    # Arrange
    fake_api = fixtures.FakeDatadogAPI(objects={"/api/v2/permissions": body})

    # Act and assert
    with pytest.raises(DatadogIncompleteListError, match="without a data list"):
        roles.get_permissions(fake_api, fake_api.base_url)


def test_roles_transform_resolves_permission_names():
    # Act
    result = {
        role["id"]: role
        for role in roles.transform(fixtures.ROLES, fixtures.PERMISSIONS)
    }

    # Assert
    assert result[fixtures.STANDARD_ROLE_ID]["permissions"] == [
        "dashboards_read",
        "user_access_read",
    ]
    # A permission missing from /api/v2/permissions keeps its ID.
    assert "perm-9999" in result[fixtures.AUDITOR_ROLE_ID]["permissions"]


def test_organization_transform_reads_included_org():
    # Act
    result = organization.transform(fixtures.CURRENT_USER, "https://api.datadoghq.com")

    # Assert
    assert result == {
        "id": fixtures.ORG_ID,
        "name": "Example Corp",
        "public_id": "abc123def",
        "api_base_url": "https://api.datadoghq.com",
    }


def test_credential_transforms_keep_metadata_only():
    # Act
    api_keys = credentials.transform_api_keys(fixtures.API_KEYS)
    app_keys = credentials.transform_application_keys(fixtures.APPLICATION_KEYS)
    tokens = credentials.transform_access_tokens(fixtures.ACCESS_TOKENS)

    # Assert
    stored = repr(api_keys + app_keys + tokens)
    for secret in fixtures.SECRET_SENTINELS:
        assert secret not in stored
    assert [key["created_by_id"] for key in api_keys] == [
        fixtures.ALICE_ID,
        fixtures.CI_SA_ID,
    ]
    assert [(key["unscoped"], key["scopes"]) for key in app_keys] == [
        (True, []),
        (False, ["teams_read", "user_access_read"]),
    ]
    assert [(t["token_type"], t["leaked"], t["owner_id"]) for t in tokens] == [
        ("service", False, fixtures.CARTOGRAPHY_SA_ID),
        ("personal", True, fixtures.BOB_ID),
    ]


def test_aws_integration_transform_builds_partition_aware_role_arn():
    # Arrange
    role_account, key_account = fixtures.AWS_ACCOUNTS["data"]
    gov_role = {
        "id": "gov-role",
        "attributes": {
            **role_account["attributes"],
            "aws_account_id": "123456789012",
            "aws_partition": "aws-us-gov",
        },
    }

    # Act
    role, key, gov = cloud_integrations.transform_aws(
        [role_account, key_account, gov_role],
    )

    # Assert
    assert role["auth_type"] == "role"
    assert role["role_arn"] == (
        f"arn:aws:iam::{fixtures.ROLE_AWS_ACCOUNT_ID}:role/{fixtures.AWS_ROLE_NAME}"
    )
    assert key["auth_type"] == "access_key"
    assert key["role_arn"] is None
    assert key["aws_partition"] == "aws-us-gov"
    assert (
        gov["role_arn"]
        == f"arn:aws-us-gov:iam::123456789012:role/{fixtures.AWS_ROLE_NAME}"
    )
    assert "external-id-sentinel" not in repr([role, key, gov])


def test_gcp_integration_transform_keeps_collection_metadata():
    # Arrange
    (account,) = fixtures.GCP_ACCOUNTS["data"]
    raw = {
        **account,
        "meta": {"accessible_projects": ["project-b", "project-a", "project-b"]},
    }

    # Act
    (integration,) = cloud_integrations.transform_gcp([raw])

    # Assert
    assert integration == {
        "id": fixtures.GCP_INTEGRATION_ID,
        "client_email": fixtures.GCP_CLIENT_EMAIL,
        "is_cspm_enabled": True,
        "resource_collection_enabled": False,
        "is_org_folder_resource_collection_enabled": True,
        "is_security_command_center_enabled": False,
        "accessible_project_ids": ["project-a", "project-b"],
    }


def test_azure_integration_transform_drops_client_secret():
    # Act
    (integration,) = cloud_integrations.transform_azure(fixtures.AZURE_ACCOUNTS)

    # Assert
    assert integration["id"] == f"{fixtures.AZURE_TENANT_ID}/{fixtures.AZURE_CLIENT_ID}"
    assert "client_secret" not in integration
    assert "azure-client-secret-sentinel" not in repr(integration)


def test_teams_transform_collects_members_and_admins():
    # Act
    teams_data = teams.transform(
        [(team, fixtures.TEAM_MEMBERSHIPS[team["id"]]) for team in fixtures.TEAMS],
    )

    # Assert
    assert {
        team["id"]: (team["member_ids"], team["admin_ids"]) for team in teams_data
    } == {
        fixtures.PLATFORM_TEAM_ID: (
            sorted(
                [fixtures.ALICE_ID, fixtures.CI_SA_ID, fixtures.GENERATED_MEMBER_ID]
            ),
            [fixtures.ALICE_ID],
        ),
        fixtures.SECURITY_TEAM_ID: (
            [fixtures.CARTOGRAPHY_SA_ID],
            [fixtures.CARTOGRAPHY_SA_ID],
        ),
    }


@pytest.mark.parametrize("data", [None, {}, {"type": "users"}, {"id": 42}, {"id": ""}])
def test_teams_transform_rejects_memberships_without_valid_user_ids(data):
    # Arrange
    team = fixtures.TEAMS[0]
    membership = {"relationships": {"user": {"data": data}}}

    # Act and assert
    with pytest.raises(DatadogIncompleteListError, match=team["id"]):
        teams.transform([(team, [membership])])


def test_authn_mappings_transform_keeps_resource_type_and_target():
    # Act
    mappings = authn_mappings.transform(
        [("role", m) for m in fixtures.ROLE_MAPPINGS]
        + [("team", m) for m in fixtures.TEAM_MAPPINGS],
    )

    # Assert
    assert [(m["resource_type"], m["role_id"], m["team_id"]) for m in mappings] == [
        ("role", fixtures.STANDARD_ROLE_ID, None),
        ("team", None, fixtures.PLATFORM_TEAM_ID),
    ]
