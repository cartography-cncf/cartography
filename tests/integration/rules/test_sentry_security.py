from unittest.mock import patch

import pytest
import requests

import cartography.intel.sentry.organizations
import cartography.intel.sentry.projects
from cartography.rules.data.rules.sentry_security import sentry_data_scrubbing_disabled
from tests.data.sentry.organizations import SENTRY_ORGANIZATIONS
from tests.data.sentry.projects import SENTRY_PROJECTS

TEST_UPDATE_TAG = 123456789
TEST_BASE_URL = "https://sentry.io/api/0"
FACT = sentry_data_scrubbing_disabled.facts[0]


def _sync(neo4j_session, org_settings, project_settings):
    orgs = [{**org, **org_settings} for org in SENTRY_ORGANIZATIONS]
    projects = [
        {**project, **project_settings.get(project["id"], {})}
        for project in SENTRY_PROJECTS
    ]
    with (
        patch.object(cartography.intel.sentry.organizations, "get", return_value=orgs),
        patch.object(cartography.intel.sentry.projects, "get", return_value=projects),
    ):
        cartography.intel.sentry.organizations.sync(
            neo4j_session, requests.Session(), TEST_UPDATE_TAG, TEST_BASE_URL
        )
        cartography.intel.sentry.projects.sync(
            neo4j_session,
            requests.Session(),
            "100",
            "simpson-corp",
            TEST_UPDATE_TAG,
            {"UPDATE_TAG": TEST_UPDATE_TAG, "ORG_ID": "100"},
            TEST_BASE_URL,
        )


@pytest.mark.parametrize(
    ("org_settings", "project_settings", "expected", "evaluated"),
    [
        pytest.param({}, {}, {"401"}, 2, id="project-scrubbing-off"),
        pytest.param(
            {"dataScrubber": True}, {}, set(), 2, id="organization-setting-overrides"
        ),
        pytest.param(
            {"dataScrubber": True, "dataScrubberDefaults": False},
            {"401": {"dataScrubberDefaults": False}},
            {"401"},
            2,
            id="default-scrubbers-off",
        ),
        pytest.param(
            {},
            {"401": {"dataScrubber": None, "dataScrubberDefaults": None}},
            set(),
            1,
            id="settings-not-synced-yet",
        ),
    ],
)
def test_flags_projects_that_store_events_unscrubbed(
    neo4j_session, org_settings, project_settings, expected, evaluated
):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    _sync(neo4j_session, org_settings, project_settings)

    # Act
    rows = neo4j_session.run(FACT.cypher_query).data()
    visual = neo4j_session.run(FACT.cypher_visual_query).graph()
    count = neo4j_session.run(FACT.cypher_count_query).single()["count"]

    # Assert
    assert {row["id"] for row in rows} == expected
    assert {
        node["id"] for node in visual.nodes if FACT.asset_label in node.labels
    } == expected
    assert count == evaluated
