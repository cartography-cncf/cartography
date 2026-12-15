import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.vultr.util import empty_to_none
from cartography.intel.vultr.util import get_paginated
from cartography.models.vultr.block_storage import VultrBlockStorageSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    session: requests.Session,
    account_id: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    """Sync block storage volumes. Instances must be loaded first."""
    load_block_storage(
        neo4j_session,
        (
            volume
            for page in get_block_storage(session)
            for volume in transform_block_storage(page)
        ),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_block_storage(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/blocks", "blocks")


def transform_block_storage(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": volume["id"],
            "label": empty_to_none(volume.get("label")),
            "region": volume.get("region"),
            "size_gb": volume.get("size_gb"),
            "status": volume.get("status"),
            "block_type": empty_to_none(volume.get("block_type")),
            "mount_id": empty_to_none(volume.get("mount_id")),
            "attached_to_instance": empty_to_none(volume.get("attached_to_instance")),
            "bootable": volume.get("bootable"),
            "os_id": volume.get("os_id") or None,
            "snapshot_id": empty_to_none(volume.get("snapshot_id")),
            "date_created": volume.get("date_created"),
        }
        for volume in page
    ]


@timeit
def load_block_storage(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrBlockStorageSchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrBlockStorageSchema(), common_job_parameters).run(
        neo4j_session,
    )
