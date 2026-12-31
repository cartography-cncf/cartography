from datetime import datetime
from datetime import timedelta
from datetime import timezone
from unittest.mock import patch

import cartography.intel.cursor
from cartography.config import Config
from cartography.rules.data.rules.cursor_security import cursor_api_key_created_recently
from tests.data.cursor.api import event
from tests.data.cursor.api import FakeCursorAPI
from tests.data.cursor.api import member

NOW = datetime.now(timezone.utc)
FACT = cursor_api_key_created_recently.facts[0]


def test_flags_api_keys_created_in_the_last_30_days(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    homer = "homer@example.com"
    recent = NOW - timedelta(days=29)
    api = FakeCursorAPI(
        team_id=1,
        members=[member("user_homer", homer)],
        events=[
            event(
                "old", "user_api_key", NOW - timedelta(days=31), homer, action="create"
            ),
            event("personal", "user_api_key", recent, homer, action="create"),
            event("revoked", "user_api_key", recent, homer, action="revoke"),
            event("team", "team_api_key", recent, "Api Key: ci", action="create"),
            event("service-account", "service_account", recent, homer, action="create"),
            event(
                "service-key",
                "api_key",
                recent,
                homer,
                action="create",
                service_account_name="deploy",
            ),
        ],
    )
    with patch.object(cartography.intel.cursor, "build_session", return_value=api):
        cartography.intel.cursor.start_cursor_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=1,
                cursor_api_key="crsr_test",
            ),
        )

    # Act
    rows = neo4j_session.run(FACT.cypher_query).data()
    findings = cursor_api_key_created_recently.parse_results(FACT, rows)
    visual = neo4j_session.run(FACT.cypher_visual_query).graph()
    count = neo4j_session.run(FACT.cypher_count_query).single()["count"]

    # Assert
    assert {(f.id, f.actor, f.key_type, f.service_account) for f in findings} == {
        ("1/personal", homer, "personal", None),
        ("1/team", "Api Key: ci", "team", None),
        ("1/service-key", homer, "service account", "deploy"),
    }
    assert {f.team_id for f in findings} == {"1"}
    assert {f.created_at.date() for f in findings} == {recent.date()}
    assert {n["id"] for n in visual.nodes if FACT.asset_label in n.labels} == {
        "1/personal",
        "1/team",
        "1/service-key",
    }
    # The key created 31 days ago is evaluated and passes.
    assert count == 4
