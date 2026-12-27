import httpx
import pytest
from cloudflare import Cloudflare

from cartography.intel.cloudflare import accounts
from tests.data.cloudflare.accounts import CLOUDFLARE_ACCOUNTS

ACCOUNT = CLOUDFLARE_ACCOUNTS[0]
OTHER_ACCOUNT = {**ACCOUNT, "id": "8a4b1f6e-3c2d-4e5f-9a0b-1c2d3e4f5a6b"}


@pytest.mark.parametrize(
    ("pages", "expected_ids", "expected_calls"),
    [
        pytest.param(
            {1: [ACCOUNT], 2: [ACCOUNT], 3: [ACCOUNT]},
            [ACCOUNT["id"]],
            [1, 2],
            id="account_token_repeats_its_account_on_every_page",
        ),
        pytest.param(
            {1: [ACCOUNT], 2: [OTHER_ACCOUNT], 3: []},
            [ACCOUNT["id"], OTHER_ACCOUNT["id"]],
            [1, 2, 3],
            id="user_token_pages_until_an_empty_page",
        ),
    ],
)
def test_get_stops_paging_when_no_new_account_is_returned(
    pages, expected_ids, expected_calls
):
    # Arrange: keep the real SDK paginator, which only stops on an empty page.
    calls = []

    def handler(request):
        assert request.url.path == "/client/v4/accounts"
        page = int(request.url.params.get("page", "1"))
        assert page in pages, f"SDK requested page {page}"
        calls.append(page)
        return httpx.Response(200, json={"success": True, "result": pages[page]})

    with Cloudflare(
        api_token="synthetic",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    ) as client:
        # Act
        result = accounts.get(client)

    # Assert
    assert [account["id"] for account in result] == expected_ids
    assert calls == expected_calls
