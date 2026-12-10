"""Synthetic Datadog API payloads and an in-memory fake of the Datadog API.

Every value is invented. The shapes follow the Datadog v2 API responses for
the endpoints that the Datadog module reads.
"""

import copy
import json
from typing import Any

import requests

ORG_ID = "00000000-0000-beef-0000-0000000000a1"
OTHER_ORG_ID = "00000000-0000-beef-0000-0000000000b2"

ADMIN_ROLE_ID = "role-admin-0001"
STANDARD_ROLE_ID = "role-standard-0002"
READ_ONLY_ROLE_ID = "role-readonly-0003"
AUDITOR_ROLE_ID = "role-auditor-0004"

ALICE_ID = "user-alice-0001"
BOB_ID = "user-bob-0002"
CAROL_ID = "user-carol-0003"
CI_SA_ID = "sa-ci-0001"
CARTOGRAPHY_SA_ID = "sa-cartography-0002"

# Profile and sign-in details that Datadog returns for people. Tests assert
# that none reaches the graph.
PROFILE_ATTRIBUTES = (
    "email",
    "name",
    "handle",
    "title",
    "icon",
    "verified",
    "mfa_enabled",
    "last_login_time",
    "allowed_login_methods",
)
PROFILE_SENTINELS = (
    "Alice Admin",
    "Bob Former",
    "Carol Invited",
    "Staff Engineer",
    "https://secure.gravatar.com/avatar/example",
    "2026-11-01T12:00:00+00:00",
)

GENERATED_USER_COUNT = 230


def _permission(permission_id: str, name: str) -> dict[str, Any]:
    return {
        "type": "permissions",
        "id": permission_id,
        "attributes": {
            "name": name,
            "display_name": name.replace("_", " ").title(),
            "description": f"Allows {name.replace('_', ' ')}.",
            "group_name": "Access Management",
            "display_type": "write" if name.endswith(("_write", "_manage")) else "read",
            "restricted": name == "user_access_manage",
            "created": "2019-01-01T00:00:00+00:00",
        },
    }


PERMISSIONS = [
    _permission("perm-0001", "user_access_read"),
    _permission("perm-0002", "user_access_manage"),
    _permission("perm-0003", "api_keys_read"),
    _permission("perm-0004", "api_keys_write"),
    _permission("perm-0005", "org_app_keys_read"),
    _permission("perm-0006", "dashboards_read"),
]


def _role(
    role_id: str,
    name: str,
    permission_ids: list[str],
    user_count: int,
) -> dict[str, Any]:
    return {
        "type": "roles",
        "id": role_id,
        "attributes": {
            "name": name,
            "created_at": "2024-01-01T00:00:00+00:00",
            "modified_at": "2024-06-01T00:00:00+00:00",
            "user_count": user_count,
        },
        "relationships": {
            "permissions": {
                "data": [
                    {"type": "permissions", "id": permission_id}
                    for permission_id in permission_ids
                ],
            },
        },
    }


ROLES = [
    _role(
        ADMIN_ROLE_ID,
        "Datadog Admin Role",
        ["perm-0001", "perm-0002", "perm-0003", "perm-0004", "perm-0005"],
        1,
    ),
    _role(STANDARD_ROLE_ID, "Datadog Standard Role", ["perm-0001", "perm-0006"], 2),
    _role(READ_ONLY_ROLE_ID, "Datadog Read Only Role", ["perm-0001"], 230),
    # perm-9999 is missing from PERMISSIONS on purpose.
    _role(
        AUDITOR_ROLE_ID,
        "Access auditor",
        ["perm-0001", "perm-0003", "perm-0005", "perm-9999"],
        1,
    ),
]


def _user(
    user_id: str,
    name: str,
    email: str,
    role_ids: list[str],
    *,
    service_account: bool = False,
    status: str = "Active",
    mfa_enabled: bool | None = None,
    org_id: str = ORG_ID,
) -> dict[str, Any]:
    attributes: dict[str, Any] = {
        "name": name,
        "handle": email,
        "email": email,
        "created_at": "2024-02-01T00:00:00+00:00",
        "modified_at": "2024-07-01T00:00:00+00:00",
        "icon": "https://secure.gravatar.com/avatar/example",
        "title": "Staff Engineer" if not service_account else None,
        "verified": status != "Pending",
        "service_account": service_account,
        "disabled": status == "Disabled",
        "allowed_login_methods": [],
        "status": status,
    }
    if mfa_enabled is not None:
        attributes["mfa_enabled"] = mfa_enabled
        attributes["last_login_time"] = "2026-11-01T12:00:00+00:00"
    return {
        "type": "users",
        "id": user_id,
        "attributes": attributes,
        "relationships": {
            "roles": {"data": [{"type": "roles", "id": rid} for rid in role_ids]},
            "org": {"data": {"type": "orgs", "id": org_id}},
        },
    }


NAMED_USERS = [
    _user(
        ALICE_ID,
        "Alice Admin",
        "alice@example.com",
        [ADMIN_ROLE_ID, READ_ONLY_ROLE_ID],
        mfa_enabled=True,
    ),
    _user(
        BOB_ID,
        "Bob Former",
        "bob@example.com",
        [STANDARD_ROLE_ID],
        status="Disabled",
        mfa_enabled=False,
    ),
    _user(CAROL_ID, "Carol Invited", "carol@example.com", [], status="Pending"),
    _user(
        CI_SA_ID,
        "ci-deployer",
        "ci-deployer@example.com",
        [STANDARD_ROLE_ID],
        service_account=True,
    ),
    _user(
        CARTOGRAPHY_SA_ID,
        "cartography-readonly",
        "security@example.com",
        [AUDITOR_ROLE_ID],
        service_account=True,
    ),
]

# Enough filler users that the listing spans three pages of 100.
GENERATED_USERS = [
    _user(
        f"user-gen-{index:04d}",
        f"Generated User {index}",
        f"user{index:04d}@example.com",
        [READ_ONLY_ROLE_ID],
    )
    for index in range(GENERATED_USER_COUNT)
]

USERS = NAMED_USERS + GENERATED_USERS

# Email addresses of people, which must never reach the graph.
HUMAN_EMAILS = tuple(
    user["attributes"]["email"]
    for user in USERS
    if not user["attributes"]["service_account"]
)

CURRENT_USER = {
    "data": copy.deepcopy(NAMED_USERS[4]),
    "included": [
        {
            "type": "orgs",
            "id": ORG_ID,
            "attributes": {
                "name": "Example Corp",
                "public_id": "abc123def",
                "created_at": "2020-01-01T00:00:00+00:00",
            },
        },
        {
            "type": "roles",
            "id": AUDITOR_ROLE_ID,
            "attributes": {"name": "Access auditor"},
        },
    ],
}

PLATFORM_TEAM_ID = "team-platform-0001"
SECURITY_TEAM_ID = "team-security-0002"
GENERATED_MEMBER_ID = "user-gen-0001"


def _team(team_id: str, name: str, handle: str, user_count: int) -> dict[str, Any]:
    return {
        "type": "team",
        "id": team_id,
        "attributes": {
            "name": name,
            "handle": handle,
            "description": "Owns shared infrastructure.",
            "user_count": user_count,
            "is_managed": team_id == SECURITY_TEAM_ID,
            "is_open_membership": False,
            "provisioned_by": "teams_terraform",
            "created_at": "2024-03-01T00:00:00+00:00",
            "modified_at": "2024-08-01T00:00:00+00:00",
        },
    }


def _membership(team_id: str, user_id: str, role: str | None) -> dict[str, Any]:
    return {
        "type": "team_memberships",
        "id": f"TeamMembership-{team_id}-{user_id}",
        "attributes": {
            "role": role,
            "provisioned_by": "saml_mapping" if role is None else None,
            "provisioned_by_id": None,
        },
        "relationships": {
            "team": {"data": {"type": "team", "id": team_id}},
            "user": {"data": {"type": "users", "id": user_id}},
        },
    }


TEAMS = [
    _team(PLATFORM_TEAM_ID, "Platform", "platform", 3),
    _team(SECURITY_TEAM_ID, "Security", "security", 1),
]

TEAM_MEMBERSHIPS = {
    PLATFORM_TEAM_ID: [
        _membership(PLATFORM_TEAM_ID, ALICE_ID, "admin"),
        _membership(PLATFORM_TEAM_ID, CI_SA_ID, None),
        _membership(PLATFORM_TEAM_ID, GENERATED_MEMBER_ID, None),
    ],
    SECURITY_TEAM_ID: [
        _membership(SECURITY_TEAM_ID, CARTOGRAPHY_SA_ID, "admin"),
    ],
}


def _authn_mapping(
    mapping_id: str,
    value: str,
    *,
    role_id: str | None = None,
    team_id: str | None = None,
) -> dict[str, Any]:
    relationships: dict[str, Any] = {
        "saml_assertion_attribute": {
            "data": {"type": "saml_assertion_attributes", "id": "0"},
        },
    }
    if role_id:
        relationships["role"] = {"data": {"type": "roles", "id": role_id}}
    if team_id:
        relationships["team"] = {"data": {"type": "team", "id": team_id}}
    return {
        "type": "authn_mappings",
        "id": mapping_id,
        "attributes": {
            "attribute_key": "member-of",
            "attribute_value": value,
            "created_at": "2024-04-01T00:00:00+00:00",
            "modified_at": "2024-04-02T00:00:00+00:00",
            "saml_assertion_attribute_id": "0",
        },
        "relationships": relationships,
    }


ROLE_MAPPING_ID = "mapping-role-0001"
TEAM_MAPPING_ID = "mapping-team-0002"
ROLE_MAPPINGS = [
    _authn_mapping(ROLE_MAPPING_ID, "Engineering", role_id=STANDARD_ROLE_ID),
]
TEAM_MAPPINGS = [
    _authn_mapping(TEAM_MAPPING_ID, "Platform", team_id=PLATFORM_TEAM_ID),
]

SECRET_SENTINELS = (
    "Zq9X",
    "Wv8Y",
    "ddsat_publicsentinel",
    "ddpat_publicsentinel",
    "external-id-sentinel",
    "azure-client-secret-sentinel",
)

METRICS_API_KEY_ID = "apikey-metrics-0001"
CI_API_KEY_ID = "apikey-ci-0002"
API_KEYS = [
    {
        "type": "api_keys",
        "id": METRICS_API_KEY_ID,
        "attributes": {
            "name": "Metrics submission",
            "category": "default",
            "created_at": "2024-01-10T00:00:00+00:00",
            "modified_at": "2024-01-11T00:00:00+00:00",
            "date_last_used": "2026-11-30T00:00:00+00:00",
            "last4": "Zq9X",
            "remote_config_read_enabled": True,
        },
        "relationships": {
            "created_by": {"data": {"type": "users", "id": ALICE_ID}},
            "modified_by": {"data": {"type": "users", "id": ALICE_ID}},
        },
    },
    {
        "type": "api_keys",
        "id": CI_API_KEY_ID,
        "attributes": {
            "name": "CI pipeline",
            "category": "default",
            "created_at": "2024-02-10T00:00:00+00:00",
            "modified_at": "2024-02-11T00:00:00+00:00",
            "date_last_used": None,
            "last4": "Wv8Y",
            "remote_config_read_enabled": False,
        },
        "relationships": {
            "created_by": {"data": {"type": "users", "id": CI_SA_ID}},
        },
    },
]

UNSCOPED_APP_KEY_ID = "appkey-unscoped-0001"
SCOPED_APP_KEY_ID = "appkey-scoped-0002"
APPLICATION_KEYS = [
    {
        "type": "application_keys",
        "id": UNSCOPED_APP_KEY_ID,
        "attributes": {
            "name": "Alice laptop",
            "created_at": "2024-05-01T00:00:00+00:00",
            "last_used_at": "2025-01-01T00:00:00+00:00",
            "last4": "Zq9X",
            "scopes": None,
        },
        "relationships": {"owned_by": {"data": {"type": "users", "id": ALICE_ID}}},
    },
    {
        "type": "application_keys",
        "id": SCOPED_APP_KEY_ID,
        "attributes": {
            "name": "cartography",
            "created_at": "2024-05-02T00:00:00+00:00",
            "last_used_at": "2026-12-01T00:00:00+00:00",
            "last4": "Wv8Y",
            "scopes": ["user_access_read", "teams_read", "user_access_read"],
        },
        "relationships": {
            "owned_by": {"data": {"type": "users", "id": CARTOGRAPHY_SA_ID}},
        },
    },
]

SERVICE_TOKEN_ID = "token-service-0001"
PERSONAL_TOKEN_ID = "token-personal-0002"
ACCESS_TOKENS = [
    {
        "type": "service_access_tokens",
        "id": SERVICE_TOKEN_ID,
        "attributes": {
            "name": "cartography sync",
            "created_at": "2026-11-01T00:00:00+00:00",
            "modified_at": "2026-11-01T00:00:00+00:00",
            "expires_at": None,
            "last_used_at": "2026-12-07T00:00:00+00:00",
            "public_portion": "ddsat_publicsentinel",
            "scopes": ["user_access_read"],
        },
        "relationships": {
            "leak_information": {"data": None},
            "owned_by": {"data": {"type": "users", "id": CARTOGRAPHY_SA_ID}},
        },
    },
    {
        "type": "personal_access_tokens",
        "id": PERSONAL_TOKEN_ID,
        "attributes": {
            "name": "Bob script",
            "created_at": "2025-01-01T00:00:00+00:00",
            "modified_at": "2025-01-01T00:00:00+00:00",
            "expires_at": "2026-01-01T00:00:00+00:00",
            "last_used_at": "2025-06-01T00:00:00+00:00",
            "public_portion": "ddpat_publicsentinel",
            "scopes": ["dashboards_read"],
        },
        "relationships": {
            "leak_information": {
                "data": {"type": "leaked_keys", "id": "leak-0001"},
            },
            "owned_by": {"data": {"type": "users", "id": BOB_ID}},
        },
    },
]

ROLE_AWS_ACCOUNT_ID = "123456789012"
KEY_AWS_ACCOUNT_ID = "210987654321"
AWS_ROLE_NAME = "DatadogIntegrationRole"
AWS_ACCESS_KEY_ID = "AKIAEXAMPLEKEY000001"
AWS_ROLE_INTEGRATION_ID = "aws-integration-0001"
AWS_KEY_INTEGRATION_ID = "aws-integration-0002"
AWS_ACCOUNTS = {
    "data": [
        {
            "type": "account",
            "id": AWS_ROLE_INTEGRATION_ID,
            "attributes": {
                "account_tags": ["env:prod"],
                "auth_config": {
                    "role_name": AWS_ROLE_NAME,
                    "external_id": "external-id-sentinel",
                },
                "aws_account_id": ROLE_AWS_ACCOUNT_ID,
                "resources_config": {
                    "extended_collection": True,
                    "cloud_security_posture_management_collection": False,
                },
                "aws_regions": {"include_only": ["us-west-2", "us-east-1"]},
                "aws_partition": "aws",
            },
        },
        {
            "type": "account",
            "id": AWS_KEY_INTEGRATION_ID,
            "attributes": {
                "auth_config": {"access_key_id": AWS_ACCESS_KEY_ID},
                "aws_account_id": KEY_AWS_ACCOUNT_ID,
                "aws_partition": "aws-us-gov",
                "aws_regions": {"include_all": True},
            },
        },
    ],
}

GCP_INTEGRATION_ID = "gcp-integration-0001"
GCP_CLIENT_EMAIL = "datadog-reader@example-project.iam.gserviceaccount.com"
GCP_ACCOUNTS = {
    "data": [
        {
            "type": "gcp_service_account",
            "id": GCP_INTEGRATION_ID,
            "attributes": {
                "client_email": GCP_CLIENT_EMAIL,
                "is_cspm_enabled": True,
                "resource_collection_enabled": False,
                "is_org_folder_resource_collection_enabled": True,
                "is_security_command_center_enabled": False,
                "automute": False,
            },
            "meta": {"accessible_projects": ["project-b", "project-a"]},
        },
    ],
}

AZURE_TENANT_ID = "tenant-0000-0000-0000-000000000001"
AZURE_CLIENT_ID = "client-0000-0000-0000-000000000001"
AZURE_ACCOUNTS = [
    {
        "tenant_name": AZURE_TENANT_ID,
        "client_id": AZURE_CLIENT_ID,
        "client_secret": "azure-client-secret-sentinel",
        "secretless_auth_enabled": False,
        "resource_collection_enabled": False,
        "cspm_enabled": False,
        "errors": [],
    },
]

PAGINATED_PATHS = {
    "/api/v2/roles": ROLES,
    "/api/v2/users": USERS,
    "/api/v2/team": TEAMS,
    "/api/v2/team-hierarchy-links": [],
    **{
        f"/api/v2/team/{team_id}/memberships": memberships
        for team_id, memberships in TEAM_MEMBERSHIPS.items()
    },
    "/api/v2/authn_mappings?resource_type=role": ROLE_MAPPINGS,
    "/api/v2/authn_mappings?resource_type=team": TEAM_MAPPINGS,
    "/api/v2/api_keys": API_KEYS,
    "/api/v2/application_keys": APPLICATION_KEYS,
    "/api/v2/personal_access_tokens": ACCESS_TOKENS,
}

OBJECT_PATHS: dict[str, Any] = {
    "/api/v2/current_user": CURRENT_USER,
    "/api/v2/permissions": {"data": PERMISSIONS},
    "/api/v2/integration/aws/accounts": AWS_ACCOUNTS,
    "/api/v2/integration/gcp/accounts": GCP_ACCOUNTS,
    "/api/v1/integration/azure": AZURE_ACCOUNTS,
}

PARAMETER_KEYED_PATHS = {"/api/v2/authn_mappings": "resource_type"}

INCLUDED_USERS = [
    {
        "type": "users",
        "id": user["id"],
        "attributes": dict(user["attributes"]),
    }
    for user in NAMED_USERS
]
INCLUDED_PATHS = {
    "/api/v2/api_keys": INCLUDED_USERS,
    "/api/v2/application_keys": INCLUDED_USERS,
    **{
        f"/api/v2/team/{team_id}/memberships": INCLUDED_USERS
        for team_id in TEAM_MEMBERSHIPS
    },
}


def _response(url: str, status_code: int, body: Any) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response.url = url
    response.reason = "OK" if status_code < 400 else "Error"
    response._content = json.dumps(body).encode()
    return response


class FakeDatadogAPI:
    """An in-memory stand-in for a Datadog API session.

    Pass `failures` to answer `(path, page_number)` with an HTTP status code or raise a request error
    (use page number 0 for unpaginated paths, and the `PARAMETER_KEYED_PATHS`
    form such as `/api/v2/authn_mappings?resource_type=team` for listings that
    a query parameter selects), `total_overrides` to report a
    wrong `meta.page.total_filtered_count`, `omit_totals` to drop `meta`, and
    `duplicate_pages` to repeat the previous page's first item on a page.
    """

    base_url = "https://api.datadoghq.com"

    def __init__(
        self,
        paginated: dict[str, list[dict[str, Any]]] | None = None,
        objects: dict[str, Any] | None = None,
        failures: dict[tuple[str, int], int | requests.RequestException] | None = None,
        total_overrides: dict[str, int] | None = None,
        omit_totals: set[str] | None = None,
        duplicate_pages: set[tuple[str, int]] | None = None,
    ) -> None:
        self.paginated = copy.deepcopy(
            paginated if paginated is not None else PAGINATED_PATHS
        )
        self.objects = copy.deepcopy(objects if objects is not None else OBJECT_PATHS)
        self.failures = failures or {}
        self.total_overrides = total_overrides or {}
        self.omit_totals = omit_totals or set()
        self.duplicate_pages = duplicate_pages or set()
        self.requests: list[tuple[str, str, dict[str, Any]]] = []

    def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        timeout: Any = None,
    ) -> requests.Response:
        params = dict(params or {})
        self.requests.append(("GET", url, params))
        assert url.startswith(self.base_url), url
        path = url[len(self.base_url) :]
        keyed_by = PARAMETER_KEYED_PATHS.get(path)
        if keyed_by:
            path = f"{path}?{keyed_by}={params.get(keyed_by, 'role')}"
        page_number = int(params.get("page[number]", 0))
        status = self.failures.get((path, page_number))
        if isinstance(status, requests.RequestException):
            raise status
        if status is not None:
            return _response(url, status, {"errors": ["synthetic failure"]})
        if path in self.objects:
            return _response(url, 200, self.objects[path])
        if path not in self.paginated:
            return _response(url, 404, {"errors": ["Not found"]})
        items = self.paginated[path]
        page_size = int(params.get("page[size]", 10))
        start = page_number * page_size
        page = items[start : start + page_size]
        if (path, page_number) in self.duplicate_pages:
            page = [items[start - page_size]] + page[1:]
        body: dict[str, Any] = {"data": page}
        if path in INCLUDED_PATHS:
            body["included"] = INCLUDED_PATHS[path]
        if path not in self.omit_totals:
            total = self.total_overrides.get(path, len(items))
            if path == "/api/v2/team-hierarchy-links":
                body["meta"] = {
                    "page": {
                        "total": total,
                        "next_number": (
                            page_number + 1 if start + len(page) < len(items) else None
                        ),
                    }
                }
            elif path.startswith("/api/v2/team"):
                body["meta"] = {"pagination": {"total": total, "size": page_size}}
            else:
                body["meta"] = {
                    "page": {"total_count": total, "total_filtered_count": total}
                }
        return _response(url, 200, body)

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        if method.upper() != "GET":
            raise AssertionError(f"Datadog module sent a {method} request to {url}")
        return self.get(url, kwargs.get("params"), kwargs.get("timeout"))


def other_org_api() -> FakeDatadogAPI:
    """A second organization with one admin."""
    admin = _user(
        "user-other-0001",
        "Other Admin",
        "admin@other.example",
        ["role-other-admin"],
        org_id=OTHER_ORG_ID,
    )
    return FakeDatadogAPI(
        paginated={
            "/api/v2/roles": [_role("role-other-admin", "Datadog Admin Role", [], 1)],
            "/api/v2/users": [admin],
        },
        objects={
            "/api/v2/current_user": {
                "data": admin,
                "included": [
                    {
                        "type": "orgs",
                        "id": OTHER_ORG_ID,
                        "attributes": {"name": "Other Corp", "public_id": "zzz999"},
                    },
                ],
            },
            "/api/v2/permissions": {"data": PERMISSIONS},
        },
    )
