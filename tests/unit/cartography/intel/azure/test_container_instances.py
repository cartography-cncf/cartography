from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import HttpResponseError

from cartography.intel.azure.container_instances import list_container_groups


def _client_raising(code: str) -> MagicMock:
    error = HttpResponseError(message=code)
    error.error = MagicMock(code=code)
    client = MagicMock()
    client.container_groups.list.side_effect = error
    return client


@pytest.mark.parametrize(
    "code", ["DisallowedProvider", "MissingSubscriptionRegistration"]
)
def test_list_container_groups_skips_unavailable_provider(code):
    assert list_container_groups(_client_raising(code), "subscription-id") is None


def test_list_container_groups_reraises_unexpected_error():
    with pytest.raises(HttpResponseError):
        list_container_groups(_client_raising("AuthorizationFailed"), "subscription-id")
