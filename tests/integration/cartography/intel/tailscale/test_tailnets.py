from unittest.mock import MagicMock
from unittest.mock import patch

import requests

import cartography.intel.tailscale
import cartography.intel.tailscale.tailnets
import tests.data.tailscale.tailnets
import tests.data.tailscale.users
from cartography.config import Config
from tests.integration.util import check_nodes

TEST_UPDATE_TAG = 123456789
TEST_ORG = "simpson.corp"


def _ensure_local_neo4j_has_test_tailnets(neo4j_session):
    cartography.intel.tailscale.tailnets.load_tailnets(
        neo4j_session,
        [tests.data.tailscale.tailnets.TAILSCALE_TAILNET],
        TEST_ORG,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.tailscale.tailnets,
    "get",
    return_value=tests.data.tailscale.tailnets.TAILSCALE_TAILNET,
)
def test_load_tailscale_tailnets(mock_api, neo4j_session):
    """
    Ensure that tailnets actually get loaded
    """

    # Arrange
    api_session = requests.Session()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "BASE_URL": "https://fake.tailscale.com",
        "org": TEST_ORG,
    }

    # Act
    cartography.intel.tailscale.tailnets.sync(
        neo4j_session,
        api_session,
        common_job_parameters,
        TEST_ORG,
    )

    # Assert Tailnets exist
    expected_nodes = {
        ("simpson.corp",),
    }
    assert (
        check_nodes(
            neo4j_session,
            "TailscaleTailnet",
            [
                "id",
            ],
        )
        == expected_nodes
    )


def _sync_shorthand_credential(neo4j_session, tailnet_id, user, update_tag):
    response = MagicMock()
    response.json.return_value = {"users": [{**user, "tailnetId": tailnet_id}]}
    api_session = MagicMock()
    api_session.get.return_value = response
    module = cartography.intel.tailscale
    with (
        patch.object(module.requests, "session", return_value=api_session),
        patch.object(
            module.tailnets,
            "get",
            return_value=tests.data.tailscale.tailnets.TAILSCALE_TAILNET,
        ),
        patch.object(module.devices, "sync", return_value=([], [])),
        patch.object(module.postureintegrations, "sync"),
        patch.object(module.services, "sync", return_value=[]),
        patch.object(module.acls, "sync", return_value=([], [], [], [])),
        patch.object(module.postureresolution, "sync", return_value=[]),
        patch.object(module.grants, "sync"),
    ):
        module.start_tailscale_ingestion(
            neo4j_session,
            Config(
                neo4j_uri="bolt://localhost:7687",
                update_tag=update_tag,
                tailscale_token="token",
                tailscale_org="-",
            ),
        )


def test_credentials_configured_with_the_shorthand_keep_their_own_tailnets(
    neo4j_session,
):
    # Arrange: two credentials both name their own tailnet with "-". An earlier
    # version keyed the tailnet on "-" itself and left a user under it.
    marge, homer = tests.data.tailscale.users.TAILSCALE_USERS
    neo4j_session.run(
        """
        CREATE (:TailscaleTailnet {id: '-'})
            -[:RESOURCE]->(:TailscaleUser {id: 'legacy-user', lastupdated: 0})
        """
    )

    # Act: each credential syncs on its own, with its own update tag.
    _sync_shorthand_credential(neo4j_session, "TSPRINGFIELD", marge, 1)
    _sync_shorthand_credential(neo4j_session, "TSHELBYVILLE", homer, 2)

    # Assert: the first credential took over the old node and deleted the user it held,
    # and each tailnet holds its own user.
    assert (
        neo4j_session.run(
            """
        MATCH (t:TailscaleTailnet)
        WHERE t.id IN ['-', 'TSPRINGFIELD', 'TSHELBYVILLE']
        OPTIONAL MATCH (t)-[:RESOURCE]->(u:TailscaleUser)
        RETURN t.id, collect(u.login_name) ORDER BY t.id
        """
        ).values()
        == [
            ["TSHELBYVILLE", ["hjsimpson@simpson.corp"]],
            ["TSPRINGFIELD", ["mbsimpson@simpson.corp"]],
        ]
    )


def test_shorthand_credential_absorbs_the_old_node_when_its_tailnet_already_exists(
    neo4j_session,
):
    # Arrange: a credential that named its tailnet by ID already synced it, and an
    # earlier version also left a '-' node holding a user.
    marge, _ = tests.data.tailscale.users.TAILSCALE_USERS
    neo4j_session.run(
        """
        CREATE (:TailscaleTailnet {id: 'TCAPITALCITY'})
        CREATE (:TailscaleTailnet {id: '-'})
            -[:RESOURCE]->(:TailscaleUser {id: 'capital-legacy-user', lastupdated: 0})
        """
    )

    # Act
    _sync_shorthand_credential(neo4j_session, "TCAPITALCITY", marge, 3)

    # Assert: the '-' node is gone, and the tailnet's cleanup deleted the user it held.
    assert (
        neo4j_session.run(
            """
        MATCH (t:TailscaleTailnet)
        WHERE t.id IN ['-', 'TCAPITALCITY']
        OPTIONAL MATCH (t)-[:RESOURCE]->(u:TailscaleUser)
        RETURN t.id, collect(u.login_name) ORDER BY t.id
        """
        ).values()
        == [["TCAPITALCITY", ["mbsimpson@simpson.corp"]]]
    )
    assert not neo4j_session.run(
        "MATCH (u:TailscaleUser {id: 'capital-legacy-user'}) RETURN u"
    ).data()
