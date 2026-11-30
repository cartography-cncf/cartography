from unittest.mock import call
from unittest.mock import MagicMock

import pytest
import requests

from cartography.intel.fireworks import secrets
from cartography.intel.fireworks.util import TIMEOUT


def _response(body: dict) -> MagicMock:
    response = MagicMock()
    response.json.return_value = body
    return response


def test_get_secrets_uses_server_page_size_and_follows_tokens():
    # Arrange
    api_session = MagicMock()
    api_session.get.side_effect = [
        _response({"secrets": [{"name": "first"}], "nextPageToken": "t1"}),
        _response({"secrets": [], "nextPageToken": "t2"}),
        _response({"secrets": [{"name": "last"}]}),
    ]
    base_url = "https://example/v1"
    account_id = "<account_id>"
    url = f"{base_url}/accounts/{account_id}/secrets"

    # Act
    results = secrets.get(api_session, base_url, account_id)

    # Assert
    assert results == [{"name": "first"}, {"name": "last"}]
    assert api_session.get.call_args_list == [
        call(url, params={}, timeout=TIMEOUT),
        call(url, params={"pageToken": "t1"}, timeout=TIMEOUT),
        call(url, params={"pageToken": "t2"}, timeout=TIMEOUT),
    ]


@pytest.mark.parametrize("status_code", [400, 500])
def test_get_secrets_propagates_errors_without_retrying(status_code):
    # Arrange
    api_session = MagicMock()
    response = requests.Response()
    response.status_code = status_code
    api_session.get.return_value = response

    # Act and assert
    with pytest.raises(requests.HTTPError) as error:
        secrets.get(api_session, "https://example/v1", "<account_id>")
    assert error.value.response.status_code == status_code
    api_session.get.assert_called_once()
