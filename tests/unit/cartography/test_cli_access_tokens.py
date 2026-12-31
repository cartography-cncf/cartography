from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.cli


def test_azure_cli_reads_access_token_from_env(monkeypatch):
    # Arrange
    cli = cartography.cli.CLI(MagicMock(), "test")
    monkeypatch.setenv("TEST_AZURE_ACCESS_TOKEN", "test-arm-token")

    # Act
    with patch("cartography.sync.run_with_config", return_value=0) as run:
        exit_code = cli.main(
            [
                "--neo4j-uri",
                "bolt://localhost:7687",
                "--selected-modules",
                "azure",
                "--azure-access-token-env-var",
                "TEST_AZURE_ACCESS_TOKEN",
            ]
        )

    # Assert
    assert exit_code == 0
    config = run.call_args.args[1]
    assert config.azure_access_token == "test-arm-token"
    assert not config.azure_sp_auth


def test_microsoft_cli_reads_access_token_from_env(monkeypatch):
    # Arrange
    cli = cartography.cli.CLI(MagicMock(), "test")
    monkeypatch.setenv("TEST_MICROSOFT_ACCESS_TOKEN", "test-graph-token")

    # Act
    with patch("cartography.sync.run_with_config", return_value=0) as run:
        exit_code = cli.main(
            [
                "--neo4j-uri",
                "bolt://localhost:7687",
                "--selected-modules",
                "microsoft",
                "--microsoft-tenant-id",
                "tenant-id",
                "--microsoft-access-token-env-var",
                "TEST_MICROSOFT_ACCESS_TOKEN",
            ]
        )

    # Assert
    assert exit_code == 0
    config = run.call_args.args[1]
    assert config.microsoft_access_token == "test-graph-token"
    assert config.microsoft_delegated_auth is True


@pytest.mark.parametrize("value", [None, ""])
def test_hex_cli_rejects_missing_token(monkeypatch, caplog, value):
    name = "TEST_HEX_TOKEN"
    if value is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, value)
    cli = cartography.cli.CLI(MagicMock(), "test")
    assert (
        cli.main(
            [
                "--neo4j-uri",
                "bolt://localhost:7687",
                "--selected-modules",
                "hex",
                "--hex-api-token-env-var",
                name,
            ]
        )
        != 0
    )
    assert f"Environment variable {name} is not set or is empty" in caplog.text
