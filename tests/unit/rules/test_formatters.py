import json
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
from datetime import timezone

from neo4j.time import DateTime as Neo4jDateTime

from cartography.rules.data.rules.aws_admin_users_with_access_keys import (
    AdminUserAccessKeyOutput,
)
from cartography.rules.formatters import to_serializable


def test_to_serializable_handles_finding_timestamps():
    """A finding with a timestamp must survive json.dumps."""
    finding = AdminUserAccessKeyOutput(
        access_key_id="example-key",
        key_create_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    serialized = to_serializable(finding)

    assert serialized["key_create_date"] == "2026-01-01T00:00:00+00:00"
    assert serialized["last_used_date"] is None
    assert json.loads(json.dumps(serialized))["access_key_id"] == "example-key"


def test_to_serializable_converts_dates_and_durations():
    assert to_serializable({"d": date(2026, 1, 2)}) == {"d": "2026-01-02"}
    assert to_serializable({"t": timedelta(minutes=5)}) == {"t": 300.0}
    assert to_serializable([datetime(2026, 1, 1, 12, 30)]) == ["2026-01-01T12:30:00"]
    assert to_serializable({"x": time(12, 30)}) == {"x": "12:30:00"}
    assert to_serializable({"x": Neo4jDateTime(2026, 1, 1, 12, 30)}) == {
        "x": "2026-01-01T12:30:00"
    }
