from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import HttpResponseError

from cartography.intel.azure.container_apps import get_container_apps


def _client_raising(code: str) -> MagicMock:
    error = HttpResponseError(message=code)
    error.error = MagicMock(code=code)
    client = MagicMock()
    client.container_apps.list_by_subscription.side_effect = error
    return client


@pytest.mark.parametrize(
    "code", ["DisallowedProvider", "MissingSubscriptionRegistration"]
)
def test_get_container_apps_skips_unavailable_provider(code):
    assert get_container_apps(_client_raising(code), "subscription-id") is None


def test_get_container_apps_reraises_unexpected_error():
    with pytest.raises(HttpResponseError):
        get_container_apps(_client_raising("AuthorizationFailed"), "subscription-id")
