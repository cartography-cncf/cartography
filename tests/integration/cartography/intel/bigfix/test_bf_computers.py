from unittest.mock import patch

import cartography.intel.bigfix.computers
from cartography.intel.bigfix.computers import sync
from tests.data.bigfix.computers import BF_COMPUTER_DETAILS
from tests.data.bigfix.computers import BF_COMPUTER_LIST
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_TENANT_ID = 11223344


@patch.object(
    cartography.intel.bigfix.computers,
    "_get_computer_details_raw_xml",
    side_effect=BF_COMPUTER_DETAILS,
)
@patch.object(
    cartography.intel.bigfix.computers,
    "_get_computer_list_raw_xml",
    return_value=BF_COMPUTER_LIST,
)
def test_sync(mock_list, mock_details, neo4j_session):
    # Act
    bigfix_root_url = "https://bigfixroot.example.com"
    sync(
        neo4j_session,
        bigfix_root_url,
        "myuser",
        "mypassword",
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "ROOT_URL": bigfix_root_url},
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "BigfixComputer",
        ["id", "computer_id", "dnsname", "devicetype", "islocked"],
    ) == {
        (
            f"{bigfix_root_url}/api/computer/223212",
            "223212",
            "my-server-2.example.com",
            "Server",
            False,
        ),
        (
            f"{bigfix_root_url}/api/computer/302143",
            "302143",
            "WIN-AFAFAF.example.com",
            "Laptop",
            False,
        ),
        (
            f"{bigfix_root_url}/api/computer/540385",
            "540385",
            "WIN-ABCD.example.com",
            "Laptop",
            False,
        ),
    }

    assert check_rels(
        neo4j_session,
        "BigfixComputer",
        "computer_id",
        "BigfixRoot",
        "id",
        "RESOURCE",
        rel_direction_right=False,
    ) == {
        ("223212", bigfix_root_url),
        ("302143", bigfix_root_url),
        ("540385", bigfix_root_url),
    }


@patch.object(cartography.intel.bigfix.computers, "get")
def test_each_root_server_holds_its_own_computer_node(mock_get, neo4j_session):
    # Arrange: two BigFix root servers both number a computer 223212.
    springfield = "https://bigfix.springfield.example.com"
    shelbyville = "https://bigfix.shelbyville.example.com"
    query = """
        MATCH (r:BigfixRoot)-[:RESOURCE]->(c:BigfixComputer)
        WHERE r.id IN $roots
        RETURN r.id, c.computername ORDER BY r.id
    """

    def sync_root(root_url, computer_names, update_tag):
        mock_get.return_value = [
            {"ID": "223212", "ComputerName": name} for name in computer_names
        ]
        sync(
            neo4j_session,
            root_url,
            "myuser",
            "mypassword",
            update_tag,
            {"UPDATE_TAG": update_tag, "ROOT_URL": root_url},
        )

    def computers_by_root():
        return neo4j_session.run(query, roots=[springfield, shelbyville]).values()

    # Act: each root server syncs on its own, with its own update tag.
    sync_root(springfield, ["springfield-01"], 1)
    sync_root(shelbyville, ["shelbyville-01"], 2)

    # Assert: each root server holds its own computer.
    assert computers_by_root() == [
        [shelbyville, "shelbyville-01"],
        [springfield, "springfield-01"],
    ]

    # Act and assert: dropping the computer from one root server leaves the other's node.
    sync_root(springfield, [], 3)
    assert computers_by_root() == [[shelbyville, "shelbyville-01"]]
