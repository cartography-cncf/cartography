import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.datadog.util import paginated_get
from cartography.intel.datadog.util import relationship_id
from cartography.intel.datadog.util import scoped_id
from cartography.models.datadog.authn_mapping import DatadogAuthNMappingSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

RESOURCE_TYPES = ("role", "team")


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> list[tuple[str, dict[str, Any]]]:
    """Return every role mapping and team mapping with its resource type.

    Datadog lists role mappings by default and team mappings only on request.
    """
    return [
        (resource_type, mapping)
        for resource_type in RESOURCE_TYPES
        for mapping in paginated_get(
            api_session,
            base_url,
            "/api/v2/authn_mappings",
            {"resource_type": resource_type},
        )
    ]


def transform(raw_mappings: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    mappings: dict[str, dict[str, Any]] = {}
    for resource_type, mapping in raw_mappings:
        attributes = mapping.get("attributes") or {}
        mappings[mapping["id"]] = {
            "id": mapping["id"],
            "resource_type": resource_type,
            "attribute_key": attributes.get("attribute_key"),
            "attribute_value": attributes.get("attribute_value"),
            "created_at": attributes.get("created_at"),
            "modified_at": attributes.get("modified_at"),
            "role_id": relationship_id(mapping, "role"),
            "team_id": relationship_id(mapping, "team"),
        }
    return list(mappings.values())


def _target_node_id(org_id: str, provider_id: str | None) -> str | None:
    return scoped_id(org_id, provider_id) if provider_id else None


@timeit
def load_mappings(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    org_id: str,
    update_tag: int,
) -> None:
    logger.info(
        "Loading %d Datadog AuthN mappings for organization %s",
        len(data),
        org_id,
    )
    load(
        neo4j_session,
        DatadogAuthNMappingSchema(),
        (
            dict(
                mapping,
                id=scoped_id(org_id, mapping["id"]),
                provider_id=mapping["id"],
                role_node_id=_target_node_id(org_id, mapping["role_id"]),
                team_node_id=_target_node_id(org_id, mapping["team_id"]),
            )
            for mapping in data
        ),
        lastupdated=update_tag,
        ORG_ID=org_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(DatadogAuthNMappingSchema(), common_job_parameters).run(
        neo4j_session,
    )
