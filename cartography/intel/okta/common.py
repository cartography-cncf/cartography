from __future__ import annotations

import asyncio
import json
import logging
from functools import lru_cache
from typing import Any
from typing import Awaitable
from typing import Callable
from urllib.parse import urlencode

import okta.dpop
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from okta.errors.http_error import HTTPError
from okta.errors.okta_api_error import OktaAPIError
from okta.models.application import Application
from okta.models.application_json_converter import ApplicationJsonConverter
from okta.models.authenticator_key_tac_all_of_provider import (
    AuthenticatorKeyTacAllOfProvider,
)
from okta.models.bookmark_application_settings import BookmarkApplicationSettings
from okta.models.bookmark_application_settings_application import (
    BookmarkApplicationSettingsApplication,
)
from okta.models.device import Device
from okta.models.device_list import DeviceList
from okta.models.device_profile import DeviceProfile
from okta.models.open_id_connect_application_settings import (
    OpenIdConnectApplicationSettings,
)
from okta.models.open_id_connect_application_settings_client import (
    OpenIdConnectApplicationSettingsClient,
)
from okta.models.saml_application_settings import SamlApplicationSettings
from okta.models.saml_application_settings_sign_on import SamlApplicationSettingsSignOn
from okta.models.swa_application_settings import SwaApplicationSettings
from okta.models.swa_application_settings_application import (
    SwaApplicationSettingsApplication,
)
from okta.models.user_factor import UserFactor
from okta.models.user_factor_call import UserFactorCall
from okta.models.user_factor_email import UserFactorEmail
from okta.models.user_factor_push import UserFactorPush
from okta.models.user_factor_security_question import UserFactorSecurityQuestion
from okta.models.user_factor_signed_nonce import UserFactorSignedNonce
from okta.models.user_factor_sms import UserFactorSMS
from okta.models.user_factor_token import UserFactorToken
from okta.models.user_factor_token_hardware import UserFactorTokenHardware
from okta.models.user_factor_token_hotp import UserFactorTokenHOTP
from okta.models.user_factor_token_software_totp import UserFactorTokenSoftwareTOTP
from okta.models.user_factor_u2_f import UserFactorU2F
from okta.models.user_factor_web import UserFactorWeb
from okta.models.user_factor_web_authn import UserFactorWebAuthn
from okta.pagination import PaginationHelper
from okta.request_executor import RequestExecutor

logger = logging.getLogger(__name__)

OKTA_RESOURCE_NOT_FOUND_ERROR_CODE = "E0000007"
# Returned when the API token or OAuth client lacks the scope an endpoint needs.
OKTA_MISSING_SCOPE_ERROR_CODE = "E0000006"
# Logged with a resource name and the scope it needs when Okta refuses it.
OKTA_MISSING_SCOPE_WARNING = (
    "Skipping %s because Okta denied the request. OAuth service app: grant the "
    "app the %s scope, add that scope to --okta-scopes if you set that option, "
    "and give the app an admin role that can read this resource. API token: "
    "create the token as an admin whose role can read this resource."
)

# Read-only scopes that the Okta sync needs. An OAuth service app must be
# granted all of them.
OKTA_OAUTH_DEFAULT_SCOPES = (
    "okta.apiTokens.read",
    "okta.apps.read",
    "okta.authenticators.read",
    "okta.devices.read",
    "okta.groups.read",
    "okta.logStreams.read",
    "okta.networkZones.read",
    "okta.policies.read",
    "okta.roles.read",
    "okta.trustedOrigins.read",
    "okta.userTypes.read",
    "okta.users.read",
)

# Read-only scopes requested with the defaults unless --okta-scopes is set. A
# service app without one still syncs: only the resource that needs it is skipped.
OKTA_OAUTH_OPTIONAL_SCOPES = ("okta.agentPools.read",)

# Token endpoint error returned when the app was not granted a requested scope.
OKTA_OAUTH_INVALID_SCOPE_ERROR_CODE = "invalid_scope"

# Token endpoint errors returned when an OAuth service app cannot get an access
# token: unknown client ID or key, scopes not granted, or a DPoP mismatch.
_OKTA_OAUTH_TOKEN_ERROR_CODES = frozenset(
    {
        "invalid_client",
        "invalid_dpop_proof",
        "invalid_grant",
        "invalid_scope",
        "unauthorized_client",
    }
)

# UserFactor and every model the factorType discriminator can resolve to. Each
# subclass owns its own copy of the inherited FieldInfo, so all of them must be
# patched individually.
_USER_FACTOR_MODELS = (
    UserFactor,
    UserFactorCall,
    UserFactorEmail,
    UserFactorPush,
    UserFactorSecurityQuestion,
    UserFactorSignedNonce,
    UserFactorSMS,
    UserFactorToken,
    UserFactorTokenHardware,
    UserFactorTokenHOTP,
    UserFactorTokenSoftwareTOTP,
    UserFactorU2F,
    UserFactorWeb,
    UserFactorWebAuthn,
)


def _make_fields_optional(model_cls: type[Any], *field_names: str) -> None:
    for field_name in field_names:
        field_info = model_cls.model_fields.get(field_name)
        if field_info and field_info.is_required():
            field_info.default = None
            field_info.annotation = field_info.annotation | None
    model_cls.model_rebuild(force=True)


def _relax_enum_fields(model_cls: type[Any], *field_names: str) -> None:
    """Retype optional enum fields as plain strings so unknown values are kept."""
    for field_name in field_names:
        field_info = model_cls.model_fields.get(field_name)
        if field_info:
            field_info.annotation = str | None
    model_cls.model_rebuild(force=True)


def _remove_field_validator(model_cls: type[Any], validator_name: str) -> None:
    validators = model_cls.__pydantic_decorators__.field_validators
    validators.pop(validator_name, None)


def _patch_okta_sdk_application_models() -> None:
    """Accept application response shapes returned by Okta but rejected by SDK 3.4.4."""
    _make_fields_optional(
        SamlApplicationSettingsSignOn,
        "allow_multiple_acs_endpoints",
        "assertion_signed",
        "honor_force_authn",
        "request_compressed",
        "response_signed",
    )
    _make_fields_optional(
        SwaApplicationSettingsApplication,
        "button_field",
        "password_field",
        "url",
        "username_field",
    )
    _make_fields_optional(BookmarkApplicationSettingsApplication, "url")
    _make_fields_optional(OpenIdConnectApplicationSettingsClient, "grant_types")
    BookmarkApplicationSettings.model_rebuild(force=True)
    OpenIdConnectApplicationSettings.model_rebuild(force=True)
    SamlApplicationSettings.model_rebuild(force=True)
    SwaApplicationSettings.model_rebuild(force=True)

    application_models = {
        Application,
        *ApplicationJsonConverter.SIGN_ON_MODE_MAPPING.values(),
    }
    for model_cls in application_models:
        _remove_field_validator(model_cls, "features_validate_enum")

    browser_plugin_model = ApplicationJsonConverter.SIGN_ON_MODE_MAPPING[
        "BROWSER_PLUGIN"
    ]
    _remove_field_validator(browser_plugin_model, "name_validate_enum")

    for model_cls in application_models:
        model_cls.model_rebuild(force=True)


def _patch_okta_sdk_user_factor_models() -> None:
    """Accept factor statuses returned by Okta but rejected by SDK 3.4.4."""
    # Okta sets FULFILLMENT_PENDING and FULFILLMENT_ERRORED on WebAuthn
    # preregistration factors, but UserFactorStatus only declares the seven
    # lifecycle values, so a single such factor aborts the whole okta sync.
    for model_cls in _USER_FACTOR_MODELS:
        _relax_enum_fields(model_cls, "status")


def _patch_okta_sdk_device_models() -> None:
    """Accept device platforms returned by Okta but rejected by SDK 3.4.x."""
    # Okta reports LINUX for Linux devices, but DevicePlatform only declares
    # ANDROID, IOS, MACOS and WINDOWS, so one Linux device aborts the whole
    # okta sync.
    _relax_enum_fields(DeviceProfile, "platform")
    Device.model_rebuild(force=True)
    DeviceList.model_rebuild(force=True)


def _patch_okta_sdk_authenticator_models() -> None:
    """Accept the uppercase TAC provider type returned by Okta."""
    _remove_field_validator(
        AuthenticatorKeyTacAllOfProvider,
        "type_validate_enum",
    )
    AuthenticatorKeyTacAllOfProvider.model_rebuild(force=True)


# DEPRECATED: Remove this Okta SDK 3.4.4 compatibility shim in v1.0.0 after
# okta/okta-sdk-python#546 and #574 are released upstream.
_patch_okta_sdk_application_models()
_patch_okta_sdk_user_factor_models()

# DEPRECATED: Remove this Okta SDK 3.x compatibility shim in v1.0.0 after
# okta/okta-sdk-python#579 is released upstream.
_patch_okta_sdk_authenticator_models()

# DEPRECATED: Remove this Okta SDK 3.x compatibility shim in v1.0.0 once
# DevicePlatform declares LINUX upstream.
_patch_okta_sdk_device_models()


@lru_cache(maxsize=4)
def _load_dpop_signing_key(pem: bytes) -> Any:
    return load_pem_private_key(pem, password=None)


_sdk_dpop_jwt_encode = okta.dpop.jwt_encode


def _jwt_encode_with_loaded_key(
    payload: Any,
    key: Any,
    *args: Any,
    **kwargs: Any,
) -> str:
    # The SDK passes its DPoP key as PEM bytes, so PyJWT parses and validates
    # the RSA key on every request (~60 ms each). Sign with a loaded key instead.
    if isinstance(key, bytes):
        key = _load_dpop_signing_key(key)
    return _sdk_dpop_jwt_encode(payload, key, *args, **kwargs)


# DEPRECATED: Remove this Okta SDK 3.4.4 performance shim in v1.0.0 once the SDK
# signs DPoP proofs with a loaded key.
okta.dpop.jwt_encode = _jwt_encode_with_loaded_key


class DPoPRetryRequestExecutor(RequestExecutor):
    """Request executor that signs a new DPoP proof for each retry."""

    # Okta SDK 3.4.4 retries a rate-limited request with the DPoP proof it signed for
    # the first attempt. Okta accepts a proof only once and answers the replay with
    # a 400, so one 429 during a sync would fail it.
    async def fire_request_helper(
        self,
        request: dict[str, Any],
        attempts: int,
        request_start_time: float,
    ) -> Any:
        if attempts and "DPoP" in request["headers"]:
            _, access_token = request["headers"]["Authorization"].split(" ", 1)
            proof = self._oauth.get_dpop_generator().generate_proof_jwt(
                http_method=request["method"],
                http_url=request["url"],
                access_token=access_token,
            )
            request["headers"]["DPoP"] = proof
        return await super().fire_request_helper(
            request,
            attempts,
            request_start_time,
        )


class OktaApiError(RuntimeError):
    """Okta API error that preserves the SDK error_code for callers."""

    def __init__(self, context: str, error: Any) -> None:
        self.context = context
        self.error = error
        self.error_code: str | None = getattr(error, "error_code", None)
        super().__init__(f"Okta API error in {context}: {error}")


def is_resource_not_found_error(error: OktaApiError) -> bool:
    return error.error_code == OKTA_RESOURCE_NOT_FOUND_ERROR_CODE


def is_missing_scope_error(error: OktaApiError) -> bool:
    if error.error_code == OKTA_MISSING_SCOPE_ERROR_CODE:
        return True
    # Okta answers an OAuth token that lacks an endpoint's scope with a 403 that
    # has no JSON body, so there is no error code: the reason is in the header.
    if not isinstance(error.error, HTTPError) or error.error.status != 403:
        return False
    challenge = (error.error.response_headers or {}).get("WWW-Authenticate", "")
    return "insufficient_scope" in challenge


def is_oauth_token_error(error: OktaApiError) -> bool:
    """Return True when Okta refused to issue an OAuth access token."""
    return error.error_code in _OKTA_OAUTH_TOKEN_ERROR_CODES


def _has_next_link(headers: Any) -> bool:
    if headers is None:
        return False
    link_header = headers.get("Link") or headers.get("link")
    if not link_header:
        return False
    if isinstance(link_header, (list, tuple)):
        link_header = ",".join(str(part) for part in link_header)
    return 'rel="next"' in link_header or "rel='next'" in link_header


def _next_page_cursor(response: Any) -> str | None:
    if response is None:
        return None
    cursor = PaginationHelper.extract_next_cursor(response.headers)
    if cursor:
        return cursor
    if _has_next_link(response.headers):
        raise OktaApiError(
            "collect_paginated",
            "advertised next page with unusable cursor",
        )
    return None


# The SDK request executor only retries 429s, so a single 5xx from Okta's edge,
# or one stalled connection cut off by the request timeout, would otherwise abort
# a sync that may be hundreds of pages in.
_TRANSIENT_ERROR_RETRIES = 3
_TRANSIENT_ERROR_BACKOFF_SECONDS = 1.0


def _is_transient_sdk_error(error: Any) -> bool:
    if isinstance(error, TimeoutError):
        return True
    return isinstance(error, (HTTPError, OktaAPIError)) and (error.status or 0) >= 500


# The SDK gives up on a request that has spent its whole requestTimeout, such as
# while waiting out 429s, with a bare Exception that carries only this message.
# Retrying it would wait out the same budget again, so only callers that skip use it.
_OKTA_SDK_REQUEST_TIMEOUT_MESSAGE = "Request Timeout exceeded."


def is_transient_error(error: OktaApiError) -> bool:
    """Return True when Okta timed out, rate limited past the timeout, or answered with a 5xx."""
    return (
        _is_transient_sdk_error(error.error)
        or str(error.error) == _OKTA_SDK_REQUEST_TIMEOUT_MESSAGE
    )


async def _call_retrying_transient_errors(
    api_method: Callable[..., Awaitable[tuple[Any, Any, Any]]],
    context: str,
    **kwargs: Any,
) -> tuple[Any, Any, Any]:
    for attempt in range(_TRANSIENT_ERROR_RETRIES):
        result = await api_method(**kwargs)
        error = result[2]
        if not _is_transient_sdk_error(error):
            return result
        delay = _TRANSIENT_ERROR_BACKOFF_SECONDS * 2**attempt
        logger.warning(
            "Okta %s failed with %r, retrying in %.0fs",
            context,
            error,
            delay,
        )
        await asyncio.sleep(delay)
    return await api_method(**kwargs)


async def collect_paginated(
    api_method: Callable[..., Awaitable[tuple[Any, Any, Any]]],
    limit: int = 200,
    **kwargs: Any,
) -> list[Any]:
    """
    Collect all items from an Okta SDK v3.x list method, raising on error.

    Okta SDK v3.x list methods return `(data, response, error)` and expose
    pagination via the Link header; the new ApiResponse does not offer
    `has_next()` / `next()` helpers, so callers must iterate cursors manually.
    """
    after = kwargs.pop("after", None)
    items: list[Any] = []
    while True:
        data, response, error = await _call_retrying_transient_errors(
            api_method, api_method.__name__, limit=limit, after=after, **kwargs
        )
        if error:
            raise OktaApiError(api_method.__name__, error)
        if data:
            items.extend(data)
        cursor = _next_page_cursor(response)
        if not cursor:
            break
        after = cursor
    return items


def raise_for_okta_error(error: Any, context: str) -> None:
    """Raise an OktaApiError if the Okta SDK returned an error object."""
    if error:
        raise OktaApiError(context, error)


async def _get_raw_json(okta_client: Any, url: str) -> tuple[Any, Any]:
    executor = okta_client.get_request_executor()

    # Each attempt builds a fresh request: under OAuth the request carries a
    # DPoP proof, which Okta refuses to accept twice.
    async def get_raw_page() -> tuple[Any, Any, Any]:
        request, error = await executor.create_request("GET", url, {}, {})
        raise_for_okta_error(error, url)
        return await executor.execute(request)

    response, body, error = await _call_retrying_transient_errors(get_raw_page, url)
    raise_for_okta_error(error, url)
    return response, json.loads(body) if body else None


async def get_raw_json(okta_client: Any, path: str) -> Any:
    """Fetch one Okta API resource as plain JSON through the SDK request executor."""
    _, body = await _get_raw_json(okta_client, path)
    return body


async def collect_raw_paginated(
    okta_client: Any,
    path: str,
    params: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """
    Collect every page of an Okta list endpoint as plain JSON dicts.

    Use this instead of the typed SDK list methods for resources whose SDK models
    validate nested enums strictly (policies, policy rules, network zones): a
    single value the SDK does not know yet would otherwise fail the whole sync.
    Requests still go through the SDK request executor, so authentication,
    retries, and rate limiting are unchanged.
    """
    url: str | None = f"{path}?{urlencode(params)}" if params else path
    items: list[dict[str, Any]] = []
    while url:
        response, page = await _get_raw_json(okta_client, url)
        if page:
            items.extend(page)
        next_link = response.links.get("next") if response is not None else None
        url = str(next_link["url"]) if next_link else None
    return items
