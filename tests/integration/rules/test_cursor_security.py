from datetime import datetime
from datetime import timedelta
from datetime import timezone

import responses

import cartography.intel.cursor
from cartography.config import Config
from cartography.rules.data.rules.cursor_security import cursor_api_key_created_recently
from tests.data.cursor.api import API_KEY
from tests.data.cursor.api import event
from tests.data.cursor.api import FakeCursorAPI
from tests.data.cursor.api import member
from tests.data.cursor.api import PERSONAL_KEY_CREATED
from tests.data.cursor.api import TEAM_KEY_CREATED

FACT = cursor_api_key_created_recently.facts[0]


@responses.activate
def test_flags_api_keys_created_in_the_last_30_days(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    homer = "homer@example.com"
    now = datetime.now(timezone.utc)
    recent = now - timedelta(days=29)
    old = now - timedelta(days=31)
    api = FakeCursorAPI(
        team_id=1,
        members=[member("user_homer", homer)],
        events=[
            event("old", "user_api_key", old, homer, action="create"),
            event("personal", "user_api_key", recent, homer, **PERSONAL_KEY_CREATED),
            event("team", "team_api_key", recent, homer, **TEAM_KEY_CREATED),
            event(
                "service-key",
                "api_key",
                recent,
                homer,
                action="create",
                service_account_name="deploy",
            ),
            event("revoked", "user_api_key", recent, homer, action="revoke"),
            event("service-account", "service_account", recent, homer, action="create"),
        ],
    )
    for path in ("members", "audit-logs"):
        responses.add_callback(
            responses.GET, f"https://api.cursor.com/teams/{path}", callback=api.handle
        )
    cartography.intel.cursor.start_cursor_ingestion(
        neo4j_session,
        Config(neo4j_uri="bolt://localhost:7687", update_tag=1, cursor_api_key=API_KEY),
    )

    # Act
    rows = neo4j_session.run(FACT.cypher_query).data()
    findings = cursor_api_key_created_recently.parse_results(FACT, rows)
    visual = neo4j_session.run(FACT.cypher_visual_query).graph()
    count = neo4j_session.run(FACT.cypher_count_query).single()["count"]

    # Assert
    assert {(f.id, f.key_type, f.key_name, f.service_account) for f in findings} == {
        ("1/personal", "personal", "cursor-agent-worker-homers-laptop", None),
        ("1/team", "team", "reporting", None),
        ("1/service-key", "service account", None, "deploy"),
    }
    assert {
        (f.actor, f.ip_address, f.team_id, f.created_at.date()) for f in findings
    } == {(homer, "203.0.113.42", "1", recent.date())}
    assert {f.id: f.expires_at and f.expires_at.date() for f in findings} == {
        "1/personal": None,
        "1/team": datetime(2027, 1, 30).date(),
        "1/service-key": None,
    }
    assert {n["id"] for n in visual.nodes if FACT.asset_label in n.labels} == {
        "1/personal",
        "1/team",
        "1/service-key",
    }
    # The key created 31 days ago is evaluated and passes.
    assert count == 4
