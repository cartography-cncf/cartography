from unittest.mock import MagicMock
from unittest.mock import patch

from azure.core.exceptions import HttpResponseError
from azure.mgmt.security.models import SecurityAssessmentResponse

import cartography.intel.azure.security_center as security_center
from tests.data.azure.security_center import MOCK_ASSESSMENTS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
ASSESSMENT_ID = MOCK_ASSESSMENTS[0]["id"]
STALE_ASSESSMENT_ID = (
    "/subscriptions/00-00-00-00/providers/Microsoft.Security/assessments/"
    "00000000-0000-0000-0000-000000000002"
)


def _sdk_assessments():
    return [SecurityAssessmentResponse.deserialize(a) for a in MOCK_ASSESSMENTS]


def _create_subscription(neo4j_session):
    neo4j_session.run(
        """
        MERGE (s:AzureSubscription{id: $sub_id})
        SET s.lastupdated = $update_tag
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
        update_tag=TEST_UPDATE_TAG,
    )


@patch("cartography.intel.azure.security_center.get_assessments")
def test_sync_assessments(mock_get, neo4j_session):
    """
    Test that we can correctly sync Azure Security Assessment data and relationships.
    """
    # Arrange
    mock_get.return_value = _sdk_assessments()
    _create_subscription(neo4j_session)

    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
    }

    # Act
    security_center.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert Nodes
    expected_nodes = {
        (
            "/subscriptions/00-00-00-00/providers/Microsoft.Security/assessments/00000000-0000-0000-0000-000000000001",
            "00000000-0000-0000-0000-000000000001",
        ),
    }
    actual_nodes = check_nodes(neo4j_session, "AzureSecurityAssessment", ["id", "name"])
    assert actual_nodes == expected_nodes
    assert check_nodes(
        neo4j_session,
        "AzureSecurityAssessment",
        ["description", "remediation_description"],
    ) == {
        (
            "This is a test security assessment description.",
            "This is a test remediation description.",
        ),
    }

    # Assert Relationships
    expected_rels = {
        (
            TEST_SUBSCRIPTION_ID,
            "/subscriptions/00-00-00-00/providers/Microsoft.Security/assessments/00000000-0000-0000-0000-000000000001",
        ),
    }
    actual_rels = check_rels(
        neo4j_session,
        "AzureSubscription",
        "id",
        "AzureSecurityAssessment",
        "id",
        "RESOURCE",
    )
    assert actual_rels == expected_rels

    expected_tags = {
        f"{TEST_SUBSCRIPTION_ID}|env:prod",
        f"{TEST_SUBSCRIPTION_ID}|service:security",
    }
    tag_nodes = neo4j_session.run(
        "MATCH (t:AzureTag) WHERE t.id STARTS WITH $sub_id RETURN t.id",
        sub_id=TEST_SUBSCRIPTION_ID,
    )
    actual_tags = {n["t.id"] for n in tag_nodes}
    assert actual_tags == expected_tags

    # Check Tag Relationships
    expected_tag_rels = {
        (ASSESSMENT_ID, f"{TEST_SUBSCRIPTION_ID}|env:prod"),
        (ASSESSMENT_ID, f"{TEST_SUBSCRIPTION_ID}|service:security"),
    }
    result = neo4j_session.run(
        """
        MATCH (sa:AzureSecurityAssessment)-[:TAGGED]->(t:AzureTag)
        WHERE sa.id STARTS WITH '/subscriptions/' + $sub_id
        RETURN sa.id, t.id
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
    )
    actual_tag_rels = {(r["sa.id"], r["t.id"]) for r in result}
    assert actual_tag_rels == expected_tag_rels


@patch("cartography.intel.azure.security_center.get_assessments")
def test_sync_assessments_keeps_existing_nodes_when_listing_fails(
    mock_get, neo4j_session
):
    # Arrange
    _create_subscription(neo4j_session)
    neo4j_session.run(
        """
        MATCH (s:AzureSubscription{id: $sub_id})
        MERGE (s)-[:RESOURCE]->(a:AzureSecurityAssessment{id: $id})
        SET a.lastupdated = $old_tag
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
        id=STALE_ASSESSMENT_ID,
        old_tag=TEST_UPDATE_TAG - 1,
    )

    def _fail_after_first_page():
        yield from _sdk_assessments()
        raise HttpResponseError("Service unavailable")

    mock_get.return_value = _fail_after_first_page()

    # Act
    security_center.sync(
        neo4j_session,
        MagicMock(),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID},
    )

    # Assert
    assert check_nodes(neo4j_session, "AzureSecurityAssessment", ["id"]) >= {
        (ASSESSMENT_ID,),
        (STALE_ASSESSMENT_ID,),
    }
