from unittest.mock import Mock
from unittest.mock import patch

import pytest

from cartography.cli import CLI


@pytest.mark.parametrize("allow_partial", [False, True])
def test_oci_registry_partial_sync_is_opt_in(allow_partial):
    # Arrange
    cli = CLI(Mock(), "test")
    args = [
        "--neo4j-uri",
        "bolt://localhost:7687",
        "--selected-modules",
        "oci_registry",
        "--oci-registry-url",
        "https://registry.example.com",
    ]
    if allow_partial:
        args.append("--oci-registry-allow-partial")

    # Act
    with patch("cartography.sync.run_with_config", return_value=0) as run:
        exit_code = cli.main(args)

    # Assert
    assert exit_code == 0
    run.assert_called_once()
    assert run.call_args.args[1].oci_registry_allow_partial is allow_partial
