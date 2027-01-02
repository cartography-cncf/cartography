"""Cursor security detection rules."""

from datetime import datetime
from typing import Annotated

from pydantic import BeforeValidator

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule
from cartography.rules.spec.model import RuleReference
from cartography.util import to_datetime

Neo4jDateTime = Annotated[datetime | None, BeforeValidator(to_datetime)]

# ---------------------------------------------------------------------------
# API keys created in the last 30 days
# ---------------------------------------------------------------------------
# Cursor has no API that lists keys, and its older events don't say which personal
# or team key was revoked. A finding therefore doesn't close when the key is
# revoked: it closes once the creation is 30 days old.
_api_key_created_recently = Fact(
    id="cursor_api_key_created_recently",
    name="Cursor API Keys Created in the Last 30 Days",
    description=(
        "Personal, team, and service account API keys that the Cursor audit log "
        "shows were created in the last 30 days. Cursor also creates personal keys "
        "itself, for example when a member sets up a personal machine, so the "
        "member might not know about the key."
    ),
    cypher_query="""
    MATCH (team:CursorTeam)-[:RESOURCE]->(e:CursorAPIKeyEvent)
    WHERE e.action = 'create'
      AND e.event_type IN ['user_api_key', 'team_api_key', 'api_key']
      AND e.timestamp > datetime() - duration('P30D')
    RETURN
        e.actor AS actor,
        CASE e.event_type
            WHEN 'user_api_key' THEN 'personal'
            WHEN 'team_api_key' THEN 'team'
            ELSE 'service account'
        END AS key_type,
        e.api_key_name AS key_name,
        e.api_key_expires_at AS expires_at,
        e.service_account_name AS service_account,
        e.timestamp AS created_at,
        e.ip_address AS ip_address,
        team.id AS team_id,
        e.id AS id
    ORDER BY created_at DESC
    """,
    cypher_visual_query="""
    MATCH (e:CursorAPIKeyEvent)
    WHERE e.action = 'create'
      AND e.event_type IN ['user_api_key', 'team_api_key', 'api_key']
      AND e.timestamp > datetime() - duration('P30D')
    OPTIONAL MATCH p=(:CursorUser)-[:PERFORMED]->(e)
    RETURN *
    """,
    cypher_count_query="""
    MATCH (e:CursorAPIKeyEvent)
    WHERE e.action = 'create'
      AND e.event_type IN ['user_api_key', 'team_api_key', 'api_key']
    RETURN COUNT(e) AS count
    """,
    asset_label="CursorAPIKeyEvent",
    asset_id_field="id",
    identity_fields=("id",),
    module=Module.CURSOR,
    maturity=Maturity.EXPERIMENTAL,
)


class CursorAPIKeyCreatedOutput(Finding):
    actor: str | None = None
    key_type: str | None = None
    key_name: str | None = None
    expires_at: Neo4jDateTime = None
    service_account: str | None = None
    created_at: Neo4jDateTime = None
    ip_address: str | None = None
    team_id: str | None = None
    id: str | None = None


cursor_api_key_created_recently = Rule(
    id="cursor_api_key_created_recently",
    name="Cursor API Keys Created in the Last 30 Days",
    description=(
        "Detects new Cursor API keys. Confirm with the person who created the key "
        "that they need it, and revoke it in the Cursor dashboard if they don't."
    ),
    output_model=CursorAPIKeyCreatedOutput,
    facts=(_api_key_created_recently,),
    tags=("identity", "credentials", "ai", "stride:elevation_of_privilege"),
    version="0.1.0",
    references=[
        RuleReference(
            text="Cursor API keys and service tokens",
            url="https://cursor.com/docs/security/api-keys",
        ),
        RuleReference(
            text="Cursor audit log events",
            url="https://cursor.com/docs/enterprise/compliance-and-monitoring",
        ),
    ],
    frameworks=(
        iso27001_annex_a("5.17"),
        soc2_tsc("CC6.1"),
    ),
)
