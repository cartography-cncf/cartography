import logging
from concurrent.futures import ThreadPoolExecutor
from typing import List

import boto3
import botocore.client
import botocore.config
import botocore.exceptions

from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.util import timeit

logger = logging.getLogger(__name__)

# A region whose endpoint refuses connections fails every regional call, and syncs
# that treat a regional failure as transient then skip cleanup for the whole
# account on every run. Probing once with short timeouts finds such a region
# before any sync calls it.
REGION_PROBE_CONFIG = botocore.config.Config(
    connect_timeout=5,
    read_timeout=30,
    retries={"max_attempts": 2, "mode": "standard"},
)
REGION_PROBE_MAX_WORKERS = 16
UNREACHABLE_ENDPOINT_ERRORS = (
    botocore.exceptions.ConnectTimeoutError,
    botocore.exceptions.EndpointConnectionError,
    botocore.exceptions.ProxyConnectionError,
)


@timeit
def get_ec2_regions(boto3_session: boto3.session.Session) -> List[str]:
    client = create_boto3_client(boto3_session, "ec2")
    result = client.describe_regions()
    return [r["RegionName"] for r in result["Regions"]]


def _is_region_reachable(client: botocore.client.BaseClient) -> bool:
    try:
        client.describe_availability_zones()
    except UNREACHABLE_ENDPOINT_ERRORS:
        return False
    except (botocore.exceptions.BotoCoreError, botocore.exceptions.ClientError):
        # The endpoint answered, or failed after connecting. The syncs handle
        # these errors themselves.
        return True
    return True


@timeit
def get_reachable_regions(
    boto3_session: boto3.session.Session,
    regions: List[str],
    account_id: str,
) -> List[str]:
    if not regions:
        return []

    # Clients are thread safe, but sessions are not, so create every client first.
    clients = [
        create_boto3_client(
            boto3_session,
            "ec2",
            region_name=region,
            config=REGION_PROBE_CONFIG,
        )
        for region in regions
    ]
    with ThreadPoolExecutor(
        max_workers=min(len(regions), REGION_PROBE_MAX_WORKERS),
    ) as executor:
        reachable = list(executor.map(_is_region_reachable, clients))

    if not any(reachable):
        # Every region failing points at this host's network or proxy rather than
        # at AWS, so keep the regions and let the syncs report the failure.
        logger.warning(
            "No AWS region endpoint was reachable for account %s. Syncing all %d "
            "regions anyway.",
            account_id,
            len(regions),
        )
        return list(regions)

    reachable_regions = [
        region for region, ok in zip(regions, reachable, strict=True) if ok
    ]
    unreachable_regions = [
        region for region in regions if region not in reachable_regions
    ]
    if unreachable_regions:
        logger.warning(
            "Skipping AWS regions %s for account %s because their endpoints are "
            "unreachable. Data from these regions is removed by cleanup.",
            ", ".join(unreachable_regions),
            account_id,
        )
    return reachable_regions
