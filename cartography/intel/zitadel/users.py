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
from cartography.models.zitadel.user import ZitadelServiceUserSchema
from cartography.models.zitadel.user import ZitadelUserSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)

HUMAN = "TYPE_HUMAN"
MACHINE = "TYPE_MACHINE"


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    base_url: str,
    common_job_parameters: dict[str, Any],
) -> None:
    instance_id = common_job_parameters["INSTANCE_ID"]
    update_tag = common_job_parameters["UPDATE_TAG"]
    load_users(
        neo4j_session,
        (
            user
            for page in get(api_session, base_url, HUMAN)
            for user in transform_humans(page, instance_id)
        ),
        instance_id,
        update_tag,
    )
    load_service_users(
        neo4j_session,
        (
            user
            for page in get(api_session, base_url, MACHINE)
            for user in transform_machines(page, instance_id)
        ),
        instance_id,
        update_tag,
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session, base_url: str, user_type: str
) -> Iterator[list[dict[str, Any]]]:
    return search(
        api_session,
        base_url,
        "/v2/users",
        "result",
        body={"queries": [{"typeQuery": {"type": user_type}}]},
        pagination_field="query",
    )


def _common(user: dict[str, Any], instance_id: str) -> dict[str, Any]:
    organization_id = user["details"]["resourceOwner"]
    return {
        "id": scoped_id(instance_id, user["userId"]),
        "user_id": user["userId"],
        "organization_id": organization_id,
        "organization_node_id": scoped_id(instance_id, organization_id),
        "username": user.get("username"),
        "preferred_login_name": user.get("preferredLoginName"),
        "login_names": user.get("loginNames"),
        "state": user.get("state"),
        "creation_date": user["details"].get("creationDate"),
        "change_date": user["details"].get("changeDate"),
    }


def transform_humans(
    page: list[dict[str, Any]], instance_id: str
) -> list[dict[str, Any]]:
    result = []
    for user in page:
        human = user["human"]
        profile = human.get("profile", {})
        email = human.get("email", {})
        phone = human.get("phone", {})
        result.append(
            {
                **_common(user, instance_id),
                "email": email.get("email"),
                "email_verified": email.get("isVerified", False),
                "phone": phone.get("phone"),
                "phone_verified": phone.get("isVerified", False),
                "display_name": profile.get("displayName"),
                "first_name": profile.get("givenName"),
                "last_name": profile.get("familyName"),
                "password_change_required": human.get("passwordChangeRequired", False),
                "password_changed": human.get("passwordChanged"),
                "mfa_init_skipped": human.get("mfaInitSkipped"),
            }
        )
    return result


def transform_machines(
    page: list[dict[str, Any]], instance_id: str
) -> list[dict[str, Any]]:
    result = []
    for user in page:
        machine = user["machine"]
        result.append(
            {
                **_common(user, instance_id),
                "name": machine.get("name"),
                "description": machine.get("description"),
                # The API omits the default, ACCESS_TOKEN_TYPE_BEARER.
                "access_token_type": machine.get(
                    "accessTokenType", "ACCESS_TOKEN_TYPE_BEARER"
                ),
            }
        )
    return result


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelUserSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def load_service_users(
    neo4j_session: neo4j.Session,
    data: Iterable[dict[str, Any]],
    instance_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        ZitadelServiceUserSchema(),
        data,
        lastupdated=update_tag,
        INSTANCE_ID=instance_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]
) -> None:
    GraphJob.from_node_schema(ZitadelUserSchema(), common_job_parameters).run(
        neo4j_session
    )
    GraphJob.from_node_schema(ZitadelServiceUserSchema(), common_job_parameters).run(
        neo4j_session
    )
