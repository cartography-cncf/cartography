import pytest
import requests

import cartography.intel.socketdev.dependencies as dependencies


@pytest.mark.parametrize("transient_status", [429, 500, 503])
def test_get_returns_every_page_when_a_page_fails_once(socket_api, transient_status):
    socket_api.script = [
        (200, {"rows": [{"id": "dep-1"}, {"id": "dep-2"}], "end": False}),
        (transient_status, {}),
        (200, {"rows": [{"id": "dep-3"}], "end": True}),
    ]

    result = dependencies.get("test-token")

    assert result == [{"id": "dep-1"}, {"id": "dep-2"}, {"id": "dep-3"}]


def test_get_raises_when_a_page_keeps_failing(socket_api):
    socket_api.script = [
        (200, {"rows": [{"id": "dep-1"}], "end": False}),
        *[(500, {})] * 10,
    ]

    with pytest.raises(requests.HTTPError, match="500 Server Error"):
        dependencies.get("test-token")
