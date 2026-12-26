import json
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests
from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.core.pipeline.transport import HttpTransport
from azure.core.pipeline.transport import RequestsTransportResponse
from azure.mgmt.security import SecurityCenter

import cartography.intel.azure.security_center as security_center
from tests.data.azure.security_center import MOCK_ASSESSMENTS
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
}
POLICY_ASSESSMENT_ID = MOCK_ASSESSMENTS[0]["id"]
CONTAINER_ASSESSMENT_ID = MOCK_ASSESSMENTS[1]["id"]
STALE_ASSESSMENT_ID = (
    "/subscriptions/00-00-00-00/providers/Microsoft.Security/assessments/"
    "00000000-0000-0000-0000-000000000002"
)
NEXT_PAGE = "https://management.azure.com/subscriptions/00-00-00-00/next"


class _FakeCredential:
    def get_token(self, *_scopes, **_kwargs):
        return AccessToken("token", 9999999999)


class _PagedTransport(HttpTransport):
    """Answers each request with the next response: a page body, or an HTTP status."""

    def __init__(self, responses):
        self._responses = iter(responses)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def open(self):
        pass

    def close(self):
        pass

    def send(self, request, **_kwargs):
        body = next(self._responses)
        response = requests.Response()
        response.headers["Content-Type"] = "application/json"
        if isinstance(body, int):
            response.status_code = body
            body = {"error": {"code": "ServiceUnavailable", "message": "Try later."}}
        else:
            response.status_code = 200
        response._content = json.dumps(body).encode()
        return RequestsTransportResponse(request, response)


def _security_center_answering(*responses):
    def _client(_credential, subscription_id):
        return SecurityCenter(
            _FakeCredential(),
            subscription_id,
            transport=_PagedTransport(responses),
            retry_total=0,
        )

    return _client


def _seed_subscription_with_stale_assessment(neo4j_session):
    neo4j_session.run("MATCH (a:AzureSecurityAssessment) DETACH DELETE a")
    neo4j_session.run(
        """
        MERGE (s:AzureSubscription{id: $sub_id})
        SET s.lastupdated = $update_tag
        MERGE (s)-[:RESOURCE]->(a:AzureSecurityAssessment{id: $stale_id})
        SET a.lastupdated = $update_tag - 1
        """,
        sub_id=TEST_SUBSCRIPTION_ID,
        stale_id=STALE_ASSESSMENT_ID,
        update_tag=TEST_UPDATE_TAG,
    )


@patch.object(security_center, "ASSESSMENT_BATCH_SIZE", 1)
def test_sync_assessments_loads_every_page_and_removes_stale_assessments(
    neo4j_session,
):
    # Arrange
    _seed_subscription_with_stale_assessment(neo4j_session)
    client = _security_center_answering(
        {"value": [MOCK_ASSESSMENTS[0]], "nextLink": NEXT_PAGE},
        {"value": [MOCK_ASSESSMENTS[1]]},
    )

    # Act
    with patch.object(security_center, "SecurityCenter", client):
        security_center.sync(
            neo4j_session,
            MagicMock(),
            TEST_SUBSCRIPTION_ID,
            TEST_UPDATE_TAG,
            COMMON_JOB_PARAMETERS,
        )

    # Assert
    assert check_nodes(
        neo4j_session,
        "AzureSecurityAssessment",
        ["id", "display_name", "description", "remediation_description"],
    ) == {
        (
            POLICY_ASSESSMENT_ID,
            "Secure transfer to storage accounts should be enabled",
            "This is a test security assessment description.",
            "This is a test remediation description.",
        ),
        (CONTAINER_ASSESSMENT_ID, "Update libc6", None, None),
    }
    assert check_rels(
        neo4j_session,
        "AzureSubscription",
        "id",
        "AzureSecurityAssessment",
        "id",
        "RESOURCE",
    ) == {
        (TEST_SUBSCRIPTION_ID, POLICY_ASSESSMENT_ID),
        (TEST_SUBSCRIPTION_ID, CONTAINER_ASSESSMENT_ID),
    }
    assert check_rels(
        neo4j_session,
        "AzureSecurityAssessment",
        "id",
        "AzureTag",
        "id",
        "TAGGED",
    ) == {
        (POLICY_ASSESSMENT_ID, f"{TEST_SUBSCRIPTION_ID}|env:prod"),
        (POLICY_ASSESSMENT_ID, f"{TEST_SUBSCRIPTION_ID}|service:security"),
    }


@patch.object(security_center, "ASSESSMENT_BATCH_SIZE", 1)
def test_sync_assessments_raises_and_keeps_stale_assessments_when_a_page_fails(
    neo4j_session,
):
    # Arrange
    _seed_subscription_with_stale_assessment(neo4j_session)
    client = _security_center_answering(
        {"value": [MOCK_ASSESSMENTS[0]], "nextLink": NEXT_PAGE},
        503,
    )

    # Act
    with patch.object(security_center, "SecurityCenter", client):
        with pytest.raises(HttpResponseError, match="ServiceUnavailable"):
            security_center.sync(
                neo4j_session,
                MagicMock(),
                TEST_SUBSCRIPTION_ID,
                TEST_UPDATE_TAG,
                COMMON_JOB_PARAMETERS,
            )

    # Assert
    assert check_nodes(neo4j_session, "AzureSecurityAssessment", ["id"]) == {
        (POLICY_ASSESSMENT_ID,),
        (STALE_ASSESSMENT_ID,),
    }
