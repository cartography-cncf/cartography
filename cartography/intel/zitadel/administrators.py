import logging
from collections.abc import Iterable
from collections.abc import Iterator
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.zitadel.util import scoped_id
from cartography.intel.zitadel.util import search
from cartography.models.zitadel.administrator import ZitadelAdministratorSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    load_administrators(
        neo4j_session,
        (
            admin
            for page in get(api_session, base_url)
            for admin in transform(page, instance_id)
        ),
        instance_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(api_session: requests.Session, base_url: str) -> Iterator[list[dict[str, Any]]]:
    return search(
        api_session,
        base_url,
        "/zitadel.internal_permission.v2.InternalPermissionService/ListAdministrators",
        "administrators",
    )


def transform(page: list[dict[str, Any]], instance_id: str) -> list[dict[str, Any]]:
    result = []
    for admin in page:
        user_id = admin["user"]["id"]
        row: dict[str, Any] = {
            "user_id": user_id,
            "user_node_id": scoped_id(instance_id, user_id),
            "roles": admin.get("roles", []),
            "creation_date": admin.get("creationDate"),
            "change_date": admin.get("changeDate"),
            "administered_instance_id": None,
            "administered_organization_node_id": None,
            "administered_project_node_id": None,
            "administered_project_grant_node_id": None,
        }
        if admin.get("instance"):
            row["scope"] = "instance"
            row["resource_id"] = instance_id
            row["administered_instance_id"] = instance_id
        elif "organization" in admin:
            row["scope"] = "organization"
            row["resource_id"] = admin["organization"]["id"]
            row["administered_organization_node_id"] = scoped_id(
                instance_id, row["resource_id"]
            )
        elif "project" in admin:
            row["scope"] = "project"
            row["resource_id"] = admin["project"]["id"]
            row["administered_project_node_id"] = scoped_id(
                instance_id, row["resource_id"]
            )
        elif "projectGrant" in admin:
            grant = admin["projectGrant"]
            row["scope"] = "project_grant"
            row["resource_id"] = grant["id"]
            row["administered_project_grant_node_id"] = scoped_id(
                instance_id, grant["projectId"], grant["grantedOrganizationId"]
            )
        else:
            logger.warning(
                "Skipping ZITADEL administrator assignment of user %s on an unknown resource type.",
                user_id,
            )
            continue
        row["id"] = scoped_id(instance_id, user_id, row["scope"], row["resource_id"])
        result.append(row)
    return result


@timeit
def load_administrators(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelAdministratorSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelAdministratorSchema(), common_job_parameters).run(
        neo4j_session
    )
