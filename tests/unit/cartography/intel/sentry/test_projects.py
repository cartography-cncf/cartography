from unittest.mock import MagicMock
from unittest.mock import patch

import pytest
import requests

import cartography.intel.sentry.projects
from tests.data.sentry.projects import SENTRY_PROJECTS

BASE_URL = "https://sentry.io/api/0"


def _detail_or_error(status_by_slug):
    def call(_session, url, params=None):
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        if slug in status_by_slug:
            response = requests.Response()
            response.status_code = status_by_slug[slug]
            raise requests.exceptions.HTTPError(response=response)
        return MagicMock(
            json=lambda: next(p for p in SENTRY_PROJECTS if p["slug"] == slug)
        )

    return call


@patch.object(
    cartography.intel.sentry.projects,
    "get_paginated_results",
    return_value=SENTRY_PROJECTS,
)
def test_get_skips_a_project_deleted_during_sync(_mock_list):
    with patch.object(
        cartography.intel.sentry.projects,
        "call_sentry_api",
        side_effect=_detail_or_error({"frontend-app": 404}),
    ):
        projects = cartography.intel.sentry.projects.get(
            requests.Session(), BASE_URL, "simpson-corp"
        )

    assert [p["slug"] for p in projects] == ["backend-api"]


@patch.object(
    cartography.intel.sentry.projects,
    "get_paginated_results",
    return_value=SENTRY_PROJECTS,
)
def test_get_stops_when_a_project_cannot_be_read(_mock_list):
    with patch.object(
        cartography.intel.sentry.projects,
        "call_sentry_api",
        side_effect=_detail_or_error({"frontend-app": 403}),
    ):
        with pytest.raises(requests.exceptions.HTTPError):
            cartography.intel.sentry.projects.get(
                requests.Session(), BASE_URL, "simpson-corp"
            )
