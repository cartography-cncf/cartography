from unittest.mock import patch

import requests

import cartography.intel.sentry.organizations
import tests.data.sentry.organizations
from tests.integration.util import check_nodes

TEST_UPDATE_TAG = 123456789
TEST_BASE_URL = "https://sentry.io/api/0"
TEST_ORG_ID = f"{TEST_BASE_URL}/organizations/100"


@patch.object(
    cartography.intel.sentry.organizations,
    "get",
    return_value=tests.data.sentry.organizations.SENTRY_ORGANIZATIONS,
)
def test_sync_sentry_organizations(mock_api, neo4j_session):
    # Arrange: an organization and a team that an earlier version keyed on their Sentry IDs.
    neo4j_session.run(
        """
        MERGE (o:SentryOrganization {id: '100'})
        MERGE (o)-[:RESOURCE]->(:SentryTeam {id: '200'})
        """,
    )
    api_session = requests.Session()

    # Act
    orgs = cartography.intel.sentry.organizations.sync(
        neo4j_session,
        api_session,
        TEST_UPDATE_TAG,
        TEST_BASE_URL,
    )
    for org in orgs:
        cartography.intel.sentry.organizations.migrate_legacy_organization(
            neo4j_session, org, TEST_UPDATE_TAG
        )

    # Assert: the organization is keyed on the instance URL, and the legacy nodes are gone.
    assert check_nodes(
        neo4j_session, "SentryOrganization", ["id", "sentry_id", "slug"]
    ) == {
        (TEST_ORG_ID, "100", "simpson-corp"),
    }
    assert check_nodes(neo4j_session, "SentryTeam", ["id"]) == set()

    # Verify semantic label
    assert check_nodes(neo4j_session, "Tenant", ["id"]) == {
        (TEST_ORG_ID,),
    }
