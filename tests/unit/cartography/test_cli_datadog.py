from unittest.mock import Mock
from unittest.mock import patch

import pytest

from cartography.cli import CLI


@pytest.mark.parametrize("option", ["api-key", "app-key"])
@pytest.mark.parametrize("value", [None, ""])
def test_datadog_cli_rejects_missing_credentials(option, value, monkeypatch, caplog):
    # Arrange
    env_var = "TEST_DATADOG_CREDENTIAL"
    if value is None:
        monkeypatch.delenv(env_var, raising=False)
    else:
        monkeypatch.setenv(env_var, value)
    cli = CLI(Mock(), "test")

    # Act
    with patch("cartography.sync.run_with_config") as run:
        exit_code = cli.main(
            [
                "--neo4j-uri",
                "bolt://localhost:7687",
                "--selected-modules",
                "datadog",
                f"--datadog-{option}-env-var",
                env_var,
            ],
        )

    # Assert
    assert exit_code == 1
    assert f"Environment variable {env_var} is not set or is empty" in caplog.text
    run.assert_not_called()
