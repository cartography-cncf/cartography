# Zizmor rules

Three rules turn the audits an attacker can use into findings, at the
severities the table lists. Each one skips suppressed findings, findings from
the `pedantic` and `auditor` personas, and archived repositories:

| Rule | zizmor audits |
| --- | --- |
| `github_actions_code_injection` | `template-injection`, `github-env`, and `insecure-commands` at `high` or `medium` severity |
| `github_actions_privileged_untrusted_triggers` | `dangerous-triggers` and `bot-conditions` at `high` or `medium` severity |
| `github_actions_compromised_actions` | `known-vulnerable-actions` and `impostor-commit` at any severity |

The other audits stay in the graph for queries. `unpinned-uses` is covered by
the `unpinned-github-actions` rule, which reads the GitHub module's data.
