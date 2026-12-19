import logging
from unittest.mock import patch

import pytest
import requests

import cartography.intel.github.organizations
import cartography.intel.github.util
from cartography.intel.github.organizations import get
from cartography.intel.github.organizations import get_domains
from tests.data.github.organizations import ORG_FORBIDDEN


def _http_error(status):
    response = requests.Response()
    response.status_code = status
    return requests.exceptions.HTTPError(response=response)


@patch.object(
    cartography.intel.github.util,
    "call_github_rest_api",
    side_effect=_http_error(502),
)
def test_get_settings_unexpected_error_propagates(mock_rest):
    # Act and assert
    with pytest.raises(requests.exceptions.HTTPError):
        get("token", "https://api.github.com/graphql", "simpsoncorp")


@pytest.mark.parametrize(
    "token, error_type, level",
    [
        ("ghs_app", "FORBIDDEN", logging.DEBUG),
        ("ghp_classic", "FORBIDDEN", logging.WARNING),
        ("ghs_app", "INTERNAL", logging.WARNING),
    ],
)
def test_get_domains_logs_owner_only_refusal_at_debug_only_for_apps(
    caplog, token, error_type, level
):
    # Arrange
    response = {
        **ORG_FORBIDDEN,
        "errors": [{**ORG_FORBIDDEN["errors"][0], "type": error_type}],
    }

    # Act
    with patch.object(
        cartography.intel.github.organizations,
        "call_github_api",
        return_value=response,
    ):
        with caplog.at_level(logging.DEBUG):
            domains = get_domains(
                token, "https://api.github.com/graphql", "simpsoncorp"
            )

    # Assert
    assert domains is None
    assert [r.levelno for r in caplog.records] == [level]
