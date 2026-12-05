import json
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from cartography.rules.cli import app
from cartography.rules.data.rules import RULES

runner = CliRunner()
RULE_FILE_SOURCE = """
from dataclasses import replace
from cartography.rules.data.rules import RULES as builtins
from cartography.rules.spec.model import Framework

base = builtins["mfa-missing"]
fact = replace(base.facts[0], id="org_fact")
framework = Framework(name="Org Controls", short_name="org", requirement="1")
rule = replace(base, id="org_check", name="Org Check", facts=(fact,), frameworks=(framework,))
"""


def test_rules_files_are_loaded_fresh_and_only_for_one_invocation(tmp_path):
    # Arrange
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text(RULE_FILE_SOURCE + "RULES = [rule]")
    second.write_text(
        RULE_FILE_SOURCE
        + "scoped = replace(framework, scope='aws')\n"
        + "RULES = (replace(rule, id='team_check', frameworks=(scoped,)),)"
    )
    options = ["--rules-file", str(first), "--rules-file", str(second)]

    # Act
    listed = runner.invoke(app, [*options, "list", "--framework", "org"])
    frameworks = runner.invoke(app, [*options, "frameworks"])
    first.write_text(RULE_FILE_SOURCE + "RULES = [replace(rule, id='new_check')]")
    revised = runner.invoke(app, [*options, "list", "--framework", "org"])
    default = runner.invoke(app, ["list", "new_check"])

    # Assert
    assert listed.exit_code == frameworks.exit_code == revised.exit_code == 0
    assert "org_check" in listed.output and "team_check" in listed.output
    assert "Name: Org Controls" in frameworks.output and "Rules: 2" in frameworks.output
    assert "new_check" in revised.output and "org_check" not in revised.output
    assert default.exit_code == 1
    assert "Unknown rule" in default.output
    assert RULES.keys().isdisjoint({"org_check", "team_check", "new_check"})


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (None, "expected a local .py file"),
        ("raise RuntimeError('broken import')", "broken import"),
        ("raise SystemExit(0)", "could not load rules"),
        ("pass", "nonempty list or tuple"),
        ("RULES = {}", "nonempty list or tuple"),
        ("RULES = [False]", "expected a Rule"),
        ("RULES = [replace(rule, id='')]", "nonempty rule ID"),
        ("RULES = [replace(rule, id='all')]", "reserved rule ID"),
        ("RULES = [base]", "mfa-missing"),
        ("RULES = [rule, rule]", "org_check"),
    ],
)
def test_invalid_rules_file_fails_before_connecting(
    tmp_path, source, message, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COLUMNS", "240")
    path = tmp_path / "invalid.py"
    if source is not None:
        path.write_text(RULE_FILE_SOURCE + source)

    # Act
    with patch("cartography.rules.runners.GraphDatabase.driver") as driver:
        result = runner.invoke(app, ["--rules-file", path.name, "run", "all"])

    # Assert
    assert result.exit_code == 2
    assert "invalid.py" in result.output
    assert message in result.output
    driver.assert_not_called()


def test_collision_between_files_reports_second_file(tmp_path):
    # Arrange
    paths = [tmp_path / "first.py", tmp_path / "second.py"]
    for path in paths:
        path.write_text(RULE_FILE_SOURCE + "RULES = [rule]")

    # Act
    result = runner.invoke(
        app, ["--rules-file", str(paths[0]), "--rules-file", str(paths[1]), "list"]
    )

    # Assert
    assert result.exit_code == 2
    assert "second.py" in result.output and "org_check" in result.output
    assert "org_check" not in RULES


def test_external_fact_execution_and_filtered_json_output(tmp_path):
    # Arrange
    path = tmp_path / "controls.py"
    path.write_text(RULE_FILE_SOURCE + "RULES = [rule]")
    options = ["--rules-file", str(path), "run"]

    # Act
    with patch("cartography.rules.runners.GraphDatabase.driver") as driver:
        driver.return_value.session.return_value.__enter__.return_value.execute_read.return_value = (
            []
        )
        text = runner.invoke(app, [*options, "org_check", "org_fact"])
        filtered = runner.invoke(
            app, [*options, "all", "--framework", "org", "--output", "json"]
        )

    # Assert
    assert text.exit_code == filtered.exit_code == 0
    assert "EXECUTION SUMMARY - Org Check" in text.output
    (result,) = json.loads(filtered.output)
    assert result["rule_id"] == "org_check"
    assert [fact["fact_id"] for fact in result["facts"]] == ["org_fact"]


def test_scheduled_run_all_rediscovers_folder(tmp_path):
    # Arrange
    args = ["--rules-folder", str(tmp_path), "run", "all"]
    (tmp_path / "README.md").write_text("Notes")
    subdir = tmp_path / "nested"
    subdir.mkdir()
    (subdir / "ignored.py").write_text("raise AssertionError()")
    first = tmp_path / "a.py"
    second = tmp_path / "b.py"

    # Act
    with patch("cartography.rules.cli.run_rules", return_value=0) as run:
        empty = runner.invoke(app, args)
        second.write_text(RULE_FILE_SOURCE + "RULES = [replace(rule, id='team_check')]")
        first.write_text(RULE_FILE_SOURCE + "RULES = [rule]")
        added = runner.invoke(app, args)
        first.unlink()
        removed = runner.invoke(app, args)

    # Assert
    assert empty.exit_code == added.exit_code == removed.exit_code == 0
    assert [call.args[0] for call in run.call_args_list] == [
        list(RULES),
        [*RULES, "org_check", "team_check"],
        [*RULES, "team_check"],
    ]


def test_folder_rule_collides_with_explicit_file(tmp_path):
    # Arrange
    folder = tmp_path / "rules"
    folder.mkdir()
    explicit = tmp_path / "single.py"
    explicit.write_text(RULE_FILE_SOURCE + "RULES = [rule]")
    (folder / "duplicate.py").write_text(explicit.read_text())

    # Act
    result = runner.invoke(
        app, ["--rules-file", str(explicit), "--rules-folder", str(folder), "list"]
    )

    # Assert
    assert result.exit_code == 2
    assert "duplicate.py" in result.output and "org_check" in result.output


def test_missing_rules_folder_fails_before_running(tmp_path):
    # Arrange
    missing = tmp_path / "missing"

    # Act
    with patch("cartography.rules.cli.run_rules") as run:
        result = runner.invoke(app, ["--rules-folder", str(missing), "run", "all"])

    # Assert
    assert result.exit_code == 2
    run.assert_not_called()
