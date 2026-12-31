from datetime import datetime
from datetime import timedelta
from datetime import timezone

import pytest
import requests
import responses

import cartography.intel.cursor
from cartography.config import Config
from tests.data.cursor.api import API_KEY
from tests.data.cursor.api import event
from tests.data.cursor.api import FakeCursorAPI
from tests.data.cursor.api import member
from tests.data.cursor.api import PERSONAL_KEY_CREATED
from tests.data.cursor.api import TEAM_KEY_CREATED
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

NOW = datetime.now(timezone.utc)
YESTERDAY = NOW - timedelta(days=1)


@pytest.fixture(autouse=True)
def _empty_graph(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")


def _sync(neo4j_session, api: FakeCursorAPI, update_tag: int = 1) -> None:
    with responses.RequestsMock(assert_all_requests_are_fired=False) as http:
        for path in ("members", "audit-logs"):
            http.add_callback(
                responses.GET,
                f"https://api.cursor.com/teams/{path}",
                callback=api.handle,
            )
        cartography.intel.cursor.start_cursor_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=update_tag,
                cursor_api_key=API_KEY,
            ),
        )


def test_loads_team_members(neo4j_session):
    # Arrange
    api = FakeCursorAPI(
        team_id=1,
        members=[
            member("user_marge", "marge@example.com", role="owner"),
            member("user_homer", "homer@example.com", removed=True),
        ],
        events=[],
    )

    # Act
    _sync(neo4j_session, api)

    # Assert
    assert check_nodes(
        neo4j_session, "CursorUser", ["id", "email", "role", "_ont_active"]
    ) == {
        ("1/user_marge", "marge@example.com", "owner", True),
        ("1/user_homer", "homer@example.com", "member", False),
    }
    assert check_rels(
        neo4j_session, "CursorTeam", "id", "CursorUser", "id", "RESOURCE"
    ) == {("1", "1/user_marge"), ("1", "1/user_homer")}


def test_loads_a_year_of_key_events(neo4j_session):
    # Arrange
    homer = "homer@example.com"
    api = FakeCursorAPI(
        team_id=1,
        members=[],
        events=[
            event(
                "too-old",
                "user_api_key",
                NOW - timedelta(days=366),
                homer,
                action="create",
            ),
            event(
                "oldest",
                "user_api_key",
                NOW - timedelta(days=364),
                homer,
                action="create",
            ),
            event("personal", "user_api_key", YESTERDAY, homer, **PERSONAL_KEY_CREATED),
            event("team", "team_api_key", YESTERDAY, homer, **TEAM_KEY_CREATED),
            event(
                "service",
                "api_key",
                YESTERDAY,
                homer,
                action="create",
                service_account_id="sa_1",
                service_account_name="ci",
                api_key_id="key_1",
            ),
            event("signin", "login", YESTERDAY, homer),
            event(
                "spend-limit",
                "service_account",
                YESTERDAY,
                homer,
                action="set_spend_limit",
                service_account_id="sa_1",
            ),
        ],
        # Yesterday's events span several pages.
        page_size=2,
    )

    # Act
    _sync(neo4j_session, api)

    # Assert
    assert check_nodes(
        neo4j_session,
        "CursorAPIKeyEvent",
        ["id", "event_type", "api_key_id", "api_key_name", "service_account_id"],
    ) == {
        ("1/oldest", "user_api_key", None, None, None),
        (
            "1/personal",
            "user_api_key",
            "10000001",
            "cursor-agent-worker-homers-laptop",
            None,
        ),
        (
            "1/team",
            "team_api_key",
            "0123456789abcdef0123456789abcdef",
            "reporting",
            None,
        ),
        ("1/service", "api_key", "key_1", None, "sa_1"),
    }
    expiring = neo4j_session.run(
        "MATCH (e:CursorAPIKeyEvent) WHERE e.api_key_expires_at IS NOT NULL "
        "RETURN e.id AS id, e.api_key_expires_at AS expires_at",
    ).single(strict=True)
    assert expiring["id"] == "1/team"
    assert expiring["expires_at"].to_native() == datetime(
        2027, 1, 30, 9, 2, 43, 8000, tzinfo=timezone.utc
    )


def test_links_an_event_to_the_member_who_performed_it(neo4j_session):
    # Arrange
    api = FakeCursorAPI(
        team_id=1,
        members=[
            member("user_homer", "homer@example.com"),
            # A new member took over the email of a removed one.
            member("user_marge_old", "marge@example.com", removed=True),
            member("user_marge", "marge@example.com"),
        ],
        events=[
            event(
                "shared-email-with-id",
                "user_api_key",
                YESTERDAY,
                "marge@example.com",
                actor_user_id="user_marge",
                action="create",
            ),
            event(
                "shared-email",
                "user_api_key",
                YESTERDAY,
                "marge@example.com",
                action="create",
            ),
            event(
                "unique-email",
                "user_api_key",
                YESTERDAY,
                "Homer@example.com",
                action="create",
            ),
            # The person who had this email before Homer is no longer listed.
            event(
                "former-member",
                "user_api_key",
                YESTERDAY,
                "homer@example.com",
                actor_user_id="user_former",
                action="create",
            ),
        ],
    )

    # Act
    _sync(neo4j_session, api)

    # Assert
    assert check_rels(
        neo4j_session, "CursorUser", "id", "CursorAPIKeyEvent", "id", "PERFORMED"
    ) == {
        ("1/user_marge", "1/shared-email-with-id"),
        ("1/user_homer", "1/unique-email"),
    }


def test_each_team_keeps_its_own_users_and_events(neo4j_session):
    # Arrange
    lisa = member("user_lisa", "lisa@example.com")
    shared = event(
        "shared", "user_api_key", YESTERDAY, "lisa@example.com", action="create"
    )
    _sync(neo4j_session, FakeCursorAPI(10, [lisa], [shared]), update_tag=1)
    _sync(neo4j_session, FakeCursorAPI(20, [lisa], [shared]), update_tag=2)

    # Act: only team 10 stops returning the user and the event.
    _sync(neo4j_session, FakeCursorAPI(10, [], []), update_tag=3)

    # Assert
    assert check_rels(
        neo4j_session, "CursorTeam", "id", "CursorUser", "id", "RESOURCE"
    ) == {("20", "20/user_lisa")}
    assert check_rels(
        neo4j_session, "CursorTeam", "id", "CursorAPIKeyEvent", "id", "RESOURCE"
    ) == {("20", "20/shared")}
    assert check_rels(
        neo4j_session, "CursorUser", "id", "CursorAPIKeyEvent", "id", "PERFORMED"
    ) == {("20/user_lisa", "20/shared")}


def test_a_refused_audit_log_fails_the_sync_and_keeps_the_data(neo4j_session):
    # Arrange
    lisa = member("user_lisa", "lisa@example.com")
    created = event(
        "created", "user_api_key", YESTERDAY, "lisa@example.com", action="create"
    )
    _sync(neo4j_session, FakeCursorAPI(1, [lisa], [created]), update_tag=1)

    # Act and assert
    with pytest.raises(requests.HTTPError, match="403"):
        _sync(
            neo4j_session,
            FakeCursorAPI(1, [], [], audit_logs_allowed=False),
            update_tag=2,
        )
    assert check_nodes(neo4j_session, "CursorUser", ["id"]) == {("1/user_lisa",)}
    assert check_nodes(neo4j_session, "CursorAPIKeyEvent", ["id"]) == {("1/created",)}
