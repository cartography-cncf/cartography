import logging
from typing import Any

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.intel.vercel.util import paginated_get
from cartography.intel.vercel.util import team_scoped_user_id
from cartography.models.vercel.firewallbypassrule import VercelFirewallBypassRuleSchema
from cartography.util import timeit

logger = logging.getLogger(__name__)


@timeit
def sync(
    neo4j_session: neo4j.Session,
    api_session: requests.Session,
    common_job_parameters: dict[str, Any],
    project_id: str,
) -> None:
    rules = get(
        api_session,
        common_job_parameters["BASE_URL"],
        common_job_parameters["TEAM_ID"],
        project_id,
    )
    load_firewall_bypass_rules(
        neo4j_session,
        transform(rules, common_job_parameters["TEAM_ID"]),
        project_id,
        common_job_parameters["UPDATE_TAG"],
    )
    cleanup(neo4j_session, common_job_parameters)


@timeit
def get(
    api_session: requests.Session,
    base_url: str,
    team_id: str,
    project_id: str,
) -> list[dict[str, Any]]:
    return paginated_get(
        api_session,
        f"{base_url}/v1/security/firewall/bypass",
        "result",
        team_id,
        params={"projectId": project_id},
    )


def transform(rules: list[dict[str, Any]], team_id: str) -> list[dict[str, Any]]:
    return [
        {
            **rule,
            "actor_user_id": (
                team_scoped_user_id(team_id, rule["ActorId"])
                if rule.get("ActorId")
                else None
            ),
        }
        for rule in rules
    ]


@timeit
def load_firewall_bypass_rules(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    project_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        VercelFirewallBypassRuleSchema(),
        data,
        lastupdated=update_tag,
        project_id=project_id,
    )


@timeit
def cleanup(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    GraphJob.from_node_schema(
        VercelFirewallBypassRuleSchema(), common_job_parameters
    ).run(
        neo4j_session,
    )
