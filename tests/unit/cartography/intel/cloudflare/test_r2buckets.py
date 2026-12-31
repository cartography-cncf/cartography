import httpx
from cloudflare import Cloudflare

from cartography.intel.cloudflare import r2buckets
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_CUSTOM_DOMAINS
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_MANAGED_DOMAINS

BUCKETS = "/client/v4/accounts/account/r2/buckets"
DONUTS = f"{BUCKETS}/donut-photos/domains"
REPORTS = f"{BUCKETS}/nuclear-safety-reports/domains"


def test_sdk_scopes_every_r2_call_to_its_jurisdiction():
    # Arrange: keep the real SDK, which renamed its jurisdiction keyword in 5.8.0.
    # Each response is keyed by path and `cf-r2-jurisdiction` header, so a call
    # sent without the right header finds no response.
    responses = {
        (BUCKETS, "default"): {
            "buckets": CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION["default"],
        },
        (BUCKETS, "eu"): {"buckets": CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION["eu"]},
        (BUCKETS, "fedramp"): {
            "buckets": CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION["fedramp"],
        },
        (f"{DONUTS}/managed", "default"): CLOUDFLARE_R2_MANAGED_DOMAINS[
            ("default", "donut-photos")
        ],
        (f"{DONUTS}/custom", "default"): {
            "domains": CLOUDFLARE_R2_CUSTOM_DOMAINS[("default", "donut-photos")],
        },
        (f"{REPORTS}/managed", "default"): CLOUDFLARE_R2_MANAGED_DOMAINS[
            ("default", "nuclear-safety-reports")
        ],
        (f"{REPORTS}/custom", "default"): {
            "domains": CLOUDFLARE_R2_CUSTOM_DOMAINS[
                ("default", "nuclear-safety-reports")
            ],
        },
        (f"{DONUTS}/managed", "eu"): CLOUDFLARE_R2_MANAGED_DOMAINS[
            ("eu", "donut-photos")
        ],
        (f"{DONUTS}/custom", "eu"): {
            "domains": CLOUDFLARE_R2_CUSTOM_DOMAINS[("eu", "donut-photos")],
        },
    }
    requests = []

    def handler(request):
        key = (request.url.path, request.headers.get("cf-r2-jurisdiction"))
        requests.append(key)
        return httpx.Response(200, json={"success": True, "result": responses[key]})

    with Cloudflare(
        api_token="synthetic",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    ) as client:
        # Act
        buckets, listing_complete = r2buckets.get(client, "account")
        exposure, exposure_complete = r2buckets.get_exposure(client, buckets, "account")

    # Assert: every response was requested once, with its jurisdiction header
    assert listing_complete is True
    assert exposure_complete is True
    assert sorted(requests) == sorted(responses)
    assert {(bucket["jurisdiction"], bucket["name"]) for bucket in buckets} == {
        ("default", "donut-photos"),
        ("default", "nuclear-safety-reports"),
        ("eu", "donut-photos"),
    }
    assert exposure["account/default/donut-photos"]["public"] is True
    assert exposure["account/eu/donut-photos"]["public"] is False
