import pytest

from cartography.intel.openai import adminapikeys
from cartography.intel.openai import apikeys


@pytest.mark.parametrize(
    "transform, key",
    [
        pytest.param(
            apikeys.transform,
            {"id": "key_1", "owner": {"type": "user"}},
            id="project key without a user",
        ),
        pytest.param(
            adminapikeys.transform,
            {"id": "key_1", "owner": {"type": "user", "id": None}},
            id="admin key without an owner ID",
        ),
    ],
)
def test_user_owned_key_without_an_owner_id_has_no_owner(transform, key):
    (transformed,) = transform([key], "org-x")

    assert "owner_user_id" not in transformed
