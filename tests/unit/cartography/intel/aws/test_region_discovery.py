from unittest.mock import MagicMock

from cartography.intel.aws import _autodiscover_account_regions


def test_autodiscovery_skips_unavailable_regions():
    boto3_session = MagicMock()
    boto3_session.client.return_value.describe_regions.return_value = {
        "Regions": [
            {"RegionName": "us-east-1"},
            {"RegionName": "me-south-1"},
            {"RegionName": "me-central-1"},
        ],
    }

    regions = _autodiscover_account_regions(boto3_session, "123456789012")

    assert regions == ["us-east-1", "me-central-1"]
