import json
from datetime import date
from datetime import datetime
from datetime import timezone

from cartography.rules.data.rules.aws_admin_users_with_access_keys import (
    AdminUserAccessKeyOutput,
)
from cartography.rules.formatters import to_serializable


def test_to_serializable_encodes_finding_timestamps():
    """JSON reports must survive Neo4j datetimes on finding models."""
    # Arrange
    finding = AdminUserAccessKeyOutput(
        access_key_id="example-key",
        key_create_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        last_used_date=None,
    )

    # Act
    payload = to_serializable(finding)

    # Assert
    encoded = json.dumps(payload)
    assert json.loads(encoded)["key_create_date"] == "2026-01-01T00:00:00+00:00"
    assert payload["last_used_date"] is None


def test_to_serializable_encodes_nested_dates():
    # Arrange
    value = {"when": date(2026, 3, 4), "items": [datetime(2026, 3, 4, 1, 2, 3)]}

    # Act
    payload = to_serializable(value)

    # Assert
    assert payload == {
        "when": "2026-03-04",
        "items": ["2026-03-04T01:02:03"],
    }
