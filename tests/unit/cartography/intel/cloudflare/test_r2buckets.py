import inspect
from unittest.mock import create_autospec

from cloudflare import Cloudflare
from cloudflare.resources.r2.buckets.buckets import BucketsResource
from cloudflare.resources.r2.buckets.domains.custom import CustomResource
from cloudflare.resources.r2.buckets.domains.managed import ManagedResource

import cartography.intel.cloudflare.r2buckets

ACCOUNT_ID = "account-id"


def _autospec_client() -> Cloudflare:
    # The integration tests use a bare MagicMock, which accepts any keyword
    # argument; autospeccing the SDK resources makes a renamed SDK parameter
    # fail here instead of at sync time.
    client = create_autospec(Cloudflare, instance=True)
    client.r2.buckets = create_autospec(BucketsResource, instance=True)
    client.r2.buckets.domains.managed = create_autospec(ManagedResource, instance=True)
    client.r2.buckets.domains.custom = create_autospec(CustomResource, instance=True)
    return client


def test_r2_calls_match_the_sdk_signatures():
    client = _autospec_client()
    client.r2.buckets.list.return_value.buckets = []
    client.r2.buckets.domains.custom.list.return_value.domains = []

    cartography.intel.cloudflare.r2buckets.get_jurisdiction_buckets(
        client, ACCOUNT_ID, "eu"
    )
    cartography.intel.cloudflare.r2buckets.get_managed_domain(
        client, ACCOUNT_ID, "bucket", "eu"
    )
    cartography.intel.cloudflare.r2buckets.get_custom_domains(
        client, ACCOUNT_ID, "bucket", "eu"
    )

    # Autospec raises TypeError on any keyword the SDK does not accept, so
    # reaching this point already proves the calls bind; also check the
    # jurisdiction reached the SDK under its current name.
    for method in (
        client.r2.buckets.list,
        client.r2.buckets.domains.managed.list,
        client.r2.buckets.domains.custom.list,
    ):
        assert method.call_args.kwargs["cf_r2_jurisdiction"] == "eu"


def test_sdk_still_names_the_jurisdiction_cf_r2_jurisdiction():
    for method in (
        BucketsResource.list,
        ManagedResource.list,
        CustomResource.list,
    ):
        assert "cf_r2_jurisdiction" in inspect.signature(method).parameters
