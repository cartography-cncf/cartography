import httpx
from cloudflare import Cloudflare

from cartography.intel.cloudflare import r2buckets
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_CUSTOM_DOMAINS
from tests.data.cloudflare.r2buckets import CLOUDFLARE_R2_MANAGED_DOMAINS

BUCKETS_PATH = "/client/v4/accounts/account/r2/buckets"


def test_sdk_scopes_every_r2_call_to_its_jurisdiction():
    # Arrange: keep the real SDK, which renamed its jurisdiction keyword in 5.8.0.
    calls = []

    def handler(request):
        jurisdiction = request.headers.get("cf-r2-jurisdiction")
        path = request.url.path.removeprefix(BUCKETS_PATH)
        calls.append((path, jurisdiction))
        if not path:
            result = {"buckets": CLOUDFLARE_R2_BUCKETS_BY_JURISDICTION[jurisdiction]}
        else:
            bucket_name, kind = path.removeprefix("/").split("/domains/")
            if kind == "managed":
                result = CLOUDFLARE_R2_MANAGED_DOMAINS[(jurisdiction, bucket_name)]
            else:
                result = {
                    "domains": CLOUDFLARE_R2_CUSTOM_DOMAINS[(jurisdiction, bucket_name)]
                }
        return httpx.Response(200, json={"success": True, "result": result})

    with Cloudflare(
        api_token="synthetic",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    ) as client:
        # Act
        buckets, listing_complete = r2buckets.get(client, "account")
        exposure, exposure_complete = r2buckets.get_exposure(client, buckets, "account")

    # Assert
    assert listing_complete is True
    assert exposure_complete is True
    assert {(bucket["jurisdiction"], bucket["name"]) for bucket in buckets} == {
        ("default", "donut-photos"),
        ("default", "nuclear-safety-reports"),
        ("eu", "donut-photos"),
    }
    assert exposure["account/default/donut-photos"]["public"] is True
    assert exposure["account/eu/donut-photos"]["public"] is False
    assert calls == [
        ("", "default"),
        ("", "eu"),
        ("", "fedramp"),
        ("/donut-photos/domains/managed", "default"),
        ("/donut-photos/domains/custom", "default"),
        ("/nuclear-safety-reports/domains/managed", "default"),
        ("/nuclear-safety-reports/domains/custom", "default"),
        ("/donut-photos/domains/managed", "eu"),
        ("/donut-photos/domains/custom", "eu"),
    ]
