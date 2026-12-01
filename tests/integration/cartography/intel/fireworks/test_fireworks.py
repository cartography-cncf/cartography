import io
import json
from contextlib import contextmanager
from contextlib import nullcontext
from typing import Any
from typing import Iterator
from unittest.mock import patch

import pytest
import requests

import cartography.intel.fireworks
import tests.data.fireworks.account
import tests.data.fireworks.apikeys
import tests.data.fireworks.datasets
import tests.data.fireworks.deployments
import tests.data.fireworks.models
import tests.data.fireworks.users
from cartography.config import Config
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_UPDATE_TAG_2 = 123456790
ACCOUNT_ID = tests.data.fireworks.account.FIREWORKS_ACCOUNT_ID
_ApiResponse = dict[str, Any] | int | requests.RequestException


def _config(update_tag: int) -> Config:
    return Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=update_tag,
        fireworks_apikey="fw_test_key",
        fireworks_account_id=ACCOUNT_ID,
    )


@contextmanager
def _fireworks_api(
    overrides: dict[str, _ApiResponse] | None = None,
) -> Iterator[None]:
    account_url = f"https://api.fireworks.ai/v1/accounts/{ACCOUNT_ID}"
    models = tests.data.fireworks.models.FIREWORKS_MODELS
    responses: dict[str, _ApiResponse] = {
        "": tests.data.fireworks.account.FIREWORKS_ACCOUNT,
        "/policySettings": tests.data.fireworks.account.FIREWORKS_POLICY_SETTINGS,
        "/users?pageSize=200": {"users": tests.data.fireworks.users.FIREWORKS_USERS},
        "/users/-/apiKeys?pageSize=200": {
            "apiKeys": tests.data.fireworks.apikeys.FIREWORKS_API_KEYS,
        },
        "/models?pageSize=200": {"models": models[:1], "nextPageToken": "next-model"},
        "/models?pageSize=200&pageToken=next-model": {"models": models[1:]},
        "/deployments?pageSize=200": {
            "deployments": tests.data.fireworks.deployments.FIREWORKS_DEPLOYMENTS,
        },
        "/datasets?pageSize=200": {
            "datasets": tests.data.fireworks.datasets.FIREWORKS_DATASETS,
        },
        **(overrides or {}),
    }

    def send(request: requests.PreparedRequest, **kwargs: Any) -> requests.Response:
        url = request.url
        assert request.method == "GET" and url and url.startswith(account_url)
        endpoint = url.removeprefix(account_url)
        assert endpoint in responses, f"Unexpected Fireworks AI request: {url}"
        payload = responses.pop(endpoint)
        if isinstance(payload, requests.RequestException):
            raise payload
        response = requests.Response()
        response.url = url
        response.request = request
        response.status_code = payload if isinstance(payload, int) else 200
        response.raw = io.BytesIO(json.dumps(payload).encode())
        return response

    with patch.object(requests.Session, "send", side_effect=send):
        yield
    assert not responses, f"Missing Fireworks AI requests: {sorted(responses)}"


def _reset(neo4j_session) -> None:
    neo4j_session.run(
        "MATCH (n) WHERE any(label IN labels(n) WHERE label STARTS WITH 'Fireworks') "
        "DETACH DELETE n",
    )


def test_sync_fireworks_ingests_account_resources(neo4j_session):
    # Arrange
    _reset(neo4j_session)

    # Act
    with _fireworks_api():
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session,
            _config(TEST_UPDATE_TAG),
        )

    # Assert the account carries its policy settings
    assert check_nodes(
        neo4j_session,
        "FireworksAccount",
        [
            "id",
            "display_name",
            "account_type",
            "suspend_state",
            "residency",
            "cmek_required",
            "zdr_default_enforced",
            "zdr_inference_enforced",
            "zdr_training_enforced",
            "zdr_training_enforcement",
            "default_allow_serverless",
            "model_access_rule_count",
        ],
    ) == {
        (
            ACCOUNT_ID,
            "Springfield Nuclear Power Plant",
            "ENTERPRISE",
            "UNSUSPENDED",
            "US",
            True,
            True,
            True,
            False,
            "NOT_ENFORCED",
            False,
            1,
        ),
    }
    assert check_nodes(neo4j_session, "Tenant", ["id"]) >= {(ACCOUNT_ID,)}

    # Assert humans and service accounts are split
    assert check_nodes(
        neo4j_session, "FireworksUser", ["user_id", "email", "role"]
    ) == {
        ("mburns", "mburns@springfield-nuclear.example", "admin"),
        ("hsimpson", "hsimpson@springfield-nuclear.example", "inference-user"),
    }
    assert check_nodes(
        neo4j_session,
        "FireworksServiceAccount",
        ["user_id", "role", "permission_preset"],
    ) == {("ci-bot", "custom", "deployer")}
    assert check_rels(
        neo4j_session,
        "FireworksAccount",
        "id",
        "FireworksUser",
        "user_id",
        "RESOURCE",
    ) == {(ACCOUNT_ID, "mburns"), (ACCOUNT_ID, "hsimpson")}
    assert check_rels(
        neo4j_session,
        "FireworksAccount",
        "id",
        "FireworksServiceAccount",
        "user_id",
        "RESOURCE",
    ) == {(ACCOUNT_ID, "ci-bot")}

    # Assert API keys are linked to their owners by email
    assert check_nodes(
        neo4j_session,
        "FireworksApiKey",
        ["id", "name", "last_used_at", "is_firepass"],
    ) == {
        ("key_burns_admin", "burns-admin", "2025-12-20T14:15:00Z", False),
        ("key_homer_default", "default", None, True),
        ("key_ci_bot", "github-actions", "2026-01-30T22:00:00Z", False),
    }
    assert check_rels(
        neo4j_session,
        "FireworksApiKey",
        "id",
        "FireworksUser",
        "user_id",
        "OWNED_BY",
    ) == {("key_burns_admin", "mburns"), ("key_homer_default", "hsimpson")}
    assert check_rels(
        neo4j_session,
        "FireworksApiKey",
        "id",
        "FireworksServiceAccount",
        "user_id",
        "OWNED_BY",
    ) == {("key_ci_bot", "ci-bot")}
    assert check_rels(
        neo4j_session,
        "FireworksAccount",
        "id",
        "FireworksApiKey",
        "id",
        "RESOURCE",
    ) == {
        (ACCOUNT_ID, "key_burns_admin"),
        (ACCOUNT_ID, "key_homer_default"),
        (ACCOUNT_ID, "key_ci_bot"),
    }

    # Assert models and the deployment that serves an account-owned model
    assert check_nodes(
        neo4j_session,
        "FireworksModel",
        ["model_id", "kind", "public", "base_model"],
    ) == {
        (
            "reactor-assistant-lora",
            "HF_PEFT_ADDON",
            False,
            "accounts/fireworks/models/llama-v3p1-8b-instruct",
        ),
        ("donut-classifier", "HF_BASE_MODEL", True, None),
    }
    assert check_nodes(
        neo4j_session,
        "FireworksDeployment",
        ["deployment_id", "direct_route_type", "replica_count", "preemptible"],
    ) == {
        ("donut-prod", "INTERNET", 2, False),
        ("llama-lora", None, 0, True),
    }
    deployment_keys = neo4j_session.run(
        "MATCH (d:FireworksDeployment) "
        "UNWIND keys(d) AS key RETURN collect(DISTINCT key) AS keys",
    ).single()["keys"]
    assert "direct_route_api_keys" not in deployment_keys
    assert check_rels(
        neo4j_session,
        "FireworksDeployment",
        "deployment_id",
        "FireworksModel",
        "model_id",
        "SERVES",
    ) == {("donut-prod", "donut-classifier")}
    assert check_rels(
        neo4j_session,
        "FireworksAccount",
        "id",
        "FireworksDeployment",
        "deployment_id",
        "RESOURCE",
    ) == {(ACCOUNT_ID, "donut-prod"), (ACCOUNT_ID, "llama-lora")}

    # Assert datasets
    assert check_nodes(
        neo4j_session,
        "FireworksDataset",
        ["dataset_id", "example_count", "external_url", "created_by"],
    ) == {
        (
            "safety-manuals",
            1200,
            "gs://springfield-training/safety-manuals.jsonl",
            "mburns@springfield-nuclear.example",
        ),
    }
    assert check_rels(
        neo4j_session,
        "FireworksAccount",
        "id",
        "FireworksDataset",
        "dataset_id",
        "RESOURCE",
    ) == {(ACCOUNT_ID, "safety-manuals")}


def test_sync_fireworks_removes_stale_resources(neo4j_session):
    # Arrange
    _reset(neo4j_session)
    with _fireworks_api():
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session,
            _config(TEST_UPDATE_TAG),
        )
    remaining_users = [
        user
        for user in tests.data.fireworks.users.FIREWORKS_USERS
        if not user["name"].endswith("/hsimpson")
    ]
    remaining_keys = [
        key
        for key in tests.data.fireworks.apikeys.FIREWORKS_API_KEYS
        if key["keyId"] != "key_homer_default"
    ]

    # Act
    with _fireworks_api(
        {
            "/users?pageSize=200": {"users": remaining_users},
            "/users/-/apiKeys?pageSize=200": {"apiKeys": remaining_keys},
            "/deployments?pageSize=200": {
                "deployments": tests.data.fireworks.deployments.FIREWORKS_DEPLOYMENTS[
                    :1
                ],
            },
        },
    ):
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session,
            _config(TEST_UPDATE_TAG_2),
        )

    # Assert
    assert check_nodes(neo4j_session, "FireworksUser", ["user_id"]) == {("mburns",)}
    assert check_nodes(neo4j_session, "FireworksApiKey", ["id"]) == {
        ("key_burns_admin",),
        ("key_ci_bot",),
    }
    assert check_nodes(neo4j_session, "FireworksDeployment", ["deployment_id"]) == {
        ("donut-prod",),
    }


@pytest.mark.parametrize(
    ("status_code", "expected_policy"),
    [(403, (False, None, None, None)), (404, (True, None, False, True))],
)
def test_sync_fireworks_handles_unavailable_resources(
    neo4j_session,
    status_code,
    expected_policy,
):
    # Arrange
    _reset(neo4j_session)
    with _fireworks_api():
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session,
            _config(TEST_UPDATE_TAG),
        )

    # Act
    with _fireworks_api(
        {
            "/users/-/apiKeys?pageSize=200": status_code,
            "/policySettings": status_code,
        },
    ):
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session,
            _config(TEST_UPDATE_TAG_2),
        )

    # Assert a non-admin key leaves earlier results in place instead of deleting them
    assert check_nodes(neo4j_session, "FireworksApiKey", ["id", "lastupdated"]) == {
        ("key_burns_admin", TEST_UPDATE_TAG),
        ("key_homer_default", TEST_UPDATE_TAG),
        ("key_ci_bot", TEST_UPDATE_TAG),
    }
    assert check_nodes(
        neo4j_session,
        "FireworksAccount",
        [
            "policy_settings_readable",
            "residency",
            "zdr_inference_enforced",
            "default_allow_serverless",
        ],
    ) == {expected_policy}


@pytest.mark.parametrize(
    ("failure", "second_page"),
    [
        (403, False),
        (404, False),
        pytest.param(requests.Timeout(), False, id="timeout"),
        pytest.param(requests.Timeout(), True, id="second-page-timeout"),
    ],
)
def test_sync_fireworks_retains_key_owners_until_keys_are_read(
    neo4j_session, failure, second_page
):
    # Arrange
    _reset(neo4j_session)
    keys = [
        key
        for key in tests.data.fireworks.apikeys.FIREWORKS_API_KEYS
        if key["keyId"] != "key_burns_admin"
    ]
    key_endpoint = "/users/-/apiKeys?pageSize=200"
    users_endpoint = "/users?pageSize=200"
    with _fireworks_api({key_endpoint: {"apiKeys": keys}}):
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session, _config(TEST_UPDATE_TAG)
        )
    overrides: dict[str, _ApiResponse] = {users_endpoint: {}, key_endpoint: failure}
    if second_page:
        overrides[key_endpoint] = {"apiKeys": keys[:1], "nextPageToken": "next-key"}
        overrides[f"{key_endpoint}&pageToken=next-key"] = failure
    expectation = (
        pytest.raises(requests.Timeout)
        if isinstance(failure, requests.Timeout)
        else nullcontext()
    )

    # Act
    with expectation, _fireworks_api(overrides):
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session, _config(TEST_UPDATE_TAG_2)
        )

    # Assert
    assert check_nodes(neo4j_session, "FireworksUser", ["user_id", "lastupdated"]) == {
        ("hsimpson", TEST_UPDATE_TAG),
    }
    assert check_nodes(neo4j_session, "FireworksApiKey", ["id", "lastupdated"]) == {
        ("key_homer_default", TEST_UPDATE_TAG),
        ("key_ci_bot", TEST_UPDATE_TAG),
    }
    for owner_label, key_id, owner_id in (
        ("FireworksUser", "key_homer_default", "hsimpson"),
        ("FireworksServiceAccount", "key_ci_bot", "ci-bot"),
    ):
        assert check_rels(
            neo4j_session, "FireworksApiKey", "id", owner_label, "user_id", "OWNED_BY"
        ) == {(key_id, owner_id)}
        assert check_rels(
            neo4j_session, "FireworksAccount", "id", owner_label, "user_id", "RESOURCE"
        ) == {(ACCOUNT_ID, owner_id)}

    # Act
    with _fireworks_api({users_endpoint: {}, key_endpoint: {}}):
        cartography.intel.fireworks.start_fireworks_ingestion(
            neo4j_session, _config(TEST_UPDATE_TAG_2 + 1)
        )

    # Assert
    for label in ("FireworksApiKey", "FireworksUser", "FireworksServiceAccount"):
        assert check_nodes(neo4j_session, label, ["id"]) == set()
