from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.jamf.computers
import cartography.intel.jamf.groups
import cartography.intel.jamf.mobile_devices
from cartography.intel.jamf.computers import sync as sync_computers
from cartography.intel.jamf.groups import sync as sync_groups
from cartography.intel.jamf.mobile_devices import sync as sync_mobile_devices
from tests.data.jamf.computers import COMPUTERS
from tests.data.jamf.groups import GROUPS
from tests.data.jamf.mobile_devices import MOBILE_DEVICES
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_JAMF_URI = "https://test.jamfcloud.com"


def _jamf_id(resource, resource_id):
    return f"{TEST_JAMF_URI}/{resource}/{resource_id}"


@patch.object(cartography.intel.jamf.groups, "get", return_value=GROUPS)
def test_sync_groups(mock_get, neo4j_session):
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "TENANT_ID": TEST_JAMF_URI,
    }

    sync_groups(
        neo4j_session,
        MagicMock(),
        TEST_JAMF_URI,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    assert check_nodes(neo4j_session, "JamfTenant", ["id"]) == {
        (TEST_JAMF_URI,),
    }

    assert check_nodes(
        neo4j_session,
        "JamfComputerGroup",
        ["id", "group_id", "name", "description", "membership_count", "is_smart"],
    ) == {
        (
            _jamf_id("computergroups", 101),
            101,
            "Springfield Managed Macs",
            "All managed macOS endpoints",
            42,
            True,
        ),
        (
            _jamf_id("computergroups", 102),
            102,
            "Sector 7G Workstations",
            "Power plant engineering fleet",
            12,
            False,
        ),
    }

    assert check_nodes(
        neo4j_session,
        "JamfMobileDeviceGroup",
        ["id", "group_id", "name", "description", "membership_count", "is_smart"],
    ) == {
        (
            _jamf_id("mobiledevicegroups", 201),
            201,
            "Springfield iPhones",
            "Managed iPhone fleet",
            85,
            True,
        ),
        (
            _jamf_id("mobiledevicegroups", 202),
            202,
            "Springfield iPads",
            "Managed iPad fleet",
            19,
            True,
        ),
    }

    assert check_rels(
        neo4j_session,
        "JamfTenant",
        "id",
        "JamfComputerGroup",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_JAMF_URI, _jamf_id("computergroups", 101)),
        (TEST_JAMF_URI, _jamf_id("computergroups", 102)),
    }

    assert check_rels(
        neo4j_session,
        "JamfTenant",
        "id",
        "JamfMobileDeviceGroup",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_JAMF_URI, _jamf_id("mobiledevicegroups", 201)),
        (TEST_JAMF_URI, _jamf_id("mobiledevicegroups", 202)),
    }


@patch.object(cartography.intel.jamf.groups, "get", return_value=GROUPS)
@patch.object(cartography.intel.jamf.computers, "get", return_value=COMPUTERS)
def test_sync_computers(mock_get, mock_groups_get, neo4j_session):
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "TENANT_ID": TEST_JAMF_URI,
    }

    sync_groups(
        neo4j_session,
        MagicMock(),
        TEST_JAMF_URI,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    sync_computers(
        neo4j_session,
        MagicMock(),
        TEST_JAMF_URI,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    assert check_nodes(
        neo4j_session,
        "JamfComputer",
        [
            "id",
            "computer_id",
            "name",
            "serial_number",
            "os_version",
            "firewall_enabled",
            "filevault_enabled",
            "username",
        ],
    ) == {
        (
            _jamf_id("computers", 7001),
            7001,
            "Springfield-Admin-Mac-01",
            "C02SPRING001",
            "14.5",
            True,
            True,
            "h.simpson",
        ),
        (
            _jamf_id("computers", 7002),
            7002,
            "Springfield-Design-Mac-02",
            "C02SPRING002",
            "13.6.7",
            False,
            False,
            "l.simpson",
        ),
    }

    assert check_rels(
        neo4j_session,
        "JamfTenant",
        "id",
        "JamfComputer",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_JAMF_URI, _jamf_id("computers", 7001)),
        (TEST_JAMF_URI, _jamf_id("computers", 7002)),
    }

    assert check_rels(
        neo4j_session,
        "JamfComputer",
        "id",
        "JamfComputerGroup",
        "id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        (_jamf_id("computers", 7001), _jamf_id("computergroups", 101)),
        (_jamf_id("computers", 7001), _jamf_id("computergroups", 102)),
        (_jamf_id("computers", 7002), _jamf_id("computergroups", 101)),
    }


@patch.object(
    cartography.intel.jamf.groups,
    "get",
    return_value=GROUPS,
)
@patch.object(
    cartography.intel.jamf.mobile_devices,
    "get",
    return_value=MOBILE_DEVICES,
)
def test_sync_mobile_devices(mock_get, mock_groups_get, neo4j_session):
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "TENANT_ID": TEST_JAMF_URI,
    }

    sync_groups(
        neo4j_session,
        MagicMock(),
        TEST_JAMF_URI,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    sync_mobile_devices(
        neo4j_session,
        MagicMock(),
        TEST_JAMF_URI,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    assert check_nodes(
        neo4j_session,
        "JamfMobileDevice",
        [
            "id",
            "mobile_device_id",
            "display_name",
            "serial_number",
            "os",
            "platform",
            "passcode_compliant",
            "username",
        ],
    ) == {
        (
            _jamf_id("mobiledevices", 9001),
            9001,
            "Bart-iPhone-01",
            "IPHONESPRING001",
            "iOS",
            "iPhone",
            True,
            "b.simpson",
        ),
        (
            _jamf_id("mobiledevices", 9002),
            9002,
            "Lisa-iPad-01",
            "IPADSPRING001",
            "iPadOS",
            "iPad",
            False,
            "l.simpson",
        ),
    }

    assert check_rels(
        neo4j_session,
        "JamfTenant",
        "id",
        "JamfMobileDevice",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_JAMF_URI, _jamf_id("mobiledevices", 9001)),
        (TEST_JAMF_URI, _jamf_id("mobiledevices", 9002)),
    }

    assert check_rels(
        neo4j_session,
        "JamfMobileDevice",
        "id",
        "JamfMobileDeviceGroup",
        "id",
        "MEMBER_OF",
        rel_direction_right=True,
    ) == {
        (_jamf_id("mobiledevices", 9001), _jamf_id("mobiledevicegroups", 201)),
    }


@patch.object(cartography.intel.jamf.computers, "get")
@patch.object(cartography.intel.jamf.groups, "get")
def test_each_jamf_server_holds_its_own_computer_node(
    mock_groups_get, mock_get, neo4j_session
):
    # Arrange: two Jamf Pro servers both number a computer 7001 and a group 101.
    springfield = "https://springfield.jamfcloud.com"
    shelbyville = "https://shelbyville.jamfcloud.com"
    query = """
        MATCH (t:JamfTenant)-[:RESOURCE]->(c:JamfComputer {serial_number: 'C02SPRING001'})
        WHERE t.id IN $servers
        OPTIONAL MATCH (c)-[:MEMBER_OF]->(g:JamfComputerGroup)
        RETURN t.id, c.name, collect(g.name) ORDER BY t.id
    """

    def sync(server, town, computers, update_tag):
        mock_groups_get.return_value = [{**GROUPS[0], "groupName": f"{town} Macs"}]
        mock_get.return_value = [
            {**c, "general": {**c["general"], "name": f"{town}-Mac"}} for c in computers
        ]
        params = {"UPDATE_TAG": update_tag, "TENANT_ID": server}
        sync_groups(neo4j_session, MagicMock(), server, update_tag, params)
        sync_computers(neo4j_session, MagicMock(), server, update_tag, params)

    def computers_by_server():
        return neo4j_session.run(query, servers=[springfield, shelbyville]).values()

    # Act: each server syncs on its own, with its own update tag.
    sync(springfield, "Springfield", COMPUTERS[:1], 1)
    sync(shelbyville, "Shelbyville", COMPUTERS[:1], 2)

    # Assert: each server holds its own computer, in its own group.
    assert computers_by_server() == [
        [shelbyville, "Shelbyville-Mac", ["Shelbyville Macs"]],
        [springfield, "Springfield-Mac", ["Springfield Macs"]],
    ]

    # Act and assert: dropping the computer from one server leaves the other's node.
    sync(springfield, "Springfield", [], 3)
    assert computers_by_server() == [
        [shelbyville, "Shelbyville-Mac", ["Shelbyville Macs"]],
    ]
