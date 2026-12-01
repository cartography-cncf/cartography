from copy import deepcopy
from unittest.mock import patch

import pytest
import requests

import cartography.intel.baseten
import cartography.intel.baseten.apikeys
import cartography.intel.baseten.environment_groups
import cartography.intel.baseten.models
import cartography.intel.baseten.organization
import cartography.intel.baseten.secrets
import cartography.intel.baseten.teams
import cartography.intel.baseten.users
import tests.data.baseten.apikeys
import tests.data.baseten.environment_groups
import tests.data.baseten.models
import tests.data.baseten.organization
import tests.data.baseten.secrets
import tests.data.baseten.teams
import tests.data.baseten.users
from cartography.config import Config
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_ORG_ID = "org_springfield01"

TEAMS = tests.data.baseten.teams.BASETEN_TEAMS["teams"]
MODELS = tests.data.baseten.models.BASETEN_MODELS["models"]
API_KEYS = tests.data.baseten.apikeys.BASETEN_API_KEYS["keys"]
SECRETS_BY_TEAM = tests.data.baseten.secrets.BASETEN_SECRETS_BY_TEAM
ENVIRONMENT_GROUPS = [
    group
    for body in tests.data.baseten.environment_groups.BASETEN_ENVIRONMENT_GROUPS_BY_TEAM.values()
    for group in body["items"]
]


def _run_sync(
    neo4j_session,
    update_tag: int,
    api_keys: list[dict],
    *,
    teams: list[dict] = TEAMS,
    models: list[dict] = MODELS,
    secrets_by_team: dict[str, list[dict]] = SECRETS_BY_TEAM,
    environment_groups: list[dict] = ENVIRONMENT_GROUPS,
    environment_groups_error: Exception | None = None,
    enable_cleanup: bool = True,
) -> None:
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=update_tag,
        baseten_api_key="test-key",
        baseten_enable_cleanup=enable_cleanup,
    )
    with (
        patch.object(
            requests.Session,
            "get",
            side_effect=AssertionError("Unexpected Baseten API request"),
        ),
        patch.object(
            cartography.intel.baseten.organization,
            "get",
            return_value=tests.data.baseten.organization.BASETEN_ORGANIZATION,
        ),
        patch.object(cartography.intel.baseten.teams, "get", return_value=teams),
        patch.object(
            cartography.intel.baseten.users,
            "get",
            return_value=tests.data.baseten.users.BASETEN_USERS,
        ),
        patch.object(cartography.intel.baseten.models, "get", return_value=models),
        patch.object(
            cartography.intel.baseten.secrets,
            "get",
            return_value=secrets_by_team,
        ),
        patch.object(cartography.intel.baseten.apikeys, "get", return_value=api_keys),
        patch.object(
            cartography.intel.baseten.environment_groups,
            "get",
            return_value=environment_groups,
            side_effect=environment_groups_error,
        ),
    ):
        cartography.intel.baseten.start_baseten_ingestion(neo4j_session, config)


def test_sync_baseten(neo4j_session):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )

    # Act
    _run_sync(neo4j_session, TEST_UPDATE_TAG, API_KEYS)

    # Assert
    assert check_nodes(
        neo4j_session,
        "BasetenOrganization",
        [
            "id",
            "name",
            "allow_personal_api_keys",
            "aws_assume_role_enabled",
            "aws_assume_role_baseten_role_arn",
        ],
    ) == {
        (
            TEST_ORG_ID,
            "Springfield Nuclear",
            True,
            True,
            "arn:aws:iam::111122223333:role/baseten-assume-role",
        ),
    }
    assert check_nodes(neo4j_session, "BasetenTeam", ["id", "name", "default"]) == {
        ("team_default01", "Default", True),
        ("team_research01", "Research", False),
    }
    assert check_nodes(neo4j_session, "BasetenUser", ["id", "email"]) == {
        ("user_homer01", "hjsimpson@simpson.corp"),
        ("user_marge01", "mbsimpson@simpson.corp"),
    }
    assert check_nodes(neo4j_session, "BasetenSecret", ["id", "name"]) == {
        ("secret_hf01", "hf_access_token"),
        ("secret_wandb01", "wandb_api_key"),
    }
    assert check_nodes(
        neo4j_session,
        "BasetenApiKey",
        ["id", "type", "owner_email"],
    ) == {
        (f"{TEST_ORG_ID}/abCD1234", "PERSONAL", "hjsimpson@simpson.corp"),
        (f"{TEST_ORG_ID}/efGH5678", "WORKSPACE_INVOKE", None),
        (f"{TEST_ORG_ID}/ijKL9012", "WORKSPACE_MANAGE_ALL", None),
    }
    assert check_nodes(
        neo4j_session,
        "BasetenEnvironmentGroup",
        ["id", "is_restricted"],
    ) == {
        ("team_default01/production", True),
        ("team_default01/staging", False),
    }

    # Every node is scoped to the organization.
    for label, ids in (
        ("BasetenTeam", {"team_default01", "team_research01"}),
        ("BasetenUser", {"user_homer01", "user_marge01"}),
        ("BasetenModel", {"model_llama01", "model_whisper01"}),
        ("BasetenSecret", {"secret_hf01", "secret_wandb01"}),
        (
            "BasetenApiKey",
            {
                f"{TEST_ORG_ID}/abCD1234",
                f"{TEST_ORG_ID}/efGH5678",
                f"{TEST_ORG_ID}/ijKL9012",
            },
        ),
        (
            "BasetenEnvironmentGroup",
            {"team_default01/production", "team_default01/staging"},
        ),
    ):
        assert check_rels(
            neo4j_session,
            "BasetenOrganization",
            "id",
            label,
            "id",
            "RESOURCE",
            rel_direction_right=True,
        ) == {(TEST_ORG_ID, node_id) for node_id in ids}

    # Team-owned resources are linked to their team by the team name Baseten reports.
    assert check_rels(
        neo4j_session,
        "BasetenTeam",
        "id",
        "BasetenModel",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        ("team_default01", "model_llama01"),
        ("team_research01", "model_whisper01"),
    }
    assert check_rels(
        neo4j_session,
        "BasetenTeam",
        "id",
        "BasetenSecret",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        ("team_default01", "secret_hf01"),
        ("team_research01", "secret_wandb01"),
    }
    assert check_rels(
        neo4j_session,
        "BasetenTeam",
        "id",
        "BasetenApiKey",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        ("team_default01", f"{TEST_ORG_ID}/efGH5678"),
        ("team_research01", f"{TEST_ORG_ID}/ijKL9012"),
    }
    assert check_rels(
        neo4j_session,
        "BasetenTeam",
        "id",
        "BasetenEnvironmentGroup",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        ("team_default01", "team_default01/production"),
        ("team_default01", "team_default01/staging"),
    }

    assert check_rels(
        neo4j_session,
        "BasetenApiKey",
        "id",
        "BasetenUser",
        "id",
        "OWNED_BY",
        rel_direction_right=True,
    ) == {(f"{TEST_ORG_ID}/abCD1234", "user_homer01")}
    assert check_rels(
        neo4j_session,
        "BasetenApiKey",
        "id",
        "BasetenModel",
        "id",
        "SCOPED_TO",
        rel_direction_right=True,
    ) == {
        (f"{TEST_ORG_ID}/efGH5678", "model_llama01"),
        (f"{TEST_ORG_ID}/ijKL9012", "model_whisper01"),
    }
    assert check_rels(
        neo4j_session,
        "BasetenUser",
        "id",
        "BasetenEnvironmentGroup",
        "id",
        "CAN_MANAGE",
        rel_direction_right=True,
    ) == {("user_marge01", "team_default01/production")}

    # Ontology semantic labels are applied.
    assert check_nodes(neo4j_session, "UserAccount", ["id", "_ont_email"]) >= {
        ("user_homer01", "hjsimpson@simpson.corp"),
        ("user_marge01", "mbsimpson@simpson.corp"),
    }
    assert check_nodes(
        neo4j_session, "BasetenApiKey", ["id", "_ont_name", "model_ids"]
    ) == {
        (f"{TEST_ORG_ID}/abCD1234", "homer-laptop", None),
        (f"{TEST_ORG_ID}/efGH5678", "production-inference", None),
        (f"{TEST_ORG_ID}/ijKL9012", "ijKL9012", None),
    }


@pytest.mark.parametrize(
    "error", [requests.HTTPError("403 Forbidden"), requests.Timeout()]
)
def test_sync_baseten_preserves_graph_when_last_endpoint_fails(neo4j_session, error):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )
    _run_sync(neo4j_session, TEST_UPDATE_TAG, API_KEYS)
    nodes_query = """
        MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten')
        RETURN elementId(n), labels(n), properties(n) ORDER BY elementId(n)
    """
    rels_query = """
        MATCH (n)-[r]->(m)
        WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten')
        RETURN elementId(n), type(r), properties(r), elementId(m)
        ORDER BY elementId(r)
    """
    nodes_before = neo4j_session.run(nodes_query).data()
    rels_before = neo4j_session.run(rels_query).data()

    # Act and assert
    with pytest.raises(type(error)):
        _run_sync(
            neo4j_session,
            TEST_UPDATE_TAG + 1,
            API_KEYS[1:],
            environment_groups_error=error,
        )
    assert neo4j_session.run(nodes_query).data() == nodes_before
    assert neo4j_session.run(rels_query).data() == rels_before


def test_sync_baseten_cleans_up_revoked_api_keys_in_one_organization(neo4j_session):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )
    _run_sync(neo4j_session, TEST_UPDATE_TAG, API_KEYS)
    cartography.intel.baseten.organization.load_organization(
        neo4j_session, {"org_id": "other-org", "name": "Other"}, TEST_UPDATE_TAG
    )
    cartography.intel.baseten.apikeys.load_apikeys(
        neo4j_session,
        [{"prefix": "abCD1234", "type": "PERSONAL", "name": "Other key"}],
        "other-org",
        TEST_UPDATE_TAG + 1,
    )

    # Act
    _run_sync(neo4j_session, TEST_UPDATE_TAG + 2, API_KEYS[1:])

    # Assert
    assert check_nodes(
        neo4j_session, "BasetenApiKey", ["id", "prefix", "name", "lastupdated"]
    ) == {
        ("other-org/abCD1234", "abCD1234", "Other key", TEST_UPDATE_TAG + 1),
        (
            f"{TEST_ORG_ID}/efGH5678",
            "efGH5678",
            "production-inference",
            TEST_UPDATE_TAG + 2,
        ),
        (f"{TEST_ORG_ID}/ijKL9012", "ijKL9012", None, TEST_UPDATE_TAG + 2),
    }
    assert check_rels(
        neo4j_session,
        "BasetenOrganization",
        "id",
        "BasetenApiKey",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        ("other-org", "other-org/abCD1234"),
        (TEST_ORG_ID, f"{TEST_ORG_ID}/efGH5678"),
        (TEST_ORG_ID, f"{TEST_ORG_ID}/ijKL9012"),
    }
    assert (
        check_rels(
            neo4j_session,
            "BasetenApiKey",
            "id",
            "BasetenUser",
            "id",
            "OWNED_BY",
            rel_direction_right=True,
        )
        == set()
    )


def test_sync_baseten_preserves_unseen_inventory_without_cleanup(neo4j_session):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )
    _run_sync(neo4j_session, TEST_UPDATE_TAG, API_KEYS)

    # Act
    _run_sync(
        neo4j_session,
        TEST_UPDATE_TAG + 1,
        API_KEYS[1:],
        models=MODELS[:1],
        enable_cleanup=False,
    )

    # Assert
    assert check_nodes(neo4j_session, "BasetenApiKey", ["prefix", "lastupdated"]) == {
        ("abCD1234", TEST_UPDATE_TAG),
        ("efGH5678", TEST_UPDATE_TAG + 1),
        ("ijKL9012", TEST_UPDATE_TAG + 1),
    }
    assert check_rels(
        neo4j_session, "BasetenApiKey", "prefix", "BasetenUser", "id", "OWNED_BY"
    ) == {("abCD1234", "user_homer01")}
    assert check_rels(
        neo4j_session, "BasetenTeam", "id", "BasetenModel", "id", "RESOURCE"
    ) == {
        ("team_default01", "model_llama01"),
        ("team_research01", "model_whisper01"),
    }


def test_sync_baseten_removes_revoked_environment_manager(neo4j_session):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )
    _run_sync(neo4j_session, TEST_UPDATE_TAG, API_KEYS)
    groups = deepcopy(ENVIRONMENT_GROUPS)
    groups[0]["manage_access"]["users"] = []

    # Act
    _run_sync(neo4j_session, TEST_UPDATE_TAG + 1, API_KEYS, environment_groups=groups)

    # Assert
    assert (
        check_rels(
            neo4j_session,
            "BasetenUser",
            "id",
            "BasetenEnvironmentGroup",
            "id",
            "CAN_MANAGE",
            rel_direction_right=True,
        )
        == set()
    )
    assert check_nodes(neo4j_session, "BasetenUser", ["id"]) == {
        ("user_homer01",),
        ("user_marge01",),
    }
    assert check_nodes(
        neo4j_session, "BasetenEnvironmentGroup", ["id", "is_restricted"]
    ) == {
        ("team_default01/production", True),
        ("team_default01/staging", False),
    }


def test_sync_baseten_defers_team_cleanup_until_children_succeed(neo4j_session):
    # Arrange
    neo4j_session.run(
        "MATCH (n) WHERE any(l IN labels(n) WHERE l STARTS WITH 'Baseten') DETACH DELETE n"
    )
    default_team = "team_default01"
    research_team = "team_research01"
    research_group = {
        "name": "experiments",
        "team_id": research_team,
        "manage_access": {"is_restricted": False, "users": []},
    }
    _run_sync(
        neo4j_session,
        TEST_UPDATE_TAG,
        API_KEYS,
        environment_groups=[*ENVIRONMENT_GROUPS, research_group],
    )
    remaining_teams = [team for team in TEAMS if team["id"] == default_team]
    team_resources = (
        ("BasetenModel", {"model_llama01"}, "model_whisper01"),
        ("BasetenSecret", {"secret_hf01"}, "secret_wandb01"),
        ("BasetenApiKey", {f"{TEST_ORG_ID}/efGH5678"}, f"{TEST_ORG_ID}/ijKL9012"),
        (
            "BasetenEnvironmentGroup",
            {"team_default01/production", "team_default01/staging"},
            "team_research01/experiments",
        ),
    )
    for label, _, removed_id in team_resources:
        assert (research_team, removed_id) in check_rels(
            neo4j_session, "BasetenTeam", "id", label, "id", "RESOURCE"
        )

    # Act and assert
    with pytest.raises(KeyError, match="team_id"):
        _run_sync(
            neo4j_session,
            TEST_UPDATE_TAG + 1,
            API_KEYS,
            teams=remaining_teams,
            environment_groups=[{}],
        )

    # Assert
    assert check_nodes(neo4j_session, "BasetenTeam", ["id", "lastupdated"]) == {
        ("team_default01", TEST_UPDATE_TAG + 1),
        ("team_research01", TEST_UPDATE_TAG),
    }

    # Act
    _run_sync(
        neo4j_session,
        TEST_UPDATE_TAG + 2,
        [key for key in API_KEYS if key["team_name"] != "Research"],
        teams=remaining_teams,
        models=[model for model in MODELS if model["team_name"] != "Research"],
        secrets_by_team={default_team: SECRETS_BY_TEAM[default_team]},
    )

    # Assert
    assert check_nodes(neo4j_session, "BasetenTeam", ["id", "lastupdated"]) == {
        ("team_default01", TEST_UPDATE_TAG + 2),
    }
    for label, retained_ids, removed_id in team_resources:
        assert (removed_id,) not in check_nodes(neo4j_session, label, ["id"])
        assert check_rels(
            neo4j_session, "BasetenTeam", "id", label, "id", "RESOURCE"
        ) == {(default_team, node_id) for node_id in retained_ids}
