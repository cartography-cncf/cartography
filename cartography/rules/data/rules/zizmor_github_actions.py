"""
Rules over the GitHub Actions weaknesses that zizmor reports.

zizmor runs dozens of audits, and most of them are hygiene: `unpinned-uses`
repeats `unpinned-github-actions`, and `artipacked` and `self-repository` fire
on most workflows. These rules surface only the audits where a finding is
something an attacker can use, and only at the severities zizmor reserves for
attacker-controlled input.
"""

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule
from cartography.rules.spec.model import RuleReference

_ACTIONABLE_SEVERITIES = ("high", "medium")
_ALL_SEVERITIES = ("high", "medium", "low", "informational")


# Findings a team suppressed with `# zizmor: ignore[...]` are accepted risk, and
# the pedantic and auditor personas report code-quality issues, not weaknesses.
# zizmor only audits the default branch of repositories that still run
# workflows, but a repository archived after its last audit keeps its findings
# until the next cleanup.
def _finding_filter(severities: tuple[str, ...]) -> str:
    severity_list = ", ".join(f"'{severity}'" for severity in severities)
    return f"""
      AND f.severity IN [{severity_list}]
      AND coalesce(f.ignored, false) = false
      AND coalesce(f.persona, 'regular') = 'regular'
      AND coalesce(repo.archived, false) = false
"""


# A clean zizmor report leaves no node, so the graph cannot say which
# repositories zizmor audited. Repositories with workflows approximate that set,
# and any repository with a finding is counted too, so the failing repositories
# are always part of the total even when the GitHub module did not sync a
# workflow for them.
_AUDITED_REPOSITORIES_COUNT = """
    MATCH (repo:GitHubRepository)
    WHERE coalesce(repo.archived, false) = false
      AND (
        EXISTS { (repo)-[:HAS_WORKFLOW]->(:GitHubWorkflow) }
        OR EXISTS { (repo)<-[:FOUND_IN]-(:ZizmorFinding) }
      )
    RETURN COUNT(repo) AS count
"""


def _zizmor_fact(
    audit_id: str,
    name: str,
    description: str,
    severities: tuple[str, ...],
) -> Fact:
    finding_filter = _finding_filter(severities)
    return Fact(
        id=f"zizmor-{audit_id}",
        name=name,
        description=description,
        cypher_query=f"""
    MATCH (repo:GitHubRepository)<-[:FOUND_IN]-(f:ZizmorFinding)
    WHERE f.audit_id = '{audit_id}'
{finding_filter}
    RETURN
        f.repository + '/' + f.file_path
            + coalesce(':' + toString(f.start_line), '') AS location,
        f.audit_id AS audit_id,
        f.severity AS severity,
        f.confidence AS confidence,
        f.description AS description,
        f.annotation AS annotation,
        f.repository AS repo,
        f.file_path AS file_path,
        f.start_line AS start_line,
        f.yaml_route AS yaml_route,
        f.snippet AS snippet,
        f.uses_reference AS uses_reference,
        head([(f)-[:AFFECTS]->(wf:GitHubWorkflow) | wf.name]) AS workflow_name,
        f.url AS docs_url,
        f.id AS finding_id,
        repo.id AS repo_id
    ORDER BY repo, file_path, start_line
    """,
        cypher_visual_query=f"""
    MATCH p=(repo:GitHubRepository)<-[:FOUND_IN]-(f:ZizmorFinding)
    WHERE f.audit_id = '{audit_id}'
{finding_filter}
    OPTIONAL MATCH p1=(f)-[:AFFECTS]->()
    RETURN *
    """,
        cypher_count_query=_AUDITED_REPOSITORIES_COUNT,
        asset_label="GitHubRepository",
        asset_id_field="repo_id",
        identity_fields=("finding_id",),
        module=Module.ZIZMOR,
        maturity=Maturity.EXPERIMENTAL,
    )


class ZizmorGitHubActionsOutput(Finding):
    location: str | None = None
    audit_id: str | None = None
    severity: str | None = None
    confidence: str | None = None
    description: str | None = None
    annotation: str | None = None
    repo: str | None = None
    file_path: str | None = None
    start_line: str | None = None
    yaml_route: str | None = None
    snippet: str | None = None
    uses_reference: str | None = None
    workflow_name: str | None = None
    docs_url: str | None = None
    finding_id: str | None = None
    repo_id: str | None = None


_GITHUB_HARDENING_REFERENCE = RuleReference(
    text="GitHub - Security hardening for GitHub Actions",
    url="https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions",
)

_FRAMEWORKS = (
    iso27001_annex_a("8.28"),
    iso27001_annex_a("8.32"),
    soc2_tsc("CC6.8"),
)


github_actions_code_injection = Rule(
    id="github_actions_code_injection",
    name="GitHub Actions Code Injection",
    description=(
        "Detects GitHub Actions workflows that let attacker-controlled input run "
        "as code. A `${{ }}` expression expanded into a `run` script, a write of "
        "untrusted data to `GITHUB_ENV` or `GITHUB_PATH`, or re-enabled workflow "
        "commands let anyone who controls a pull request title, branch name, "
        "issue body, or similar field execute commands in the workflow, with its "
        "token and secrets. Pass untrusted values through an environment "
        "variable instead of expanding them inline."
    ),
    output_model=ZizmorGitHubActionsOutput,
    tags=("supply_chain", "github", "ci_cd", "stride:elevation_of_privilege"),
    facts=(
        _zizmor_fact(
            "template-injection",
            "GitHub Actions template injection",
            "Finds `${{ }}` expressions that zizmor rates as attacker-controllable "
            "expanded into code that a workflow step runs.",
            _ACTIONABLE_SEVERITIES,
        ),
        _zizmor_fact(
            "github-env",
            "GitHub Actions environment file injection",
            "Finds workflow steps that write data an attacker can influence to "
            "`GITHUB_ENV` or `GITHUB_PATH`, which later steps load.",
            _ACTIONABLE_SEVERITIES,
        ),
        _zizmor_fact(
            "insecure-commands",
            "GitHub Actions insecure workflow commands",
            "Finds workflows that set `ACTIONS_ALLOW_UNSECURE_COMMANDS`, which "
            "lets any step output set environment variables and the `PATH`.",
            _ACTIONABLE_SEVERITIES,
        ),
    ),
    version="0.1.0",
    references=[
        RuleReference(
            text="zizmor - template-injection audit",
            url="https://docs.zizmor.sh/audits/#template-injection",
        ),
        RuleReference(
            text="zizmor - github-env audit",
            url="https://docs.zizmor.sh/audits/#github-env",
        ),
        RuleReference(
            text="zizmor - insecure-commands audit",
            url="https://docs.zizmor.sh/audits/#insecure-commands",
        ),
        RuleReference(
            text="GitHub Security Lab - Keeping your GitHub Actions and workflows secure: Untrusted input",
            url="https://securitylab.github.com/resources/github-actions-untrusted-input/",
        ),
        _GITHUB_HARDENING_REFERENCE,
    ],
    frameworks=_FRAMEWORKS,
)


github_actions_privileged_untrusted_triggers = Rule(
    id="github_actions_privileged_untrusted_triggers",
    name="GitHub Actions Privileged Workflows on Untrusted Events",
    description=(
        "Detects GitHub Actions workflows that an outsider can start on events "
        "that run with the base repository's privileges. `pull_request_target`, "
        "`workflow_run`, and `issue_comment` run in the context of the base "
        "repository, where the token can have write access and secrets are "
        "available, so a workflow that also checks out or runs code from the "
        "pull request can hand that code the repository's privileges. A spoofable bot check, such as comparing "
        "`github.actor` to `dependabot[bot]`, lets an attacker reach the same "
        "privileged path. Use `pull_request` for untrusted code, and gate "
        "privileged steps on facts an attacker cannot set."
    ),
    output_model=ZizmorGitHubActionsOutput,
    tags=("supply_chain", "github", "ci_cd", "stride:elevation_of_privilege"),
    facts=(
        _zizmor_fact(
            "dangerous-triggers",
            "GitHub Actions workflows with dangerous triggers",
            "Finds workflows that use `pull_request_target`, `workflow_run`, or "
            "`issue_comment`, which run in the base repository's context on "
            "events an outsider can start.",
            _ACTIONABLE_SEVERITIES,
        ),
        _zizmor_fact(
            "bot-conditions",
            "GitHub Actions spoofable bot conditions",
            "Finds workflow conditions that trust the event's actor to be a bot, "
            "which an attacker can satisfy.",
            _ACTIONABLE_SEVERITIES,
        ),
    ),
    version="0.1.0",
    references=[
        RuleReference(
            text="zizmor - dangerous-triggers audit",
            url="https://docs.zizmor.sh/audits/#dangerous-triggers",
        ),
        RuleReference(
            text="zizmor - bot-conditions audit",
            url="https://docs.zizmor.sh/audits/#bot-conditions",
        ),
        RuleReference(
            text="GitHub Security Lab - Keeping your GitHub Actions and workflows secure: Preventing pwn requests",
            url="https://securitylab.github.com/resources/github-actions-preventing-pwn-requests/",
        ),
        _GITHUB_HARDENING_REFERENCE,
    ],
    frameworks=_FRAMEWORKS,
)


github_actions_compromised_actions = Rule(
    id="github_actions_compromised_actions",
    name="GitHub Actions Using Vulnerable or Impostor Actions",
    description=(
        "Detects GitHub Actions workflows that call an action version with a "
        "published security advisory, or that pin an action to a commit that "
        "no branch or tag of the action's repository contains. GitHub serves a "
        "commit pushed to any fork through the parent repository, so a SHA pin "
        "that looks safe can run an attacker's code. A commit orphaned by a "
        "rewritten branch is reported the same way. Upgrade past the advisory, "
        "and pin to a commit on the action repository's own branches or tags."
    ),
    output_model=ZizmorGitHubActionsOutput,
    tags=("supply_chain", "github", "ci_cd", "stride:tampering"),
    facts=(
        _zizmor_fact(
            "known-vulnerable-actions",
            "GitHub Actions with known vulnerabilities",
            "Finds workflow steps that call an action version covered by a "
            "GitHub security advisory.",
            _ALL_SEVERITIES,
        ),
        _zizmor_fact(
            "impostor-commit",
            "GitHub Actions pinned to impostor commits",
            "Finds actions pinned to a commit that is not reachable from any "
            "branch or tag of the action's own repository.",
            _ALL_SEVERITIES,
        ),
    ),
    version="0.1.0",
    references=[
        RuleReference(
            text="zizmor - known-vulnerable-actions audit",
            url="https://docs.zizmor.sh/audits/#known-vulnerable-actions",
        ),
        RuleReference(
            text="zizmor - impostor-commit audit",
            url="https://docs.zizmor.sh/audits/#impostor-commit",
        ),
        _GITHUB_HARDENING_REFERENCE,
    ],
    frameworks=_FRAMEWORKS,
)
