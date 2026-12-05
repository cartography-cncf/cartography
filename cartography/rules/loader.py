"""Load trusted local Python rule files for a single rules invocation."""

import runpy
from pathlib import Path

from cartography.rules.data.rules import RULES
from cartography.rules.spec.model import Rule


def load_rule_files(paths: list[Path]) -> dict[str, Rule]:
    """Combine the built-ins and each file's RULES sequence without changing either."""
    registry = RULES.copy()
    for path in paths:
        if path.suffix != ".py" or not path.is_file():
            raise ValueError(f"{path}: expected a local .py file")
        try:
            rules = runpy.run_path(str(path)).get("RULES")
        except (Exception, SystemExit) as exc:
            raise ValueError(f"{path}: could not load rules: {exc}") from exc
        if not isinstance(rules, (list, tuple)) or not rules:
            raise ValueError(
                f"{path}: RULES must be a nonempty list or tuple of Rule objects"
            )
        for rule in rules:
            if not isinstance(rule, Rule):
                raise ValueError(
                    f"{path}: expected a Rule in RULES, got {type(rule).__name__}"
                )
            if not isinstance(rule.id, str) or not rule.id.strip():
                raise ValueError(f"{path}: expected a nonempty rule ID")
            if rule.id == "all" or rule.id in registry:
                raise ValueError(f"{path}: duplicate or reserved rule ID {rule.id!r}")
            registry[rule.id] = rule
    return registry
