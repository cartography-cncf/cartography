import pytest
import requests
import responses
from responses import matchers

import cartography.intel.railway
from cartography.intel.railway.utils import RailwayGraphQLError
from tests.data.railway.bundles import RAILWAY_PROJECT_BUNDLE
from tests.data.railway.bundles import RAILWAY_PROJECT_BUNDLE_REFUSED

BASE_URL = "https://backboard.railway.com/graphql/v2"
LIVE_PROJECT_ID = "33333333-3333-3333-3333-333333333333"
DELETED_PROJECT_ID = "34343434-3434-3434-3434-343434343434"


def _for_project(project_id):
    return [
        matchers.json_params_matcher(
            {"variables": {"projectId": project_id}},
            strict_match=False,
        ),
    ]


@responses.activate
def test_project_refused_mid_sync_is_left_out():
    responses.post(
        BASE_URL,
        json={"data": {"project": RAILWAY_PROJECT_BUNDLE}},
        match=_for_project(LIVE_PROJECT_ID),
    )
    responses.post(
        BASE_URL,
        json=RAILWAY_PROJECT_BUNDLE_REFUSED,
        match=_for_project(DELETED_PROJECT_ID),
    )

    bundles = cartography.intel.railway._get_project_bundles(
        requests.Session(),
        BASE_URL,
        [{"id": LIVE_PROJECT_ID}, {"id": DELETED_PROJECT_ID}],
    )

    assert list(bundles) == [LIVE_PROJECT_ID]


@responses.activate
def test_every_project_refused_raises():
    # A token that cannot read any bundle is a permission gap, not a sync-time deletion.
    responses.post(
        BASE_URL,
        json=RAILWAY_PROJECT_BUNDLE_REFUSED,
        match=_for_project(DELETED_PROJECT_ID),
    )

    with pytest.raises(RailwayGraphQLError, match="Not Authorized"):
        cartography.intel.railway._get_project_bundles(
            requests.Session(),
            BASE_URL,
            [{"id": DELETED_PROJECT_ID}],
        )
