import json
from typing import Any

import pytest
import requests
from requests.adapters import HTTPAdapter

from cartography.intel.anthropic.workspaces import EFS_BETA
from cartography.intel.anthropic.workspaces import get
from cartography.intel.anthropic.workspaces import sync
from cartography.intel.anthropic.workspaces import transform

BASE_URL = "https://api.anthropic.com/v1"
TOKEN_URL = f"{BASE_URL}/oauth/token"


class _StubWorkspacesApi(HTTPAdapter):
    def __init__(self, responses: list[tuple[int, dict[str, Any], str | None]]) -> None:
        super().__init__()
        self._responses = iter(responses)
        self.seen_betas: list[str | None] = []

    def send(self, request, **kwargs):
        self.seen_betas.append(request.headers.get("anthropic-beta"))
        status_code, payload, override_url = next(self._responses)
        response = requests.Response()
        response.status_code = status_code
        response.url = override_url or request.url
        response.headers["anthropic-organization-id"] = "org_test"
        response._content = json.dumps(payload).encode()
        response.request = request
        return response


def _session(
    responses: list[tuple[int, dict[str, Any], str | None]],
) -> tuple[requests.Session, _StubWorkspacesApi]:
    api = _StubWorkspacesApi(responses)
    session = requests.Session()
    session.mount("https://", api)
    return session, api


def test_transform_flattens_unrestricted_geos_and_missing_efs():
    [workspace] = transform(
        [
            {
                "id": "wrkspc_test",
                "data_residency": {
                    "allowed_inference_geos": "unrestricted",
                    "default_inference_geo": "global",
                    "workspace_geo": "us",
                },
                "external_key_id": None,
            }
        ]
    )

    assert workspace["allowed_inference_geos"] == ["unrestricted"]
    assert workspace["default_inference_geo"] == "global"
    assert workspace["external_key_id"] is None
    assert workspace["user_profile_id"] is None
    assert workspace["human_review"] is None
    assert workspace["safeguards_storage"] is None
    assert workspace["safeguards_external_storage_id"] is None
    assert workspace["transcripts_storage"] is None
    assert workspace["transcripts_external_storage_id"] is None


def test_transform_preserves_cmek_user_profile_and_full_efs_fields():
    [workspace] = transform(
        [
            {
                "id": "wrkspc_full",
                "data_residency": {
                    "allowed_inference_geos": ["us"],
                    "default_inference_geo": "us",
                    "workspace_geo": "us",
                },
                "external_key_id": "ekey_01SDCCSbTxrXDpWc1phhtcfK",
                "user_profile_id": "uprof_01SDCCSbTxrXDpWc1phhtcfK",
                "inference_data_privacy": {
                    "human_review": {"type": "enabled"},
                    "safeguards_storage": {
                        "type": "external",
                        "external_storage_id": "estrg_safeguards",
                    },
                    "transcripts_storage": {
                        "type": "external",
                        "external_storage_id": "estrg_transcripts",
                    },
                },
            }
        ]
    )

    assert workspace["workspace_geo"] == "us"
    assert workspace["default_inference_geo"] == "us"
    assert workspace["allowed_inference_geos"] == ["us"]
    assert workspace["external_key_id"] == "ekey_01SDCCSbTxrXDpWc1phhtcfK"
    assert workspace["user_profile_id"] == "uprof_01SDCCSbTxrXDpWc1phhtcfK"
    assert workspace["human_review"] == "enabled"
    assert workspace["safeguards_storage"] == "external"
    assert workspace["safeguards_external_storage_id"] == "estrg_safeguards"
    assert workspace["transcripts_storage"] == "external"
    assert workspace["transcripts_external_storage_id"] == "estrg_transcripts"


@pytest.mark.parametrize(
    "privacy_payload",
    [
        None,
        False,
        {},
        {
            "human_review": None,
            "safeguards_storage": None,
            "transcripts_storage": None,
        },
        {
            "human_review": False,
            "safeguards_storage": False,
            "transcripts_storage": False,
        },
    ],
)
def test_transform_handles_null_and_false_efs_values(privacy_payload):
    [workspace] = transform(
        [
            {
                "id": "wrkspc_null_efs",
                "data_residency": None,
                "inference_data_privacy": privacy_payload,
            }
        ]
    )

    assert workspace["workspace_geo"] is None
    assert workspace["default_inference_geo"] is None
    assert workspace["allowed_inference_geos"] is None
    assert workspace["external_key_id"] is None
    assert workspace["user_profile_id"] is None
    assert workspace["human_review"] is None
    assert workspace["safeguards_storage"] is None
    assert workspace["safeguards_external_storage_id"] is None
    assert workspace["transcripts_storage"] is None
    assert workspace["transcripts_external_storage_id"] is None


def test_get_sends_efs_beta_header_across_pages():
    session, api = _session(
        [
            (
                200,
                {"data": [{"id": "wrkspc_1"}], "has_more": True, "last_id": "wrkspc_1"},
                None,
            ),
            (
                200,
                {
                    "data": [{"id": "wrkspc_2"}],
                    "has_more": False,
                    "last_id": "wrkspc_2",
                },
                None,
            ),
        ]
    )

    org_id, workspaces, beta_accepted = get(session, BASE_URL)

    assert org_id == "org_test"
    assert [w["id"] for w in workspaces] == ["wrkspc_1", "wrkspc_2"]
    assert beta_accepted is True
    assert api.seen_betas == [EFS_BETA, EFS_BETA]


BETA_REJECTION_MESSAGE = (
    f"Unexpected value(s) `{EFS_BETA}` for the `anthropic-beta` header. "
    "Please consult our documentation or try again without the header."
)


def _beta_rejection(status_code: int, message: str = BETA_REJECTION_MESSAGE) -> dict:
    return {
        "type": "error",
        "error": {
            "type": (
                "invalid_request_error" if status_code == 400 else "permission_error"
            ),
            "message": message,
        },
    }


@pytest.mark.parametrize(
    "message",
    [
        BETA_REJECTION_MESSAGE,
        f"The {EFS_BETA} beta is not available to this organization.",
        "Unsupported value in the Anthropic-Beta header.",
    ],
    ids=["current-wording", "names-the-beta", "names-the-header"],
)
@pytest.mark.parametrize("status_code", [400, 403])
def test_get_retries_without_beta_header_when_rejected(status_code, message):
    session, api = _session(
        [
            (status_code, _beta_rejection(status_code, message), None),
            (
                200,
                {"data": [{"id": "wrkspc_1"}], "has_more": True, "last_id": "wrkspc_1"},
                None,
            ),
            (
                200,
                {
                    "data": [{"id": "wrkspc_2"}],
                    "has_more": False,
                    "last_id": "wrkspc_2",
                },
                None,
            ),
        ]
    )

    org_id, workspaces, beta_accepted = get(session, BASE_URL)

    assert org_id == "org_test"
    assert [w["id"] for w in workspaces] == ["wrkspc_1", "wrkspc_2"]
    assert beta_accepted is False
    assert api.seen_betas == [EFS_BETA, None, None]


@pytest.mark.parametrize(
    ("status_code", "payload", "override_url"),
    [
        (401, _beta_rejection(400), None),
        (404, _beta_rejection(400), None),
        (400, _beta_rejection(400), TOKEN_URL),
        (403, _beta_rejection(403), TOKEN_URL),
        (400, {"type": "error"}, None),
        (
            400,
            _beta_rejection(400, "limit: Input should be less than or equal to 1000"),
            None,
        ),
        (
            403,
            {
                "type": "error",
                "error": {"type": "permission_error", "message": "Not authorized."},
            },
            None,
        ),
    ],
)
def test_get_does_not_retry_non_beta_errors(status_code, payload, override_url):
    # Arrange
    session, api = _session([(status_code, payload, override_url)])

    # Act
    with pytest.raises(requests.HTTPError) as exc_info:
        get(session, BASE_URL)

    # Assert
    assert exc_info.value.response.status_code == status_code
    assert api.seen_betas == [EFS_BETA]


def test_sync_propagates_mid_pagination_beta_rejection():
    # Arrange
    session, api = _session(
        [
            (200, {"data": [{"id": "w1"}], "has_more": True, "last_id": "w1"}, None),
            (403, _beta_rejection(403), None),
        ]
    )

    # Act
    with pytest.raises(requests.HTTPError) as exc_info:
        sync(None, session, {"BASE_URL": BASE_URL, "UPDATE_TAG": 1})

    # Assert
    assert exc_info.value.response.status_code == 403
    assert api.seen_betas == [EFS_BETA, EFS_BETA]


def test_get_raises_when_fallback_also_fails():
    session, api = _session(
        [
            (403, _beta_rejection(403), None),
            (403, {"type": "error"}, None),
        ]
    )

    with pytest.raises(requests.HTTPError) as exc_info:
        get(session, BASE_URL)

    assert exc_info.value.response.status_code == 403
    assert api.seen_betas == [EFS_BETA, None]
