from datetime import datetime
from datetime import timedelta
from datetime import timezone
from unittest.mock import patch

import cartography.intel.cursor
from cartography.config import Config
from tests.data.cursor.api import event
from tests.data.cursor.api import FakeCursorAPI
from tests.data.cursor.api import member
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

NOW = datetime.now(timezone.utc)


def _sync(neo4j_session, api: FakeCursorAPI, update_tag: int) -> None:
    with patch.object(cartography.intel.cursor, "build_session", return_value=api):
        cartography.intel.cursor.start_cursor_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=update_tag,
                cursor_api_key="crsr_test",
            ),
        )


def test_sync_cursor(neo4j_session):
    # Arrange
    api = FakeCursorAPI(
        team_id=1,
        members=[
            member("user_marge", "marge@example.com", role="owner"),
            member("user_marge_old", "marge@example.com", removed=True),
            member("user_homer", "homer@example.com"),
        ],
        events=[
            event(
                "oldest",
                "user_api_key",
                NOW - timedelta(days=364),
                "Homer@example.com",
                action="create",
            ),
            event("signin", "login", NOW - timedelta(days=5), "homer@example.com"),
            event(
                "revoked",
                "user_api_key",
                NOW - timedelta(days=4),
                "marge@example.com",
                action="revoke",
            ),
            event(
                "team-key",
                "team_api_key",
                NOW - timedelta(days=3),
                "Api Key: terraform",
                action="create",
            ),
            event(
                "service-key",
                "api_key",
                NOW - timedelta(days=2),
                "marge@example.com",
                action="create",
                service_account_id="sa_1",
                service_account_name="ci",
                api_key_id="key_1",
            ),
            event(
                "spend-limit",
                "service_account",
                NOW - timedelta(days=1),
                "marge@example.com",
                action="set_spend_limit",
                service_account_id="sa_1",
            ),
        ],
        page_size=2,
    )

    # Act
    _sync(neo4j_session, api, update_tag=1)

    # Assert
    assert check_nodes(
        neo4j_session, "CursorUser", ["id", "email", "role", "_ont_active"]
    ) == {
        ("1/user_marge", "marge@example.com", "owner", True),
        ("1/user_marge_old", "marge@example.com", "member", False),
        ("1/user_homer", "homer@example.com", "member", True),
    }
    assert check_nodes(
        neo4j_session,
        "CursorAPIKeyEvent",
        ["id", "event_type", "action", "actor", "api_key_id", "service_account_name"],
    ) == {
        ("1/oldest", "user_api_key", "create", "Homer@example.com", None, None),
        ("1/revoked", "user_api_key", "revoke", "marge@example.com", None, None),
        ("1/team-key", "team_api_key", "create", "Api Key: terraform", None, None),
        ("1/service-key", "api_key", "create", "marge@example.com", "key_1", "ci"),
    }
    assert check_rels(
        neo4j_session,
        "CursorUser",
        "id",
        "CursorAPIKeyEvent",
        "id",
        "PERFORMED",
    ) == {
        ("1/user_homer", "1/oldest"),
        ("1/user_marge", "1/revoked"),
        ("1/user_marge", "1/service-key"),
    }


def test_each_team_keeps_its_own_users_and_events(neo4j_session):
    # Arrange
    shared = event(
        "shared",
        "user_api_key",
        NOW - timedelta(days=1),
        "lisa@example.com",
        action="create",
    )
    lisa = member("user_lisa", "lisa@example.com")
    _sync(neo4j_session, FakeCursorAPI(10, [lisa], [shared]), update_tag=1)
    _sync(neo4j_session, FakeCursorAPI(20, [lisa], [shared]), update_tag=2)

    # Act: only team 10 stops returning the user and the event.
    _sync(neo4j_session, FakeCursorAPI(10, [], []), update_tag=3)

    # Assert
    assert ("10", "10/user_lisa") not in check_rels(
        neo4j_session, "CursorTeam", "id", "CursorUser", "id", "RESOURCE"
    )
    events = check_rels(
        neo4j_session, "CursorTeam", "id", "CursorAPIKeyEvent", "id", "RESOURCE"
    )
    assert ("10", "10/shared") not in events
    assert ("20", "20/shared") in events
    assert ("20/user_lisa", "20/shared") in check_rels(
        neo4j_session,
        "CursorUser",
        "id",
        "CursorAPIKeyEvent",
        "id",
        "PERFORMED",
    )
