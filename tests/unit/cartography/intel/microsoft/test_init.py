import logging
from unittest.mock import MagicMock
from unittest.mock import patch

import jwt
import pytest

from cartography.config import Config
from cartography.intel.microsoft import credentials
from cartography.intel.microsoft import start_microsoft_ingestion

TEST_TENANT_GUID = "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"


@pytest.fixture(autouse=True)
def graph_token_for_test_tenant():
    with patch.object(credentials, "make_credential") as mock_make_credential:
        mock_make_credential.return_value.get_token.return_value.token = jwt.encode(
            {"tid": TEST_TENANT_GUID},
            "test-signing-key-not-verified-by-cartography",
            "HS256",
        )
        yield


@patch("cartography.intel.microsoft.start_defender_ingestion")
@patch("cartography.intel.microsoft.start_o365_ingestion")
@patch("cartography.intel.microsoft.start_intune_ingestion")
@patch("cartography.intel.microsoft.start_entra_ingestion")
def test_delegated_auth_runs_only_entra(
    mock_start_entra,
    mock_start_intune,
    mock_start_o365,
    mock_start_defender,
    caplog,
) -> None:
    # Arrange
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        microsoft_tenant_id="tenant-id",
        microsoft_delegated_auth=True,
    )

    # Act
    with caplog.at_level(logging.WARNING):
        start_microsoft_ingestion(MagicMock(), config)

    # Assert
    mock_start_entra.assert_called_once()
    mock_start_intune.assert_not_called()
    mock_start_o365.assert_not_called()
    mock_start_defender.assert_not_called()
    assert "best-effort Entra-only mode" in caplog.text


@patch("cartography.intel.microsoft.start_defender_ingestion")
@patch("cartography.intel.microsoft.start_o365_ingestion")
@patch("cartography.intel.microsoft.start_intune_ingestion")
@patch("cartography.intel.microsoft.start_entra_ingestion")
def test_requested_syncs_skip_unrequested_intune_and_o365(
    mock_start_entra,
    mock_start_intune,
    mock_start_o365,
    mock_start_defender,
) -> None:
    # Arrange
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        microsoft_tenant_id="tenant-id",
        microsoft_client_id="client-id",
        microsoft_client_secret="client-secret",
        microsoft_requested_syncs="groups,intune",
    )

    # Act
    start_microsoft_ingestion(MagicMock(), config)

    # Assert
    mock_start_entra.assert_called_once()
    mock_start_intune.assert_called_once()
    mock_start_o365.assert_not_called()
    mock_start_defender.assert_not_called()


@patch("cartography.intel.microsoft.start_defender_ingestion")
@patch("cartography.intel.microsoft.start_o365_ingestion")
@patch("cartography.intel.microsoft.start_intune_ingestion")
@patch("cartography.intel.microsoft.start_entra_ingestion")
def test_requested_syncs_can_select_only_a_defender_dataset(
    mock_start_entra,
    mock_start_intune,
    mock_start_o365,
    mock_start_defender,
) -> None:
    # Arrange
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        microsoft_tenant_id="tenant-id",
        microsoft_client_id="client-id",
        microsoft_client_secret="client-secret",
        microsoft_requested_syncs="defender_alerts",
    )

    # Act
    start_microsoft_ingestion(MagicMock(), config)

    # Assert
    mock_start_entra.assert_called_once()
    mock_start_intune.assert_not_called()
    mock_start_o365.assert_not_called()
    mock_start_defender.assert_called_once()


@patch("cartography.intel.microsoft.start_defender_ingestion")
@patch("cartography.intel.microsoft.start_o365_ingestion")
@patch("cartography.intel.microsoft.start_intune_ingestion")
@patch("cartography.intel.microsoft.start_entra_ingestion")
def test_full_sync_includes_defender(
    mock_start_entra,
    mock_start_intune,
    mock_start_o365,
    mock_start_defender,
) -> None:
    # Arrange
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        microsoft_tenant_id="tenant-id",
        microsoft_client_id="client-id",
        microsoft_client_secret="client-secret",
    )

    # Act
    start_microsoft_ingestion(MagicMock(), config)

    # Assert
    mock_start_defender.assert_called_once()


@pytest.mark.parametrize(
    "configured_tenant_id",
    ["contoso.onmicrosoft.com", TEST_TENANT_GUID.upper()],
)
@patch("cartography.intel.microsoft.start_defender_ingestion")
@patch("cartography.intel.microsoft.start_o365_ingestion")
@patch("cartography.intel.microsoft.start_intune_ingestion")
@patch("cartography.intel.microsoft.start_entra_ingestion")
def test_syncs_key_on_the_tenant_guid(
    mock_start_entra,
    mock_start_intune,
    mock_start_o365,
    mock_start_defender,
    configured_tenant_id,
):
    # Arrange
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        microsoft_tenant_id=configured_tenant_id,
        microsoft_client_id="client-id",
        microsoft_client_secret="client-secret",
    )

    # Act
    start_microsoft_ingestion(MagicMock(), config)

    # Assert
    for start in (
        mock_start_entra,
        mock_start_intune,
        mock_start_o365,
        mock_start_defender,
    ):
        assert start.call_args.args[1].microsoft_tenant_id == TEST_TENANT_GUID
