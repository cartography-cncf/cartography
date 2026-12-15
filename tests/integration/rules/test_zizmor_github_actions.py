import json

import pytest

from cartography.client.core.tx import load
from cartography.intel.zizmor import load_zizmor_findings
from cartography.intel.zizmor.transform import transform_zizmor_report
from cartography.models.github.repos import GitHubRepositorySchema
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_code_injection,
)
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_compromised_actions,
)
from cartography.rules.data.rules.zizmor_github_actions import (
    github_actions_privileged_untrusted_triggers,
)

UPDATE_TAG = 1
REPO_URL = "https://github.com/simpsoncorp/sample_repo"
REPO_CONTEXT = {
    "owner": "simpsoncorp",
    "repo": "sample_repo",
    "repositoryName": "simpsoncorp/sample_repo",
    "repositoryUrl": REPO_URL,
    "branch": "main",
}
RULES = (
    github_actions_code_injection,
    github_actions_privileged_untrusted_triggers,
    github_actions_compromised_actions,
)


def _variant(row, audit_id, **overrides):
    return {
        **row,
        "id": f"{row['id']}-{audit_id}-{sorted(overrides.items())}",
        "audit_id": audit_id,
        **overrides,
    }


def _load(neo4j_session, archived):
    neo4j_session.run(
        "MATCH (n) WHERE n:GitHubRepository OR n:GitHubWorkflow OR n:ZizmorFinding "
        "DETACH DELETE n",
    )
    load(
        neo4j_session,
        GitHubRepositorySchema(),
        [
            {
                "id": REPO_URL,
                "fullname": "simpsoncorp/sample_repo",
                "defaultbranch": "main",
                "archived": archived,
            }
        ],
        lastupdated=UPDATE_TAG,
    )
    neo4j_session.run(
        """
        MATCH (repo:GitHubRepository {id: $repo_url})
        MERGE (ci:GitHubWorkflow {id: 1})
        SET ci.name = 'CI', ci.path = '.github/workflows/ci.yml',
            ci.repo_url = $repo_url
        MERGE (repo)-[:HAS_WORKFLOW]->(ci)
        MERGE (deploy:GitHubWorkflow {id: 2})
        SET deploy.name = 'Deploy', deploy.path = '.github/workflows/deploy.yml',
            deploy.repo_url = $repo_url
        MERGE (repo)-[:HAS_WORKFLOW]->(deploy)
        """,
        repo_url=REPO_URL,
    )

    with open("tests/data/zizmor/zizmor_report.json") as report:
        rows = transform_zizmor_report(json.load(report), REPO_CONTEXT).rows
    template_injection = next(
        row for row in rows if row["audit_id"] == "template-injection"
    )
    rows += [
        _variant(template_injection, "template-injection", severity="low"),
        _variant(template_injection, "dangerous-triggers", ignored=True),
        _variant(template_injection, "dangerous-triggers", persona="pedantic"),
    ]
    load_zizmor_findings(neo4j_session, rows, UPDATE_TAG)


def _findings(neo4j_session):
    return {
        rule.id: {
            (row["audit_id"], row["severity"], row["workflow_name"])
            for fact in rule.facts
            for row in neo4j_session.run(fact.cypher_query).data()
        }
        for rule in RULES
    }


@pytest.mark.parametrize(
    "archived, failing",
    [
        pytest.param(
            False,
            {
                github_actions_code_injection.id: {
                    ("template-injection", "high", "CI"),
                },
                github_actions_privileged_untrusted_triggers.id: set(),
                github_actions_compromised_actions.id: {
                    ("impostor-commit", "high", "Deploy"),
                },
            },
            id="active_repository",
        ),
        pytest.param(
            True,
            {rule.id: set() for rule in RULES},
            id="archived_repository",
        ),
    ],
)
def test_zizmor_rules_report_actionable_findings(neo4j_session, archived, failing):
    # Arrange
    _load(neo4j_session, archived)

    # Act
    findings = _findings(neo4j_session)
    visual_failing_rules = {
        rule.id
        for rule in RULES
        for fact in rule.facts
        if neo4j_session.run(fact.cypher_visual_query).data()
    }
    evaluated = {
        rule.id: neo4j_session.run(rule.facts[0].cypher_count_query).single()["count"]
        for rule in RULES
    }

    # Assert
    assert findings == failing
    assert visual_failing_rules == {
        rule_id for rule_id, rows in failing.items() if rows
    }
    assert evaluated == {rule.id: 0 if archived else 1 for rule in RULES}
