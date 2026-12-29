"""Fail when a rule changes what it finds but keeps its version.

Consumers store findings between runs, so they need to tell a changed rule from a
changed environment. The rule's version is the only signal they get, and a reviewer
can't reliably spot a missing bump: a query can change through a shared constant in
another file.

CI runs ``python -m tests.check_rule_versions HEAD^1`` on the pull request's merge
commit, whose first parent is the base branch. Locally, pass ``origin/master``.
"""

import json
import os
import subprocess
import sys
import tempfile
from typing import Any

# Runs against both revisions, so it can only read fields that the older one has.
_SNAPSHOT = """
import json
from cartography.rules.data.rules import RULES

def lines(query):
    # Reindenting isn't a change, but spacing inside a string literal is.
    return [line.strip() for line in query.splitlines() if line.strip()]

print(json.dumps({
    rule.id: {
        "version": rule.version,
        "previous_ids": list(getattr(rule, "previous_ids", ())),
        "facts": {
            fact.id: [
                lines(fact.cypher_query),
                lines(fact.cypher_count_query),
                list(fact.identity_fields),
                fact.asset_label,
                fact.asset_id_field,
            ]
            for fact in rule.facts
        },
    }
    for rule in RULES.values()
}))
"""


def _version(rule: dict[str, Any]) -> tuple[int, ...]:
    return tuple(int(part) for part in rule["version"].split("."))


def find_problems(base: dict[str, Any], head: dict[str, Any]) -> list[str]:
    renamed_to = {old: new for new in head for old in head[new]["previous_ids"]}
    problems = []
    for base_id, before in sorted(base.items()):
        head_id = base_id if base_id in head else renamed_to.get(base_id)
        if head_id is None:
            continue
        after = head[head_id]
        changed = sorted(
            fact_id
            for fact_id in before["facts"].keys() | after["facts"].keys()
            if before["facts"].get(fact_id) != after["facts"].get(fact_id)
        )
        if changed and _version(after) <= _version(before):
            problems.append(
                f"{head_id} changed ({', '.join(changed)}) but its version is still "
                f"{after['version']}. Raise it above {before['version']}.",
            )
        lost = set(before["previous_ids"]) - set(after["previous_ids"])
        if lost:
            problems.append(
                f"{head_id} no longer lists {', '.join(sorted(lost))} in previous_ids.",
            )
    return problems


def _snapshot(root: str) -> dict[str, Any]:
    output = subprocess.check_output(
        [sys.executable, "-c", _SNAPSHOT],
        cwd=root,
        env={**os.environ, "PYTHONPATH": root},
    )
    return json.loads(output)


def main(base_ref: str) -> int:
    with tempfile.TemporaryDirectory() as root:
        archive = subprocess.check_output(["git", "archive", base_ref, "cartography"])
        subprocess.run(["tar", "-x", "-C", root], input=archive, check=True)
        base = _snapshot(root)
    head = _snapshot(os.getcwd())
    problems = find_problems(base, head)
    for problem in problems:
        print(problem)
    known = head.keys() | {
        old for rule in head.values() for old in rule["previous_ids"]
    }
    for rule_id in sorted(base.keys() - known):
        print(
            f"Note: {rule_id} is gone. If it was renamed, add this ID to the new "
            "rule's previous_ids.",
        )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
