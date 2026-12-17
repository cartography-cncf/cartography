import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.railway.serviceinstances import iter_service_instances
from cartography.intel.railway.utils import build_tcp_proxy_batch_query
from cartography.intel.railway.utils import call_railway_api
from cartography.intel.railway.utils import is_live_entrypoint
from cartography.intel.railway.utils import RailwayGraphQLError
from cartography.models.railway.network.tcpproxy import RailwayTCPProxySchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

# `tcpProxies` is a root field keyed by (serviceId, environmentId), so a workspace with N
# services across M environments would cost N*M requests. Aliasing many lookups into one
# document keeps that within Railway's hourly budget.
_ALIASES_PER_REQUEST = 50


@timeit
def get_all(
    api_session: requests.Session,
    base_url: str,
    bundles: dict[str, dict[str, Any]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """
    Fetch TCP proxies for every service instance in the given project bundles.

    Fetching is split from loading because of a circular ordering constraint: service
    instances need the proxies to decide `is_publicly_exposed`, while the proxies' EXPOSE
    edges need the service instance nodes to already exist.

    :return: (project id -> its proxies, service instance id -> its proxies)
    """
    by_project: dict[str, list[dict[str, Any]]] = {}
    by_instance: dict[str, list[dict[str, Any]]] = {}
    instance_count = 0
    for project_id, bundle in bundles.items():
        instances = iter_service_instances(bundle)
        instance_count += len(instances)
        proxies_by_instance = get(api_session, base_url, instances)
        by_instance.update(proxies_by_instance)
        by_project[project_id] = [
            proxy for proxies in proxies_by_instance.values() for proxy in proxies
        ]
    # A deleted service is refused on its own. Every instance refused means the token lost
    # access to TCP proxies, and an empty result would let cleanup delete them all.
    if instance_count and not by_instance:
        raise RailwayGraphQLError(
            [
                {
                    "message": "Not Authorized: Railway refused the TCP proxy lookup "
                    "for every service instance",
                },
            ],
        )
    return by_project, by_instance


@timeit
def sync(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
    by_project: dict[str, list[dict[str, Any]]],
    update_tag: int,
) -> None:
    """
    Load the TCP proxies already fetched by get_all(). Must run after the service instance
    sync so the EXPOSE edges resolve.
    """
    load_tcp_proxies(neo4j_session, by_project, update_tag)
    cleanup(neo4j_session, list(by_project), common_job_parameters)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    instances: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Fetch TCP proxies for a batch of service instances, denormalising the owning
    (service, environment) pair back onto each proxy.
    """
    results: dict[str, list[dict[str, Any]]] = {}

    for start in range(0, len(instances), _ALIASES_PER_REQUEST):
        chunk = instances[start : start + _ALIASES_PER_REQUEST]
        data = _get_chunk(api_session, base_url, chunk)
        # Aliases are positional (p0, p1, ...), so the response maps back onto `chunk` by
        # index. That is the only link between a proxy and the instance that owns it.
        for index, instance in enumerate(chunk):
            if f"p{index}" not in data:
                continue
            proxies = data.get(f"p{index}") or []
            results[instance["id"]] = [
                {
                    **proxy,
                    "service_id": instance["serviceId"],
                    "environment_id": instance["environmentId"],
                    # Null unless the proxy is actually serving, so a CREATING or DELETING
                    # proxy gets no EXPOSE edge. Mirrors the domain transforms and the
                    # is_publicly_exposed flag.
                    "exposed_service_id": (
                        instance["serviceId"] if is_live_entrypoint(proxy) else None
                    ),
                    "exposed_environment_id": (
                        instance["environmentId"] if is_live_entrypoint(proxy) else None
                    ),
                }
                for proxy in proxies
            ]

    return results


@timeit
def load_tcp_proxies(
    neo4j_session: neo4j.Session,
    by_project: dict[str, list[dict[str, Any]]],
    update_tag: int,
) -> None:
    for project_id, proxies in by_project.items():
        load(
            neo4j_session,
            RailwayTCPProxySchema(),
            proxies,
            lastupdated=update_tag,
            PROJECT_ID=project_id,
        )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    project_ids: list[str],
    common_job_parameters: dict[str, Any],
) -> None:
    for project_id in project_ids:
        scoped_job_parameters = common_job_parameters.copy()
        scoped_job_parameters["PROJECT_ID"] = project_id
        GraphJob.from_node_schema(
            RailwayTCPProxySchema(),
            scoped_job_parameters,
        ).run(neo4j_session)


def _get_chunk(
    api_session: requests.Session,
    base_url: str,
    chunk: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Run one aliased batch, keyed `p<index into chunk>`, leaving out the instances Railway
    refuses.

    A service deleted after its project bundle was fetched answers `Not Authorized` on its
    alias, and because `tcpProxies` is non-null that error nulls every other alias in the
    batch too. The refused aliases are dropped and the rest asked again, so one deleted
    service is left out rather than failing the whole sync.
    """
    remaining = list(range(len(chunk)))
    while remaining:
        pairs = [
            (chunk[index]["serviceId"], chunk[index]["environmentId"])
            for index in remaining
        ]
        try:
            data = call_railway_api(
                api_session,
                base_url,
                build_tcp_proxy_batch_query(pairs),
            )
        except RailwayGraphQLError as err:
            refused = _refused_aliases(err, len(remaining))
            if refused is None:
                raise
            for position in sorted(refused):
                logger.warning(
                    "Skipping TCP proxies of Railway service %s in environment %s: "
                    "Railway refused the lookup, most likely because the service was "
                    "deleted during the sync.",
                    *pairs[position],
                )
            remaining = [
                index
                for position, index in enumerate(remaining)
                if position not in refused
            ]
            continue
        return {
            f"p{index}": data.get(f"p{position}")
            for position, index in enumerate(remaining)
        }
    return {}


def _refused_aliases(err: RailwayGraphQLError, alias_count: int) -> set[int] | None:
    """
    The alias positions an authorization error names, or None when any error is something
    else or cannot be tied to one alias of this batch.
    """
    if not err.is_not_authorized:
        return None
    refused: set[int] = set()
    for error in err.errors:
        path = error.get("path") or []
        alias = path[0] if path else None
        if not (
            isinstance(alias, str) and alias.startswith("p") and alias[1:].isdigit()
        ):
            return None
        position = int(alias[1:])
        if position >= alias_count:
            return None
        refused.add(position)
    return refused
