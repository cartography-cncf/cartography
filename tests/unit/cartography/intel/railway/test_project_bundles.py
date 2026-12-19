from unittest.mock import Mock
from unittest.mock import patch

import pytest

import cartography.intel.railway
import cartography.intel.railway.projects
from cartography.intel.railway.utils import RailwayGraphQLError

BASE_URL = "https://backboard.railway.com/graphql/v2"
LIVE_PROJECT = {"id": "live-project"}
DELETED_PROJECT = {"id": "deleted-project"}


def _bundles(_session, _url, project_id):
    if project_id == DELETED_PROJECT["id"]:
        raise RailwayGraphQLError([{"message": "Not Authorized"}])
    return {"id": project_id}


@patch.object(
    cartography.intel.railway.projects,
    "get_project_bundle",
    side_effect=_bundles,
)
def test_project_refused_mid_sync_is_left_out(mock_bundle):
    bundles = cartography.intel.railway._get_project_bundles(
        Mock(),
        BASE_URL,
        [LIVE_PROJECT, DELETED_PROJECT],
    )

    assert bundles == {"live-project": {"id": "live-project"}}


@patch.object(
    cartography.intel.railway.projects,
    "get_project_bundle",
    side_effect=_bundles,
)
def test_every_project_refused_raises(mock_bundle):
    with pytest.raises(RailwayGraphQLError, match="Not Authorized"):
        cartography.intel.railway._get_project_bundles(
            Mock(),
            BASE_URL,
            [DELETED_PROJECT],
        )
