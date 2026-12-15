import base64
import binascii
import hashlib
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
from cartography.models.vultr.ssh_key import VultrSSHKeySchema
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
    load_ssh_keys(
        neo4j_session,
        (key for page in get_ssh_keys(session) for key in transform_ssh_keys(page)),
        account_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get_ssh_keys(session: requests.Session) -> Iterator[list[dict[str, Any]]]:
    return get_paginated(session, "/ssh-keys", "ssh_keys")


def transform_ssh_keys(page: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for key in page:
        public_key = empty_to_none(key.get("ssh_key"))
        result.append(
            {
                "id": key["id"],
                "name": empty_to_none(key.get("name")),
                "ssh_key": public_key,
                "fingerprint": _sha256_fingerprint(public_key),
                "date_created": key.get("date_created"),
            },
        )
    return result


def _sha256_fingerprint(public_key: str | None) -> str | None:
    """Return the OpenSSH SHA256 fingerprint of a `<type> <base64> [comment]` key."""
    if not public_key:
        return None
    parts = public_key.split()
    if len(parts) < 2:
        return None
    try:
        blob = base64.b64decode(parts[1], validate=True)
    except (binascii.Error, ValueError):
        logger.debug("Vultr SSH key is not in OpenSSH format; no fingerprint.")
        return None
    digest = base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    return f"SHA256:{digest}"


@timeit
def load_ssh_keys(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VultrSSHKeySchema(),
        data,
        lastupdated=update_tag,
        ACCOUNT_ID=account_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(VultrSSHKeySchema(), common_job_parameters).run(
        neo4j_session,
    )
