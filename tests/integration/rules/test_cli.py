import json
from textwrap import dedent

from typer.testing import CliRunner

from cartography.rules.cli import app


def test_rules_cli_runs_against_no_auth_neo4j_without_stdin(neo4j_url, monkeypatch):
    monkeypatch.delenv("NEO4J_PASSWORD", raising=False)

    result = CliRunner().invoke(
        app,
        ["run", "object_storage_public", "--uri", neo4j_url],
        input=None,
    )

    assert result.exit_code == 0, result.output
    assert "Neo4j password" not in result.output
    assert "Rule execution completed" in result.output


def test_rules_cli_runs_local_finding_model(
    neo4j_url, neo4j_session, tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.delenv("NEO4J_PASSWORD", raising=False)
    neo4j_session.run("CREATE (:LocalRuleAsset {id: 'runtime-test'})").consume()
    path = tmp_path / "asset_rule.py"
    path.write_text(
        dedent(
            """\
        from dataclasses import replace
        from cartography.rules.data.rules import RULES as builtins
        from cartography.rules.spec.model import Finding

        class AssetFinding(Finding):
            asset_id: str

        base = builtins["mfa-missing"]
        match = "MATCH (n:LocalRuleAsset {id: 'runtime-test'})"
        fact = replace(
            base.facts[0], id="local_asset_fact", asset_label="LocalRuleAsset",
            identity_fields=("asset_id",), asset_id_field="asset_id",
            cypher_query=match + " RETURN n.id AS asset_id",
            cypher_count_query=match + " RETURN count(n) AS count",
            cypher_visual_query=match + " RETURN n",
        )
        RULES = [replace(base, id="local_assets", facts=(fact,), output_model=AssetFinding)]
        """
        )
    )

    # Act
    result = CliRunner().invoke(
        app,
        [
            "--rules-folder",
            str(tmp_path),
            "run",
            "local_assets",
            "--uri",
            neo4j_url,
            "--output",
            "json",
        ],
    )

    # Assert
    assert result.exit_code == 0, result.output
    (rule,) = json.loads(result.output)
    (fact,) = rule["facts"]
    assert rule["rule_id"] == "local_assets"
    assert fact["total_assets"] == fact["failing"] == 1
    assert fact["findings"][0]["asset_id"] == "runtime-test"
