from unittest.mock import MagicMock
from unittest.mock import patch

import jwt
import pytest

from cartography.config import Config
from cartography.intel.azure import start_azure_ingestion
from cartography.intel.azure.util.credentials import Authenticator
from tests.integration import settings
from tests.integration.util import check_nodes

TEST_SUBSCRIPTION_ID = "00000000-0000-0000-0000-000000000000"
TEST_TENANT_ID = "00000000-0000-0000-0000-000000000001"
TEST_TENANT_GUID = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
# A fake JWT token string for testing.
TEST_TOKEN = "fake-header.eyJ0aWQiOiAiMDAwMDAwMDAtMDAwMC0wMDAwLTAwMDAtMDAwMDAwMDAwMDAxIn0=.fake-signature"


@patch("cartography.intel.azure.util.credentials._get_tenant_id_from_token")
@patch("cartography.intel.azure.util.credentials.SubscriptionClient")
@patch("cartography.intel.azure.util.credentials.AzureCliCredential")
def test_authenticate_cli_success(
    mock_cli_credential, mock_subscription_client, mock_get_tenant
):
    """
    Test that authenticate_cli returns a valid Credentials object on success.
    """
    # Arrange
    mock_sub = MagicMock()
    mock_sub.subscription_id = TEST_SUBSCRIPTION_ID

    mock_sub_client_instance = mock_subscription_client.return_value
    mock_sub_client_instance.subscriptions.list.return_value = iter([mock_sub])

    mock_get_tenant.return_value = TEST_TENANT_ID

    # Act
    authenticator = Authenticator()
    credentials = authenticator.authenticate_cli()

    # Assert
    assert credentials is not None
    assert credentials.subscription_id == TEST_SUBSCRIPTION_ID
    assert credentials.tenant_id == TEST_TENANT_ID
    assert credentials.credential == mock_cli_credential.return_value


@patch("cartography.intel.azure.util.credentials.AzureCliCredential")
def test_authenticate_cli_failure(mock_cli_credential):
    """
    Test that authenticate_cli returns None when an exception occurs.
    """
    # Arrange: Configure the mock to raise an exception when an instance is created.
    mock_cli_credential.side_effect = Exception("Simulated authentication error")

    # Act
    authenticator = Authenticator()
    credentials = authenticator.authenticate_cli()

    # Assert
    assert credentials is None


@pytest.mark.parametrize(
    "configured_tenant_id",
    ["contoso.onmicrosoft.com", TEST_TENANT_GUID.upper()],
)
@patch("cartography.intel.azure.run_typed_analysis_job")
@patch("cartography.intel.azure.run_analysis_job")
@patch("cartography.intel.azure._sync_multiple_subscriptions")
@patch(
    "cartography.intel.azure.subscription.get_all_azure_subscriptions",
    return_value=[{"subscriptionId": TEST_SUBSCRIPTION_ID}],
)
@patch("cartography.intel.azure.util.credentials.ClientSecretCredential")
def test_client_secret_keys_tenant_on_token_guid(
    mock_client_secret_credential,
    mock_get_all_subscriptions,
    mock_sync_multiple_subscriptions,
    mock_run_analysis_job,
    mock_run_typed_analysis_job,
    neo4j_session,
    configured_tenant_id,
):
    # Arrange
    neo4j_session.run("MATCH (n:AzureTenant) DETACH DELETE n")
    mock_client_secret_credential.return_value.get_token.return_value.token = (
        jwt.encode(
            {"tid": TEST_TENANT_GUID},
            "test-signing-key-not-verified-by-cartography",
            "HS256",
        )
    )
    config = Config(
        neo4j_uri=settings.get("NEO4J_URL"),
        update_tag=1,
        azure_sp_auth=True,
        azure_tenant_id=configured_tenant_id,
        azure_client_id="client-id",
        azure_client_secret="client-secret",
        azure_sync_all_subscriptions=True,
        azure_requested_syncs="compute",
    )

    # Act
    start_azure_ingestion(neo4j_session, config)

    # Assert
    assert check_nodes(neo4j_session, "AzureTenant", ["id"]) == {(TEST_TENANT_GUID,)}
