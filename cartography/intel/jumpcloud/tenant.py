import neo4j
import requests

from cartography.client.core.tx import load
from cartography.intel.jumpcloud.util import _TIMEOUT
from cartography.models.jumpcloud.tenant import JumpCloudTenantSchema
from cartography.util import timeit

_ORGANIZATIONS_URL = "https://console.jumpcloud.com/api/organizations"


@timeit
def get_org_id(session: requests.Session) -> str:
    """
    Return the ID of the one organization the API key reaches. A multi-tenant
    admin key reaches several, and then the caller must name the one to sync.
    """
    # Two results are enough to tell one organization from several.
    response = session.get(_ORGANIZATIONS_URL, params={"limit": 2}, timeout=_TIMEOUT)
    response.raise_for_status()
    organizations = response.json()["results"]
    if len(organizations) != 1:
        raise ValueError(
            "JumpCloud: jumpcloud_org_id is not set and the API key does not reach "
            "exactly one organization. Set --jumpcloud-org-id to the organization "
            "to sync.",
        )
    org_id = organizations[0].get("_id")
    if not org_id:
        raise ValueError("JumpCloud: the organization response has no _id.")
    return org_id


def load_tenant(neo4j_session: neo4j.Session, org_id: str, update_tag: int) -> None:
    load(
        neo4j_session,
        JumpCloudTenantSchema(),
        [{"id": org_id}],
        lastupdated=update_tag,
    )


@timeit
def sync(neo4j_session: neo4j.Session, org_id: str, update_tag: int) -> None:
    load_tenant(neo4j_session, org_id, update_tag)
