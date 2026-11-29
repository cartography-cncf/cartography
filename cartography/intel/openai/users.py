from typing import Any
from typing import Dict
from typing import List

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.common.user_memberships import reconcile_user_memberships
from cartography.intel.openai.util import paginated_get
from cartography.models.openai.organization import OpenAIOrganizationSchema
from cartography.models.openai.user import OpenAIUserSchema
from cartography.util import timeit

# Connect and read timeouts of 60 seconds each; see https://requests.readthedocs.io/en/master/user/advanced/#timeouts
_TIMEOUT = (60, 60)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: Dict[str, Any],
    ORG_ID: str,
) -> None:
    users = get(
        api_session,
        common_job_parameters["BASE_URL"],
    )
    load_users(neo4j_session, users, ORG_ID, common_job_parameters["UPDATE_TAG"])
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
) -> List[Dict[str, Any]]:
    return list(
        paginated_get(api_session, f"{base_url}/organization/users", timeout=_TIMEOUT)
    )


@timeit
def load_users(
    neo4j_session: neo4j.Session,
    data: List[Dict[str, Any]],
    ORG_ID: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        OpenAIOrganizationSchema(),
        [{"id": ORG_ID}],
        lastupdated=update_tag,
    )
    load(
        neo4j_session,
        OpenAIUserSchema(),
        data,
        lastupdated=update_tag,
        ORG_ID=ORG_ID,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session, common_job_parameters: Dict[str, Any]
) -> None:
    reconcile_user_memberships(
        neo4j_session,
        scope_match="id: $ORG_ID",
        user_label="OpenAIUser",
        scope_label="OpenAIOrganization",
        reconcile="""
            WITH user, head(COLLECT {
                MATCH (tenant:OpenAIOrganization)-[member:RESOURCE]->(user)
                WHERE member.role IS NOT NULL OR member.added_at IS NOT NULL
                RETURN member ORDER BY tenant.id LIMIT 1
            }) AS membership
            SET user.role = membership.role,
                user.added_at = membership.added_at
        """,
        parameters=common_job_parameters,
    )
