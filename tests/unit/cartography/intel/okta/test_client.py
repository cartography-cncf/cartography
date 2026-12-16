import asyncio
import json
import logging
from dataclasses import dataclass
from dataclasses import field
from functools import cache
from typing import Any
from unittest.mock import MagicMock

import jwt
import okta.dpop
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from multidict import CIMultiDict
from okta.http_client import HTTPClient

from cartography.config import Config
from cartography.intel import okta as okta_intel
from cartography.intel.okta.common import _load_dpop_signing_key
from cartography.intel.okta.common import get_raw_json
from cartography.intel.okta.common import is_oauth_token_error
from cartography.intel.okta.common import OKTA_OAUTH_DEFAULT_SCOPES
from cartography.intel.okta.common import OktaApiError

TOKEN_URL = "https://acme.okta.com/oauth2/v1/token"
ORG_URL = "https://acme.okta.com/api/v1/org"


@cache
def _private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _private_key_pem() -> str:
    return (
        _private_key()
        .private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        .decode()
    )


@dataclass
class _Response:
    status: int
    body: dict[str, Any]
    content_type: str = "application/json"
    headers: CIMultiDict[str] = field(default_factory=CIMultiDict)
    links: dict[str, Any] = field(default_factory=dict)
    reason: str = "OK"


@dataclass
class _Request:
    url: str
    headers: dict[str, str]
    form: dict[str, str]
    timeout_seconds: float | None


class _FakeOktaApi:
    """
    Stands in for Okta's HTTP API at the SDK transport, so tests see the
    requests Cartography's client actually sends.
    """

    def __init__(self) -> None:
        self.requests: list[_Request] = []
        self.token_error: dict[str, str] | None = None
        self.ungranted_scopes: set[str] = set()
        self.rate_limited_api_requests = 0
        self.used_proof_ids: set[str] = set()

    def reject_token(self, error: str, description: str) -> None:
        self.token_error = {"error": error, "error_description": description}

    def reject_token_requests_for(self, scope: str) -> None:
        self.ungranted_scopes.add(scope)

    def rate_limit_next_api_request(self) -> None:
        self.rate_limited_api_requests += 1

    async def send_request(
        self,
        http_client: HTTPClient,
        request: dict[str, Any],
    ) -> tuple[None, _Response, str, None]:
        headers = {**http_client._default_headers, **request["headers"]}
        self.requests.append(
            _Request(
                request["url"],
                headers,
                request.get("form") or {},
                http_client._timeout.total,
            ),
        )
        proof_id = (
            _dpop_proof_claims(headers["DPoP"])["jti"] if "DPoP" in headers else None
        )
        if request["url"] != TOKEN_URL and proof_id in self.used_proof_ids:
            # Okta accepts each DPoP proof once.
            response = _Response(400, {})
        elif request["url"] != TOKEN_URL and self.rate_limited_api_requests:
            self.rate_limited_api_requests -= 1
            response = _Response(
                429,
                {"errorCode": "E0000047", "errorSummary": "API call exceeded"},
                headers=CIMultiDict(
                    {
                        "Date": "Thu, 01 Jan 1970 00:00:02 GMT",
                        "X-Rate-Limit-Reset": "1",
                    },
                ),
            )
        elif request["url"] != TOKEN_URL:
            response = _Response(200, {})
        elif self.token_error:
            response = _Response(400, self.token_error)
        elif self.ungranted_scopes & set(request["form"]["scope"].split()):
            response = _Response(
                400,
                {
                    "error": "invalid_scope",
                    "error_description": "The following scopes are not allowed.",
                },
            )
        else:
            # Okta binds the token with DPoP when the request carries a proof.
            token_type = "DPoP" if "DPoP" in headers else "Bearer"
            response = _Response(
                200,
                {
                    "access_token": "fake-access-token",
                    "token_type": token_type,
                    "expires_in": 3600,
                },
            )
        if proof_id:
            self.used_proof_ids.add(proof_id)
        return None, response, json.dumps(response.body), None


@pytest.fixture
def okta_api(monkeypatch):
    api = _FakeOktaApi()

    async def send_request(http_client: HTTPClient, request: dict[str, Any]):
        return await api.send_request(http_client, request)

    monkeypatch.setattr(HTTPClient, "send_request", send_request)
    # The SDK generates a 3072-bit DPoP key per client, which takes seconds.
    monkeypatch.setattr(okta.dpop, "RSA_KEY_SIZE_BITS", 2048)
    return api


def _config(**kwargs: Any) -> Config:
    return Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=1,
        okta_org_id="acme",
        **kwargs,
    )


def _oauth_config(**kwargs: Any) -> Config:
    return _config(
        okta_client_id="0oaclient",
        okta_private_key=_private_key_pem(),
        **kwargs,
    )


def _fetch_org(config: Config) -> None:
    client = okta_intel.create_okta_client(config)
    asyncio.run(get_raw_json(client, "/api/v1/org"))


class _SyncStopped(Exception):
    pass


@pytest.fixture
def stop_after_authentication(monkeypatch):
    """End the ingestion once the organization step has fetched a token.

    The fake API cannot serve the rest of the sync.
    """

    def stop(*args: Any, **kwargs: Any) -> None:
        raise _SyncStopped

    monkeypatch.setattr(okta_intel.users, "sync_okta_users", stop)


def _dpop_proof_claims(proof: str) -> dict[str, Any]:
    public_key = jwt.PyJWK(jwt.get_unverified_header(proof)["jwk"], "RS256").key
    return jwt.decode(proof, public_key, algorithms=["RS256"])


def test_api_token_authenticates_with_ssws(okta_api: _FakeOktaApi) -> None:
    # Act
    _fetch_org(_config(okta_api_key="00token"))

    # Assert
    (request,) = okta_api.requests
    assert request.url == ORG_URL
    assert request.headers["Authorization"] == "SSWS 00token"


@pytest.mark.parametrize(  # type: ignore[misc]
    "config",
    [_config(okta_api_key="00token"), _oauth_config()],
    ids=["api-token", "oauth"],
)
def test_every_request_is_bounded_by_a_timeout(
    okta_api: _FakeOktaApi,
    config: Config,
) -> None:
    # Act
    _fetch_org(config)

    # Assert
    assert [r.timeout_seconds for r in okta_api.requests] == [300] * len(
        okta_api.requests
    )


def test_oauth_token_request_is_signed_with_the_service_app_key(
    okta_api: _FakeOktaApi,
) -> None:
    # Act
    _fetch_org(_oauth_config(okta_private_key_id="key-1"))

    # Assert
    token_request, _ = okta_api.requests
    assert token_request.url == TOKEN_URL
    assert token_request.form["grant_type"] == "client_credentials"
    assertion = token_request.form["client_assertion"]
    assert jwt.get_unverified_header(assertion)["kid"] == "key-1"
    claims = jwt.decode(
        assertion,
        _private_key().public_key(),
        algorithms=["RS256"],
        audience=TOKEN_URL,
    )
    assert claims["iss"] == "0oaclient"
    assert claims["sub"] == "0oaclient"


def test_oauth_token_request_asks_for_the_default_and_optional_scopes(
    okta_api: _FakeOktaApi,
) -> None:
    # Act
    _fetch_org(_oauth_config())

    # Assert
    token_request, _ = okta_api.requests
    assert token_request.form["scope"] == " ".join(
        [*OKTA_OAUTH_DEFAULT_SCOPES, "okta.agentPools.read"],
    )


def test_start_okta_ingestion_retries_without_a_refused_optional_scope(
    okta_api: _FakeOktaApi,
    stop_after_authentication: None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    okta_api.reject_token_requests_for("okta.agentPools.read")

    # Act
    with caplog.at_level(logging.WARNING), pytest.raises(_SyncStopped):
        okta_intel.start_okta_ingestion(
            MagicMock(),
            _oauth_config(okta_dpop_enabled=False),
        )

    # Assert
    refused, retried = (r for r in okta_api.requests if r.url == TOKEN_URL)
    assert "okta.agentPools.read" in refused.form["scope"]
    assert retried.form["scope"] == " ".join(OKTA_OAUTH_DEFAULT_SCOPES)
    assert "grant them to the service app" in caplog.text


def test_start_okta_ingestion_fails_when_a_configured_scope_is_refused(
    okta_api: _FakeOktaApi,
) -> None:
    # Arrange
    okta_api.reject_token_requests_for("okta.agentPools.read")

    # Act / Assert
    with pytest.raises(OktaApiError) as exc_info:
        okta_intel.start_okta_ingestion(
            MagicMock(),
            _oauth_config(
                okta_dpop_enabled=False,
                okta_scopes="okta.users.read,okta.agentPools.read",
            ),
        )
    assert exc_info.value.error_code == "invalid_scope"


def test_oauth_token_request_asks_for_configured_scopes(
    okta_api: _FakeOktaApi,
) -> None:
    # Act
    _fetch_org(_oauth_config(okta_scopes="okta.users.read,okta.groups.read"))

    # Assert
    token_request, _ = okta_api.requests
    assert token_request.form["scope"] == "okta.users.read okta.groups.read"


def test_oauth_requests_are_bound_with_dpop_by_default(
    okta_api: _FakeOktaApi,
) -> None:
    # Act
    _fetch_org(_oauth_config())

    # Assert
    token_request, api_request = okta_api.requests
    assert "DPoP" in token_request.headers
    assert api_request.headers["Authorization"] == "DPoP fake-access-token"
    proof_claims = _dpop_proof_claims(api_request.headers["DPoP"])
    assert proof_claims["htm"] == "GET"
    assert proof_claims["htu"] == ORG_URL


def test_rate_limited_dpop_request_is_retried_with_a_new_proof(
    okta_api: _FakeOktaApi,
) -> None:
    # Arrange
    okta_api.rate_limit_next_api_request()

    # Act
    _fetch_org(_oauth_config())

    # Assert
    assert [request.url for request in okta_api.requests] == [
        TOKEN_URL,
        ORG_URL,
        ORG_URL,
    ]


def test_oauth_requests_use_bearer_tokens_when_dpop_is_disabled(
    okta_api: _FakeOktaApi,
) -> None:
    # Act
    _fetch_org(_oauth_config(okta_dpop_enabled=False))

    # Assert
    token_request, api_request = okta_api.requests
    assert "DPoP" not in token_request.headers
    assert api_request.headers["Authorization"] == "Bearer fake-access-token"


def test_oauth_client_is_used_when_an_api_token_is_also_set(
    okta_api: _FakeOktaApi,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Act
    with caplog.at_level(logging.WARNING):
        _fetch_org(_oauth_config(okta_api_key="00token", okta_dpop_enabled=False))

    # Assert
    _, api_request = okta_api.requests
    assert api_request.headers["Authorization"] == "Bearer fake-access-token"
    assert "using the OAuth client" in caplog.text


def test_rejected_token_request_raises_an_oauth_token_error(
    okta_api: _FakeOktaApi,
) -> None:
    # Arrange
    okta_api.reject_token(
        "invalid_scope",
        "The following scopes are not allowed: okta.logStreams.read",
    )

    # Act
    with pytest.raises(OktaApiError) as exc_info:
        _fetch_org(_oauth_config(okta_dpop_enabled=False))

    # Assert
    assert exc_info.value.error_code == "invalid_scope"
    assert is_oauth_token_error(exc_info.value)


def test_start_okta_ingestion_explains_a_rejected_token_request(
    okta_api: _FakeOktaApi,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Arrange
    okta_api.reject_token("invalid_dpop_proof", "The DPoP proof JWT header is missing.")

    # Act
    with caplog.at_level(logging.ERROR), pytest.raises(OktaApiError):
        okta_intel.start_okta_ingestion(
            MagicMock(),
            _oauth_config(okta_dpop_enabled=False),
        )

    # Assert
    assert "OAuth access token (invalid_dpop_proof)" in caplog.text


def test_start_okta_ingestion_skips_without_an_org_id(
    okta_api: _FakeOktaApi,
) -> None:
    # Arrange
    config = _config(okta_api_key="00token")
    config.okta_org_id = None

    # Act
    okta_intel.start_okta_ingestion(MagicMock(), config)

    # Assert
    assert okta_api.requests == []


def test_dpop_proofs_are_signed_without_reparsing_the_key(
    okta_api: _FakeOktaApi,
) -> None:
    # Arrange
    _load_dpop_signing_key.cache_clear()
    generator = okta.dpop.DPoPProofGenerator({"dpopKeyRotationInterval": 86400})

    # Act
    first = generator.generate_proof_jwt("GET", ORG_URL, access_token="token")
    second = generator.generate_proof_jwt("GET", ORG_URL, access_token="token")

    # Assert
    assert _load_dpop_signing_key.cache_info().misses == 1
    assert _dpop_proof_claims(first)["htu"] == ORG_URL
    assert _dpop_proof_claims(second)["htu"] == ORG_URL
