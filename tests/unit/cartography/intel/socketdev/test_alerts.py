import pytest

import cartography.intel.socketdev.alerts as alerts


@pytest.mark.parametrize(
    "failure",
    [503, "headers late", "body stalls", "body cut off"],
)
def test_get_returns_every_page_when_a_page_fails_once(socket_api, failure):
    socket_api.script = [
        (200, {"items": [{"id": "alert-1"}], "endCursor": "cursor-1"}),
        (failure, {"items": [{"id": "alert-2"}], "endCursor": None}),
        (200, {"items": [{"id": "alert-2"}], "endCursor": None}),
    ]

    result = alerts.get("test-token", "test-org")

    assert result == [{"id": "alert-1"}, {"id": "alert-2"}]


def test_get_reads_past_an_empty_page_until_the_cursor_ends(socket_api):
    socket_api.script = [
        (200, {"items": [{"id": "alert-1"}], "endCursor": "cursor-1"}),
        (200, {"items": [], "endCursor": "cursor-2"}),
        (200, {"items": [{"id": "alert-2"}], "endCursor": None}),
    ]

    result = alerts.get("test-token", "test-org")

    assert result == [{"id": "alert-1"}, {"id": "alert-2"}]
