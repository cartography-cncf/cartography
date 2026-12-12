from unittest.mock import patch

from cartography.intel.workday.people import _load_manager_relationships
from cartography.intel.workday.people import _load_organizations
from cartography.intel.workday.people import _load_people
from cartography.intel.workday.people import _load_tenant
from cartography.intel.workday.people import _transform_people_data
from cartography.intel.workday.people import sync_workday_people
from tests.data.workday.people import GET_WORKDAY_DIRECTORY_RESPONSE
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_WORKDAY_API_URL = "https://wd5-services1.myworkday.com/ccx/service/customreport2/example/ISU/directory"
TEST_WORKDAY_LOGIN = "test_user"
TEST_WORKDAY_PASSWORD = "test_password"
TEST_TENANT_ID = "wd5-services1.myworkday.com/example"


def _ensure_local_neo4j_has_test_data(neo4j_session):
    """Helper to load test data into Neo4j"""
    people_data, manager_relationships = _transform_people_data(
        GET_WORKDAY_DIRECTORY_RESPONSE, TEST_TENANT_ID
    )
    _load_tenant(neo4j_session, TEST_TENANT_ID, TEST_UPDATE_TAG)
    _load_organizations(neo4j_session, people_data, TEST_TENANT_ID, TEST_UPDATE_TAG)
    _load_people(neo4j_session, people_data, TEST_TENANT_ID, TEST_UPDATE_TAG)
    _load_manager_relationships(neo4j_session, manager_relationships, TEST_UPDATE_TAG)


def test_transform_people_data():
    """Test that people data is transformed correctly"""
    people_data, manager_relationships = _transform_people_data(
        GET_WORKDAY_DIRECTORY_RESPONSE, TEST_TENANT_ID
    )

    # Check that we have 4 people
    assert len(people_data) == 4

    # Check that all people have source field
    for person in people_data:
        assert person["source"] == "WORKDAY"

    # Check manager relationships
    # emp001 -> emp003, emp002 -> emp003, emp003 -> emp004
    assert len(manager_relationships) == 3
    assert {"Employee_ID": "emp001", "Manager_ID": "emp003"} in manager_relationships
    assert {"Employee_ID": "emp002", "Manager_ID": "emp003"} in manager_relationships
    assert {"Employee_ID": "emp003", "Manager_ID": "emp004"} in manager_relationships


def test_load_workday_people(neo4j_session):
    """Test that Workday people are loaded correctly into Neo4j"""
    # Arrange & Act
    _ensure_local_neo4j_has_test_data(neo4j_session)

    # Assert - Check that people nodes exist
    assert check_nodes(
        neo4j_session,
        "WorkdayHuman",
        ["id", "employee_id", "name", "email"],
    ) == {
        (
            "wd5-services1.myworkday.com/example/emp001",
            "emp001",
            "Alice Johnson",
            "alice.johnson@example.com",
        ),
        (
            "wd5-services1.myworkday.com/example/emp002",
            "emp002",
            "Bob Smith",
            "bob.smith@example.com",
        ),
        (
            "wd5-services1.myworkday.com/example/emp003",
            "emp003",
            "Carol Williams",
            "carol.williams@example.com",
        ),
        (
            "wd5-services1.myworkday.com/example/emp004",
            "emp004",
            "David Brown",
            "david.brown@example.com",
        ),
    }

    # Check that all humans have the Human label
    result = neo4j_session.run(
        "MATCH (h:WorkdayHuman:Human) RETURN count(h) as count",
    )
    record = result.single()
    assert record["count"] == 4


def test_load_workday_organizations(neo4j_session):
    """Test that Workday organizations are loaded correctly into Neo4j"""
    # Arrange & Act
    _ensure_local_neo4j_has_test_data(neo4j_session)

    # Assert - Check that organization nodes exist
    assert check_nodes(
        neo4j_session,
        "WorkdayOrganization",
        ["id", "name"],
    ) == {
        (
            "wd5-services1.myworkday.com/example/Engineering Department",
            "Engineering Department",
        ),
        (
            "wd5-services1.myworkday.com/example/Executive Department",
            "Executive Department",
        ),
    }


def test_load_organization_relationships(neo4j_session):
    """Test that MEMBER_OF_ORGANIZATION relationships are created correctly"""
    # Arrange & Act
    _ensure_local_neo4j_has_test_data(neo4j_session)

    # Assert - Check MEMBER_OF_ORGANIZATION relationships
    assert check_rels(
        neo4j_session,
        "WorkdayHuman",
        "id",
        "WorkdayOrganization",
        "id",
        "MEMBER_OF_ORGANIZATION",
        rel_direction_right=True,
    ) == {
        (
            "wd5-services1.myworkday.com/example/emp001",
            "wd5-services1.myworkday.com/example/Engineering Department",
        ),
        (
            "wd5-services1.myworkday.com/example/emp002",
            "wd5-services1.myworkday.com/example/Engineering Department",
        ),
        (
            "wd5-services1.myworkday.com/example/emp003",
            "wd5-services1.myworkday.com/example/Engineering Department",
        ),
        (
            "wd5-services1.myworkday.com/example/emp004",
            "wd5-services1.myworkday.com/example/Executive Department",
        ),
    }


def test_load_manager_relationships(neo4j_session):
    """Test that REPORTS_TO (manager) relationships are created correctly"""
    # Arrange & Act
    _ensure_local_neo4j_has_test_data(neo4j_session)

    # Assert - Check REPORTS_TO relationships
    assert check_rels(
        neo4j_session,
        "WorkdayHuman",
        "id",
        "WorkdayHuman",
        "id",
        "REPORTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "wd5-services1.myworkday.com/example/emp001",
            "wd5-services1.myworkday.com/example/emp003",
        ),  # Alice reports to Carol
        (
            "wd5-services1.myworkday.com/example/emp002",
            "wd5-services1.myworkday.com/example/emp003",
        ),  # Bob reports to Carol
        (
            "wd5-services1.myworkday.com/example/emp003",
            "wd5-services1.myworkday.com/example/emp004",
        ),  # Carol reports to David
    }


@patch("cartography.intel.workday.people.get_workday_directory")
def test_sync_workday_people(mock_get_workday_directory, neo4j_session):
    """Test the full sync_workday_people function"""
    # Arrange
    mock_get_workday_directory.return_value = GET_WORKDAY_DIRECTORY_RESPONSE
    # A person and an organization loaded before they belonged to a tenant
    neo4j_session.run(
        """
        CREATE (:WorkdayHuman:Human {id: 'emp001', lastupdated: 1})
        CREATE (:WorkdayOrganization {id: 'Engineering Department', lastupdated: 1})
        """
    )

    # Act
    sync_workday_people(
        neo4j_session,
        TEST_WORKDAY_API_URL,
        TEST_WORKDAY_LOGIN,
        TEST_WORKDAY_PASSWORD,
        TEST_UPDATE_TAG,
    )

    # Assert - Verify the mock was called correctly
    mock_get_workday_directory.assert_called_once_with(
        TEST_WORKDAY_API_URL,
        TEST_WORKDAY_LOGIN,
        TEST_WORKDAY_PASSWORD,
    )

    # Verify data was loaded correctly
    assert check_rels(
        neo4j_session,
        "WorkdayTenant",
        "id",
        "WorkdayHuman",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/emp001"),
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/emp002"),
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/emp003"),
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/emp004"),
    }
    assert check_rels(
        neo4j_session,
        "WorkdayTenant",
        "id",
        "WorkdayOrganization",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/Engineering Department"),
        (TEST_TENANT_ID, "wd5-services1.myworkday.com/example/Executive Department"),
    }

    # Verify the nodes that belong to no tenant were removed
    legacy_nodes = neo4j_session.run(
        """
        MATCH (n) WHERE n.id IN ['emp001', 'Engineering Department']
        RETURN count(n) AS count
        """
    ).single()["count"]
    assert legacy_nodes == 0


@patch("cartography.intel.workday.people.get_workday_directory")
def test_each_tenant_holds_its_own_people(mock_get_workday_directory, neo4j_session):
    # Arrange: two Workday tenants both have an employee shared-001 in an Engineering
    # organization, reporting to their shared-002.
    query = """
        MATCH (h:WorkdayHuman {employee_id: 'shared-001'})
        OPTIONAL MATCH (t:WorkdayTenant)-[:RESOURCE]->(h)
        OPTIONAL MATCH (h)-[:MEMBER_OF_ORGANIZATION]->(o:WorkdayOrganization)
        OPTIONAL MATCH (h)-[:REPORTS_TO]->(m:WorkdayHuman)
        RETURN t.id, h.title, collect(DISTINCT o.id), collect(DISTINCT m.name)
        ORDER BY t.id
    """

    def sync(tenant, employee_ids, update_tag):
        mock_get_workday_directory.return_value = {
            "Report_Entry": [
                {
                    "Employee_ID": employee_id,
                    "Name": f"{tenant} {employee_id}",
                    "businessTitle": f"{tenant} engineer",
                    "Supervisory_Organization": "Engineering",
                    "Worker_s_Manager_group": [{"Manager_ID": "shared-002"}],
                }
                for employee_id in employee_ids
            ],
        }
        sync_workday_people(
            neo4j_session,
            f"https://wd5-services1.myworkday.com/ccx/service/customreport2/{tenant}/ISU/directory",
            TEST_WORKDAY_LOGIN,
            TEST_WORKDAY_PASSWORD,
            update_tag,
        )

    shelbyville = [
        "wd5-services1.myworkday.com/shelbyville",
        "shelbyville engineer",
        ["wd5-services1.myworkday.com/shelbyville/Engineering"],
        ["shelbyville shared-002"],
    ]
    springfield = [
        "wd5-services1.myworkday.com/springfield",
        "springfield engineer",
        ["wd5-services1.myworkday.com/springfield/Engineering"],
        ["springfield shared-002"],
    ]

    # Act: each tenant syncs on its own, with its own update tag.
    sync("springfield", ["shared-001", "shared-002"], 1)
    sync("shelbyville", ["shared-001", "shared-002"], 2)

    # Assert: each tenant holds its own person, in its own organization, with its own manager.
    assert neo4j_session.run(query).values() == [shelbyville, springfield]

    # Act and assert: dropping the person from one tenant leaves the other's node.
    sync("springfield", ["shared-002"], 3)
    assert neo4j_session.run(query).values() == [shelbyville]
