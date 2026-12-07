import pytest

from cartography.intel.fivetran import governance
from cartography.intel.fivetran.client import FivetranClient
from cartography.intel.fivetran.client import FivetranError
from tests.data.fivetran.governance import account_payloads
from tests.data.fivetran.governance import mock_api


def test_snapshot_allowlists_and_scopes_metadata(mocker):
    # Arrange
    api = mock_api(mocker, account_payloads("tenant"))

    # Act
    with FivetranClient("key", "secret") as client:
        snapshot = governance.read_snapshot(client, "tenant")

    # Assert
    assert api.call_count == 7
    assert "fixture-" not in repr(snapshot)
    assert snapshot.account == {"id": "tenant", "name": "TENANT"}
    assert snapshot.memberships == [
        {
            "user_id": "tenant/user",
            "group_id": "tenant/group",
            "role": "Destination Reviewer",
        }
    ]
    (user,) = snapshot.resources["FivetranUser"]
    assert user["scoped_role_id"] == "tenant/Account Reviewer"
    (connection,) = snapshot.resources["FivetranConnection"]
    assert connection["scoped_connected_by"] == "tenant/user"
    assert connection["setup_state"] == "connected"


@pytest.mark.parametrize(
    ("account", "group_id", "limit", "error", "calls"),
    [
        ("wrong", "group", 1, "do not match", 1),
        ("tenant", "group", 0, "fan-out limit", 4),
        ("tenant", "group/other", 1, "Invalid Fivetran identifier", 4),
    ],
)
def test_preflight_stops_before_fanout(
    mocker, monkeypatch, account, group_id, limit, error, calls
):
    # Arrange
    monkeypatch.setattr(governance, "MAX_GROUPS", limit)
    payloads = account_payloads("tenant")
    payloads["/v1/groups"]["items"][0]["id"] = group_id
    api = mock_api(mocker, payloads)
    neo4j = mocker.Mock()

    # Act
    with pytest.raises(FivetranError, match=error):
        governance.sync(neo4j, account, "key", "secret", 1)

    # Assert
    assert api.call_count == calls
    assert not neo4j.mock_calls
