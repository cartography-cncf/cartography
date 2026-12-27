import json
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter

SECRET_FIELDS = {
    "config": {"password": "fixture-db-password", "private_key": "fixture-private-key"},
    "password": "fixture-password",
    "private_key": "fixture-private-key",
    "secret": "fixture-secret",
    "api_key": "fixture-api-key",
    "service_account_key": "fixture-service-account-key",
    "oauth_token": "fixture-oauth-token",
    "ssh_key": "fixture-ssh-key",
}


def account_payloads(account_id):
    return {
        "/v1/account/info": {
            "account_id": account_id,
            "account_name": account_id.upper(),
            **SECRET_FIELDS,
        },
        "/v1/roles": {
            "items": [
                {
                    "name": "Account Reviewer",
                    "scope": ["ACCOUNT"],
                    "is_custom": False,
                    **SECRET_FIELDS,
                }
            ]
        },
        "/v1/users": {
            "items": [
                {
                    "id": "user",
                    "email": f"{account_id}@example.test",
                    "active": True,
                    "role": "Account Reviewer",
                    **SECRET_FIELDS,
                }
            ]
        },
        "/v1/groups": {
            "items": [{"id": "group", "name": "Analytics", **SECRET_FIELDS}]
        },
        "/v1/groups/group/users": {
            "items": [{"id": "user", "role": "Destination Reviewer", **SECRET_FIELDS}]
        },
        "/v1/destinations": {
            "items": [
                {
                    "id": "group",
                    "group_id": "group",
                    "service": "snowflake",
                    "setup_status": "CONNECTED",
                    **SECRET_FIELDS,
                }
            ]
        },
        "/v1/groups/group/connections": {
            "items": [
                {
                    "id": "connection",
                    "group_id": "group",
                    "service": "postgres",
                    "schema": "analytics",
                    "paused": False,
                    "connected_by": "user",
                    "status": {
                        "setup_state": "connected",
                        "sync_state": "scheduled",
                        **SECRET_FIELDS,
                    },
                    **SECRET_FIELDS,
                }
            ]
        },
    }


def mock_api(mocker, payloads):
    def send(request, **kwargs):
        url = urlsplit(request.url)
        path = url.path + ("?" + url.query if url.query else "")
        assert request.method == "GET"
        assert url.scheme == "https"
        assert url.netloc == "api.fivetran.com"
        data = payloads[path]
        if isinstance(data, Exception):
            raise data
        response = requests.Response()
        response.status_code = data if isinstance(data, int) else 200
        response._content = json.dumps({"code": "Success", "data": data}).encode()
        response._content_consumed = True
        response.url = request.url
        response.request = request
        return response

    return mocker.patch.object(HTTPAdapter, "send", side_effect=send)


def optional_payloads(account_id):
    payloads = account_payloads(account_id)
    payloads["/v1/account/info"]["user_id"] = "user"
    payloads["/v1/users"]["items"][0]["role"] = "Account Administrator"
    payloads["/v1/roles"]["items"][0]["name"] = "Account Administrator"
    return payloads | {
        "/v1/teams": {
            "items": [{"id": "team", "name": "Engineering", **SECRET_FIELDS}]
        },
        "/v1/teams/team/users": {
            "items": [{"user_id": "user", "role": "Team Member", **SECRET_FIELDS}]
        },
        "/v1/teams/team/groups": {
            "items": [{"id": "group", "role": "Manage Destination", **SECRET_FIELDS}]
        },
        "/v1/teams/team/connections": {
            "items": [{"id": "connection", "role": "View Connection", **SECRET_FIELDS}]
        },
        "/v1/users/user/connections": {
            "items": [
                {"id": "connection", "role": "Manage Connection", **SECRET_FIELDS}
            ]
        },
        "/v1/external-logging": {
            "items": [
                {
                    "id": "group",
                    "service": "datadog_log",
                    "enabled": False,
                    **SECRET_FIELDS,
                }
            ]
        },
        "/v1/external-logging/account": {
            "id": "group",
            "service": "cloudwatch",
            "enabled": True,
            **SECRET_FIELDS,
        },
    }
