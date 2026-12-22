from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from workos import NotFoundError
from workos import ServerError

from cartography.intel.workos import api_keys
from cartography.intel.workos import application_client_secrets
from cartography.intel.workos import directory_groups
from cartography.intel.workos import directory_users
from cartography.intel.workos import organization_domains
from cartography.intel.workos import organization_memberships


def _client(error: Exception) -> MagicMock:
    def answer(*args, **kwargs):
        if "deleted" in (*args, *kwargs.values()):
            raise error
        return ["child"]

    client = MagicMock()
    client.api_keys.list_organization_api_keys.side_effect = answer
    client.connect.list_application_client_secrets.side_effect = answer
    client.directory_sync.list_groups.side_effect = answer
    client.directory_sync.list_users.side_effect = answer
    client.organization_membership.list_organization_memberships.side_effect = answer
    client.organizations.get_organization.side_effect = lambda id: SimpleNamespace(
        domains=answer(id)
    )
    return client


@pytest.mark.parametrize(
    "module, expected",
    [
        (api_keys, ["child"]),
        (application_client_secrets, {"kept": ["child"]}),
        (directory_groups, ["child"]),
        (directory_users, ["child"]),
        (organization_domains, ["child"]),
        (organization_memberships, ["child"]),
    ],
)
def test_get_skips_parent_deleted_during_sync(module, expected):
    client = _client(NotFoundError("not found"))

    assert module.get(client, ["deleted", "kept"]) == expected


def test_get_raises_on_other_errors():
    # A skipped parent loses its children at cleanup, so an outage must not skip.
    client = _client(ServerError("unavailable"))

    with pytest.raises(ServerError):
        api_keys.get(client, ["deleted", "kept"])
