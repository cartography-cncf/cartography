import json
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.tailscale.acls
import cartography.intel.tailscale.devices
import cartography.intel.tailscale.keys
import tests.data.tailscale.acls
import tests.data.tailscale.devicepostureattributes
import tests.data.tailscale.devices
import tests.data.tailscale.keys
import tests.data.tailscale.users
from tests.integration.cartography.intel.tailscale.test_tailnets import (
    _ensure_local_neo4j_has_test_tailnets,
)
from tests.integration.cartography.intel.tailscale.test_users import (
    _ensure_local_neo4j_has_test_users,
)
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG = "simpson.corp"


def _api_session_returning(status_code: int, payload: dict) -> MagicMock:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(payload).encode()
    api_session = MagicMock(spec=requests.Session)
    api_session.get.return_value = response
    return api_session


def _common_job_parameters(update_tag: int) -> dict:
    return {
        "UPDATE_TAG": update_tag,
        "BASE_URL": "https://fake.tailscale.com",
        "org": TEST_ORG,
    }


@patch.object(
    cartography.intel.tailscale.acls,
    "get",
    return_value=tests.data.tailscale.acls.TAILSCALE_ACL_FILE,
)
@patch.object(
    cartography.intel.tailscale.devices,
    "get",
    return_value=tests.data.tailscale.devices.TAILSCALE_DEVICES,
)
@patch.object(
    cartography.intel.tailscale.devices,
    "get_device_posture_attributes",
    return_value=tests.data.tailscale.devicepostureattributes.TAILSCALE_DEVICE_POSTURE_ATTRIBUTES,
)
def test_sync_tailscale_keys(mock_attrs, mock_devices, mock_acls, neo4j_session):
    # Arrange
    _ensure_local_neo4j_has_test_tailnets(neo4j_session)
    _ensure_local_neo4j_has_test_users(neo4j_session)
    cartography.intel.tailscale.acls.sync(
        neo4j_session,
        requests.Session(),
        _common_job_parameters(TEST_UPDATE_TAG),
        TEST_ORG,
        tests.data.tailscale.users.TAILSCALE_USERS,
    )
    cartography.intel.tailscale.devices.sync(
        neo4j_session,
        requests.Session(),
        _common_job_parameters(TEST_UPDATE_TAG),
        TEST_ORG,
    )
    api_session = _api_session_returning(
        200, {"keys": tests.data.tailscale.keys.TAILSCALE_KEYS}
    )

    # Act
    cartography.intel.tailscale.keys.sync(
        neo4j_session,
        api_session,
        _common_job_parameters(TEST_UPDATE_TAG),
        TEST_ORG,
    )

    # Assert: one node per OAuth client, federated identity, and auth key; API
    # access tokens are not loaded.
    assert check_nodes(
        neo4j_session, "TailscaleOAuthClient", ["id", "description"]
    ) == {("kOAUTH1CNTRL", "ci runners")}
    assert check_nodes(
        neo4j_session,
        "TailscaleFederatedIdentity",
        ["id", "issuer", "subject", "custom_claim_rules"],
    ) == {
        (
            "kFED1CNTRL",
            "https://token.actions.githubusercontent.com",
            "repo:simpson-corp/*",
            '{"repository_owner": "simpson-corp"}',
        ),
    }
    assert check_nodes(
        neo4j_session,
        "TailscaleAuthKey",
        ["id", "reusable", "ephemeral", "preauthorized"],
    ) == {("kAUTH1CNTRL", True, False, True)}
    assert (
        neo4j_session.run(
            "MATCH (k {id: 'kAPI1CNTRL'}) RETURN count(k) AS count"
        ).single()["count"]
        == 0
    )

    # Assert: keys belong to the tailnet and link to the user who created them.
    for label, key_id in (
        ("TailscaleOAuthClient", "kOAUTH1CNTRL"),
        ("TailscaleFederatedIdentity", "kFED1CNTRL"),
        ("TailscaleAuthKey", "kAUTH1CNTRL"),
    ):
        assert check_rels(
            neo4j_session,
            label,
            "id",
            "TailscaleTailnet",
            "id",
            "RESOURCE",
            rel_direction_right=False,
        ) == {(key_id, TEST_ORG)}
    assert check_rels(
        neo4j_session,
        "TailscaleUser",
        "id",
        "TailscaleOAuthClient",
        "id",
        "CREATED",
    ) == {("654321", "kOAUTH1CNTRL")}
    assert check_rels(
        neo4j_session,
        "TailscaleUser",
        "id",
        "TailscaleAuthKey",
        "id",
        "CREATED",
    ) == {("123456", "kAUTH1CNTRL")}
    assert (
        check_rels(
            neo4j_session,
            "TailscaleUser",
            "id",
            "TailscaleFederatedIdentity",
            "id",
            "CREATED",
        )
        == set()
    )

    # Assert: the devices a long-lived OAuth client secret can register are
    # reachable through the tags it can assign.
    result = neo4j_session.run(
        """
        MATCH (c:TailscaleOAuthClient)-[:CAN_ASSIGN]->(:TailscaleTag)
              <-[:TAGGED]-(d:TailscaleDevice)
        RETURN c.id AS client, d.id AS device, d.is_ephemeral AS is_ephemeral
        """,
    )
    assert {(r["client"], r["device"], r["is_ephemeral"]) for r in result} == {
        ("kOAUTH1CNTRL", "p892kg92CNTRL", False),
    }
    assert check_rels(
        neo4j_session,
        "TailscaleFederatedIdentity",
        "id",
        "TailscaleTag",
        "id",
        "CAN_ASSIGN",
    ) == {("kFED1CNTRL", "tag:compromized")}
    assert check_rels(
        neo4j_session,
        "TailscaleAuthKey",
        "id",
        "TailscaleTag",
        "id",
        "CAN_ASSIGN",
    ) == {("kAUTH1CNTRL", "tag:byod")}


@pytest.mark.parametrize("status_code", [403, 404])
def test_sync_keeps_keys_when_endpoint_is_refused(neo4j_session, status_code):
    """
    A credential without the key read scopes gets a 403 or a 404. The sync
    must not fail, and must not clean up keys it could not read.
    """
    # Arrange
    _ensure_local_neo4j_has_test_tailnets(neo4j_session)
    cartography.intel.tailscale.keys.sync(
        neo4j_session,
        _api_session_returning(200, {"keys": tests.data.tailscale.keys.TAILSCALE_KEYS}),
        _common_job_parameters(TEST_UPDATE_TAG),
        TEST_ORG,
    )

    # Act
    cartography.intel.tailscale.keys.sync(
        neo4j_session,
        _api_session_returning(status_code, {}),
        _common_job_parameters(TEST_UPDATE_TAG + 1),
        TEST_ORG,
    )

    # Assert
    assert check_nodes(neo4j_session, "TailscaleOAuthClient", ["id"]) == {
        ("kOAUTH1CNTRL",),
    }
    assert check_nodes(neo4j_session, "TailscaleAuthKey", ["id"]) == {
        ("kAUTH1CNTRL",),
    }
