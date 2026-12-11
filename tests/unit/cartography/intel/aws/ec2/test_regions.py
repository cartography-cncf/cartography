from unittest import mock

import botocore.exceptions

from cartography.intel.aws.ec2 import get_reachable_regions

TEST_ACCOUNT_ID = "123456789012"


def _session_with_probe_errors(errors_by_region):
    def make_client(service_name, region_name, config):
        client = mock.MagicMock()
        client.describe_availability_zones.side_effect = errors_by_region.get(
            region_name,
        )
        return client

    session = mock.MagicMock()
    session.client.side_effect = make_client
    return session


def test_get_reachable_regions_drops_regions_whose_endpoints_refuse_connections():
    session = _session_with_probe_errors(
        {
            "me-south-1": botocore.exceptions.EndpointConnectionError(
                endpoint_url="https://ec2.me-south-1.amazonaws.com/",
            ),
            "ap-east-1": botocore.exceptions.ConnectTimeoutError(
                endpoint_url="https://ec2.ap-east-1.amazonaws.com/",
            ),
            "eu-south-2": botocore.exceptions.ClientError(
                {"Error": {"Code": "UnauthorizedOperation", "Message": "denied"}},
                "DescribeAvailabilityZones",
            ),
        },
    )

    regions = get_reachable_regions(
        session,
        ["us-east-1", "me-south-1", "eu-south-2", "ap-east-1"],
        TEST_ACCOUNT_ID,
    )

    # An endpoint that answers with an error is reachable; the syncs handle the error.
    assert regions == ["us-east-1", "eu-south-2"]


def test_get_reachable_regions_keeps_every_region_when_none_is_reachable():
    session = _session_with_probe_errors(
        {
            region: botocore.exceptions.ProxyConnectionError(
                proxy_url="http://proxy.example.com:3128",
            )
            for region in ["us-east-1", "us-west-2"]
        },
    )

    regions = get_reachable_regions(
        session,
        ["us-east-1", "us-west-2"],
        TEST_ACCOUNT_ID,
    )

    assert regions == ["us-east-1", "us-west-2"]
