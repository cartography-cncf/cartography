from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.cli


def test_vultr_cli_config(monkeypatch):
    # Arrange
    cli = cartography.cli.CLI(MagicMock(), "test")
    monkeypatch.setenv("TEST_VULTR_API_KEY", "vultr_test_key")

    # Act
    with patch("cartography.sync.run_with_config", return_value=0) as run:
        exit_code = cli.main(
            [
                "--neo4j-uri",
                "bolt://localhost:7687",
                "--selected-modules",
                "vultr",
                "--vultr-api-key-env-var",
                "TEST_VULTR_API_KEY",
                "--vultr-account-id",
                "example-account",
            ]
        )

    # Assert
    assert exit_code == 0
    config = run.call_args.args[1]
    assert config.vultr_api_key == "vultr_test_key"
    assert config.vultr_account_id == "example-account"
