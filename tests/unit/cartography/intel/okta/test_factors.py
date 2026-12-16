import json
from http import HTTPStatus
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
from multidict import CIMultiDict
from okta.http_client import HTTPClient

import cartography.intel.okta.factors
from cartography.config import Config
from cartography.intel.okta import create_okta_client
from cartography.intel.okta.common import OktaApiError
from tests.data.okta.userfactors import SMS_FACTOR_WITH_ACTIVE_STATUS


def _okta_answer(
    status: int,
    body: Any,
    headers: dict[str, str] | None = None,
) -> tuple[None, SimpleNamespace, str, None]:
    response = SimpleNamespace(
        status=status,
        reason=HTTPStatus(status).phrase,
        content_type="application/json",
        headers=CIMultiDict(headers or {}),
        links={},
    )
    return None, response, json.dumps(body), None


@pytest.mark.parametrize(  # type: ignore[misc]
    ("failing_answer", "cleans_up"),
    [
        (
            _okta_answer(
                404,
                {"errorCode": "E0000007", "errorSummary": "Not found: Resource"},
            ),
            True,
        ),
        ((None, None, None, TimeoutError()), False),
        (
            # Okta asks for a 600 s wait, past the client's 300 s request timeout.
            _okta_answer(
                429,
                {"errorCode": "E0000047", "errorSummary": "API call exceeded"},
                {"Date": "Thu, 01 Jan 1970 00:00:01 GMT", "X-Rate-Limit-Reset": "601"},
            ),
            False,
        ),
    ],
    ids=["user-deleted", "request-timed-out", "rate-limited-past-the-timeout"],
)
@patch.object(cartography.intel.okta.factors, "_cleanup_okta_user_factors")
@patch.object(cartography.intel.okta.factors, "_load_okta_user_factors")
def test_sync_skips_user_whose_factors_cannot_be_fetched(
    mock_load: MagicMock,
    mock_cleanup: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    failing_answer: tuple[Any, ...],
    cleans_up: bool,
) -> None:
    # Arrange
    answers = {
        "https://acme.okta.com/api/v1/users/failing/factors": failing_answer,
        "https://acme.okta.com/api/v1/users/live/factors": _okta_answer(
            200, [SMS_FACTOR_WITH_ACTIVE_STATUS]
        ),
    }

    async def send_request(_: HTTPClient, request: dict[str, Any]) -> Any:
        return answers[request["url"]]

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr(HTTPClient, "send_request", send_request)
    monkeypatch.setattr("cartography.intel.okta.common.asyncio.sleep", no_sleep)
    okta_client = create_okta_client(
        Config(
            neo4j_uri="bolt://localhost:7687",
            update_tag=1,
            okta_org_id="acme",
            okta_api_key="00token",
        ),
    )

    # Act
    cartography.intel.okta.factors.sync_okta_user_factors(
        okta_client,
        MagicMock(),
        {"UPDATE_TAG": 1, "OKTA_ORG_ID": "acme"},
        ["failing", "live"],
    )

    # Assert
    loaded = mock_load.call_args.args[1]
    assert [(factor["user_id"], factor["id"]) for factor in loaded] == [
        ("live", "sms1standard0Ab2Cd4"),
    ]
    assert mock_cleanup.called is cleans_up


@patch.object(
    cartography.intel.okta.factors,
    "_get_okta_user_factors",
    new_callable=AsyncMock,
)
def test_sync_reraises_other_factor_api_errors(mock_get_factors: AsyncMock) -> None:
    # Arrange
    mock_get_factors.side_effect = OktaApiError(
        "list_factors", SimpleNamespace(error_code="E0000011")
    )

    # Act and assert
    with pytest.raises(OktaApiError):
        cartography.intel.okta.factors.sync_okta_user_factors(
            MagicMock(), MagicMock(), {"UPDATE_TAG": 1, "OKTA_ORG_ID": "org"}, ["user"]
        )
