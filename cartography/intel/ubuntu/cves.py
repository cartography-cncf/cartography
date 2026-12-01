import logging
from collections.abc import Iterator
from typing import Any

import neo4j

from cartography.client.core.tx import load
from cartography.client.core.tx import read_single_value_tx
from cartography.client.core.tx import run_write_query
from cartography.intel.ubuntu.feed import FEED_ID
from cartography.intel.ubuntu.util import retryable_session
from cartography.models.ubuntu.cves import UbuntuCVESchema
from cartography.util import timeit

logger = logging.getLogger(__name__)
_TIMEOUT = (60, 60)
_PAGE_SIZE = 20
# When resuming an interrupted incremental pass, start this many records before the saved offset
# (two pages) so that small shifts in the result set cannot cause records to be skipped.
_RESUME_OVERLAP = 2 * _PAGE_SIZE
_SYNC_METADATA_ID = "UbuntuCVE_sync_metadata"


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_url: str,
    update_tag: int,
    common_job_parameters: dict[str, Any],
) -> None:
    logger.info("Starting Ubuntu CVE sync")

    metadata = get_sync_metadata(neo4j_session)

    if metadata["full_sync_complete"]:
        _run_incremental_sync(
            neo4j_session,
            api_url,
            update_tag,
            metadata["last_updated_at"],
            resume_offset=metadata["incremental_offset"],
            resume_watermark=metadata["incremental_watermark"],
            resume_anchor=metadata["incremental_anchor"],
        )
    else:
        _run_full_sync(neo4j_session, api_url, update_tag, metadata["full_sync_offset"])

    logger.info("Completed Ubuntu CVE sync")


def _run_full_sync(
    neo4j_session: neo4j.Session,
    api_url: str,
    update_tag: int,
    start_offset: int,
) -> None:
    if start_offset > 0:
        logger.info("Resuming full CVE sync from offset %d", start_offset)
    else:
        logger.info("Running full CVE ingestion")

    total = 0
    current_offset = start_offset
    for page in _fetch_cves(api_url, start_offset=start_offset):
        transformed = transform(page)
        load_cves(neo4j_session, transformed, update_tag)
        total += len(transformed)
        current_offset += _PAGE_SIZE
        save_sync_metadata(
            neo4j_session,
            update_tag,
            full_sync_complete=False,
            full_sync_offset=current_offset,
            last_updated_at=None,
        )

    watermark = _get_max_updated_at(neo4j_session)
    save_sync_metadata(
        neo4j_session,
        update_tag,
        full_sync_complete=True,
        full_sync_offset=0,
        last_updated_at=watermark,
    )
    logger.info(
        "Full sync complete: loaded %d Ubuntu CVEs (watermark=%s)",
        total,
        watermark,
    )


def _run_incremental_sync(
    neo4j_session: neo4j.Session,
    api_url: str,
    update_tag: int,
    last_updated_at: str | None,
    resume_offset: int = 0,
    resume_watermark: str | None = None,
    resume_anchor: str | None = None,
) -> None:
    """
    Load every CVE updated after `last_updated_at`, newest first.

    The API only supports offset pagination, so after a large upstream batch update this can take
    thousands of requests. To avoid starting over when one of them fails, progress is checkpointed
    after every page:

    - `incremental_offset`: the next offset to request.
    - `incremental_anchor`: the `updated_at` of the last record loaded.
    - `incremental_watermark`: the newest `updated_at` of the pass, taken from its first page.

    `last_updated_at` is left untouched until the pass completes, and it then becomes the pass
    watermark. The pass watermark is fixed when the pass starts and is never raised by a resumed
    page. CVEs that arrive between runs sort ahead of the saved offset and are not re-fetched by
    the resumed pass. They all have an `updated_at` newer than the pass watermark, so the next
    pass finds them from offset 0.

    See `_locate_resume_offset()` for how the resume position is chosen.
    """
    start_offset = 0
    resumed = False
    if resume_offset > 0 and resume_watermark is not None and resume_anchor is not None:
        start_offset = _locate_resume_offset(
            api_url,
            since=last_updated_at,
            saved_offset=resume_offset,
            anchor=resume_anchor,
        )
        # Rewinding all the way to 0 is a fresh pass, so its watermark is recomputed.
        resumed = start_offset > 0

    if resumed:
        logger.info(
            "Resuming incremental CVE sync from offset %d (saved offset=%d, watermark=%s)",
            start_offset,
            resume_offset,
            last_updated_at,
        )
    else:
        logger.info("Running incremental CVE sync (watermark=%s)", last_updated_at)

    total = 0
    current_offset = start_offset
    pass_watermark: str | None = resume_watermark if resumed else None
    seen_ids: set[str] = set()
    for page in _fetch_cves(
        api_url,
        since=last_updated_at,
        start_offset=start_offset,
    ):
        # Pages overlap when resuming, and the result set can shift while paging.
        new_cves = [cve for cve in page if cve["id"] not in seen_ids]
        seen_ids.update(cve["id"] for cve in new_cves)
        load_cves(neo4j_session, transform(new_cves), update_tag)
        total += len(new_cves)
        current_offset += len(page)

        if pass_watermark is None:
            pass_watermark = _extract_latest_updated_at(page)
        save_sync_metadata(
            neo4j_session,
            update_tag,
            full_sync_complete=True,
            full_sync_offset=0,
            last_updated_at=last_updated_at,
            incremental_offset=current_offset,
            incremental_watermark=pass_watermark,
            incremental_anchor=_extract_earliest_updated_at(page),
        )

    if pass_watermark:
        save_sync_metadata(
            neo4j_session,
            update_tag,
            full_sync_complete=True,
            full_sync_offset=0,
            last_updated_at=pass_watermark,
        )
        logger.info(
            "Incremental sync complete: loaded %d CVEs (new watermark=%s)",
            total,
            pass_watermark,
        )
    else:
        if resume_offset > 0:
            # Nothing was loaded; clear the stale checkpoint.
            save_sync_metadata(
                neo4j_session,
                update_tag,
                full_sync_complete=True,
                full_sync_offset=0,
                last_updated_at=last_updated_at,
            )
        logger.info("No new or updated CVEs found")


def _locate_resume_offset(
    api_url: str,
    *,
    since: str | None,
    saved_offset: int,
    anchor: str,
) -> int:
    """
    Choose the offset at which to resume an interrupted incremental pass.

    Records are sorted by `updated_at` descending, so records newer than `anchor` were all loaded
    before the interruption (or arrived afterwards, which the next pass handles). Starting at a
    position whose first record is strictly newer than `anchor` is therefore always safe.
    Equal is not enough: records can share a timestamp across a page boundary, and starting inside
    that group could skip members that sort before the start.

    CVEs arriving between runs push everything toward higher offsets, which only causes harmless
    re-loading. CVEs leaving the result set (for example, a status change) pull everything toward
    offset 0, so the saved offset may now be past the anchor. Start `_RESUME_OVERLAP` records
    before the saved offset, and keep doubling the rewind while the start is not strictly newer than
    the anchor. Return 0 when the rewind reaches the beginning.
    """
    session = retryable_session()
    rewind = _RESUME_OVERLAP
    while True:
        start = max(saved_offset - rewind, 0)
        if start == 0:
            return 0
        response = session.get(
            f"{api_url}/security/cves.json",
            params=_page_params(since, start),
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        cves = response.json().get("cves", [])
        first_updated_at = cves[0].get("updated_at") if cves else None
        if first_updated_at is not None and first_updated_at > anchor:
            return start
        logger.info(
            "Resume offset %d is not before the anchor (%s); rewinding further",
            start,
            anchor,
        )
        rewind *= 2


def _page_params(since: str | None, offset: int) -> dict[str, str]:
    """Query parameters for one page of `cves.json`: a full sync, or an incremental sync if `since` is set."""
    if since is None:
        base = {"limit": str(_PAGE_SIZE), "order": "ascending"}
    else:
        base = {
            "limit": str(_PAGE_SIZE),
            "sort_by": "updated",
            "order": "descending",
        }
    return {**base, "offset": str(offset)}


def get_sync_metadata(neo4j_session: neo4j.Session) -> dict[str, Any]:
    def _read_tx(tx: neo4j.ManagedTransaction) -> neo4j.Record | None:
        return tx.run(
            """
            MATCH (s:UbuntuSyncMetadata {id: $sync_id})
            RETURN s.full_sync_complete AS full_sync_complete,
                   s.full_sync_offset AS full_sync_offset,
                   s.last_updated_at AS last_updated_at,
                   s.incremental_offset AS incremental_offset,
                   s.incremental_watermark AS incremental_watermark,
                   s.incremental_anchor AS incremental_anchor
            """,
            sync_id=_SYNC_METADATA_ID,
        ).single()

    result = neo4j_session.execute_read(_read_tx)
    if result is None:
        return {
            "full_sync_complete": False,
            "full_sync_offset": 0,
            "last_updated_at": None,
            "incremental_offset": 0,
            "incremental_watermark": None,
            "incremental_anchor": None,
        }
    return {
        "full_sync_complete": result["full_sync_complete"] or False,
        "full_sync_offset": result["full_sync_offset"] or 0,
        "last_updated_at": result["last_updated_at"],
        "incremental_offset": result["incremental_offset"] or 0,
        "incremental_watermark": result["incremental_watermark"],
        "incremental_anchor": result["incremental_anchor"],
    }


def save_sync_metadata(
    neo4j_session: neo4j.Session,
    update_tag: int,
    *,
    full_sync_complete: bool,
    full_sync_offset: int,
    last_updated_at: str | None,
    incremental_offset: int = 0,
    incremental_watermark: str | None = None,
    incremental_anchor: str | None = None,
) -> None:
    """
    Persist sync progress. The incremental checkpoint fields default to "no checkpoint", so a call
    that omits them clears any checkpoint left by an interrupted incremental pass.
    """
    query = """
    MERGE (s:UbuntuSyncMetadata {id: $sync_id})
    ON CREATE SET s.firstseen = timestamp()
    SET s.full_sync_complete = $full_sync_complete,
        s.full_sync_offset = $full_sync_offset,
        s.last_updated_at = $last_updated_at,
        s.incremental_offset = $incremental_offset,
        s.incremental_watermark = $incremental_watermark,
        s.incremental_anchor = $incremental_anchor,
        s.lastupdated = $update_tag
    """
    run_write_query(
        neo4j_session,
        query,
        sync_id=_SYNC_METADATA_ID,
        full_sync_complete=full_sync_complete,
        full_sync_offset=full_sync_offset,
        last_updated_at=last_updated_at,
        incremental_offset=incremental_offset,
        incremental_watermark=incremental_watermark,
        incremental_anchor=incremental_anchor,
        update_tag=update_tag,
    )


def _extract_latest_updated_at(raw_cves: list[dict[str, Any]]) -> str | None:
    timestamps = [
        cve["updated_at"] for cve in raw_cves if cve.get("updated_at") is not None
    ]
    if not timestamps:
        return None
    return max(timestamps)


def _extract_earliest_updated_at(raw_cves: list[dict[str, Any]]) -> str | None:
    timestamps = [
        cve["updated_at"] for cve in raw_cves if cve.get("updated_at") is not None
    ]
    if not timestamps:
        return None
    return min(timestamps)


def _get_max_updated_at(neo4j_session: neo4j.Session) -> str | None:
    result = read_single_value_tx(
        neo4j_session,
        "MATCH (c:UbuntuCVE) RETURN max(c.updated_at) AS max_updated_at",
    )
    return str(result) if result is not None else None


@timeit
def _fetch_cves(
    api_url: str,
    *,
    since: str | None = None,
    start_offset: int = 0,
) -> Iterator[list[dict[str, Any]]]:
    """Yield pages of CVEs from the Ubuntu Security API.

    Full sync (since=None): fetches all CVEs sorted by published date ascending,
    starting from start_offset for resume capability.

    Incremental (since set): fetches CVEs updated after the watermark, sorted by
    updated_at descending, stopping when it reaches already-seen data.
    """
    offset = start_offset
    total_fetched = 0
    session = retryable_session()

    while True:
        logger.debug("Fetching Ubuntu CVEs at offset %d", offset)
        response = session.get(
            f"{api_url}/security/cves.json",
            params=_page_params(since, offset),
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        cves = data.get("cves", [])
        if not cves:
            break

        if since is not None:
            page: list[dict[str, Any]] = []
            found_old = False
            for cve in cves:
                cve_updated = cve.get("updated_at")
                if cve_updated is None or cve_updated <= since:
                    found_old = True
                    break
                page.append(cve)

            if page:
                yield page
                total_fetched += len(page)

            if found_old:
                break
        else:
            yield cves
            total_fetched += len(cves)
            if total_fetched + start_offset >= data.get("total_results", 0):
                break

        offset += _PAGE_SIZE

    logger.debug("Fetched %d Ubuntu CVEs", total_fetched)


@timeit
def transform(raw_cves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for cve in raw_cves:
        impact = cve.get("impact") or {}
        base_metric_v3 = impact.get("baseMetricV3") or {}
        cvss_v3 = base_metric_v3.get("cvssV3") or {}
        raw_id = cve["id"]
        transformed = {
            "id": f"USV|{raw_id}",
            "cve_id": raw_id,
            "description": cve.get("description"),
            "ubuntu_description": cve.get("ubuntu_description"),
            "priority": cve.get("priority"),
            "status": cve.get("status"),
            "cvss3": cve.get("cvss3"),
            "published": cve.get("published"),
            "updated_at": cve.get("updated_at"),
            "codename": cve.get("codename"),
            "mitigation": cve.get("mitigation"),
            "attack_vector": cvss_v3.get("attackVector"),
            "attack_complexity": cvss_v3.get("attackComplexity"),
            "base_score": cvss_v3.get("baseScore"),
            "base_severity": cvss_v3.get("baseSeverity"),
            "confidentiality_impact": cvss_v3.get("confidentialityImpact"),
            "integrity_impact": cvss_v3.get("integrityImpact"),
            "availability_impact": cvss_v3.get("availabilityImpact"),
        }
        result.append(transformed)
    return result


def load_cves(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        UbuntuCVESchema(),
        data,
        lastupdated=update_tag,
        FEED_ID=FEED_ID,
    )
