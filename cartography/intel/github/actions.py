"""
GitHub Actions intel module for syncing Workflows, Secrets, Variables, and Environments.

Supports three levels:
- Organization-level: secrets/variables shared across repos
- Repository-level: secrets/variables specific to a repo
- Environment-level: secrets/variables specific to a deployment environment
"""

import logging
from typing import Any
from urllib.parse import quote

import neo4j
import requests

from cartography.client.core.tx import load
from cartography.client.core.tx import read_list_of_values_tx
from cartography.graph.job import GraphJob
from cartography.intel.github.util import _get_rest_api_base_url
from cartography.intel.github.util import fetch_all_rest_api_pages
from cartography.intel.github.util import fetch_all_rest_api_pages_or_none
from cartography.intel.github.util import get_file_content
from cartography.intel.github.util import github_org_url
from cartography.intel.github.util import is_github_dotcom_api_url
from cartography.intel.github.util import UNAVAILABLE_STATUSES
from cartography.intel.github.workflow_parser import deduplicate_actions
from cartography.intel.github.workflow_parser import parse_workflow_yaml
from cartography.intel.github.workflow_parser import ParsedWorkflow
from cartography.models.github.action import GitHubActionSchema
from cartography.models.github.actions_secret import GitHubEnvActionsSecretSchema
from cartography.models.github.actions_secret import GitHubOrgActionsSecretSchema
from cartography.models.github.actions_secret import GitHubRepoActionsSecretSchema
from cartography.models.github.actions_variable import GitHubEnvActionsVariableSchema
from cartography.models.github.actions_variable import GitHubOrgActionsVariableSchema
from cartography.models.github.actions_variable import GitHubRepoActionsVariableSchema
from cartography.models.github.environment import GitHubEnvironmentSchema
from cartography.models.github.workflow import GitHubWorkflowSchema
from cartography.util import run_analysis_job
from cartography.util import timeit

logger = logging.getLogger(__name__)


# =============================================================================
# Fetch Functions
# =============================================================================


@timeit
def get_org_secrets(
    token: str,
    api_url: str,
    organization: str,
) -> list[dict[str, Any]]:
    """
    Fetch organization-level Actions secrets.
    GET /orgs/{org}/actions/secrets
    """
    base_url = _get_rest_api_base_url(api_url)
    endpoint = f"/orgs/{organization}/actions/secrets"
    return fetch_all_rest_api_pages(token, base_url, endpoint, "secrets")


@timeit
def get_org_variables(
    token: str,
    api_url: str,
    organization: str,
) -> list[dict[str, Any]]:
    """
    Fetch organization-level Actions variables.
    GET /orgs/{org}/actions/variables
    """
    base_url = _get_rest_api_base_url(api_url)
    endpoint = f"/orgs/{organization}/actions/variables"
    return fetch_all_rest_api_pages(token, base_url, endpoint, "variables")


def _get_repo_listing(
    token: str,
    api_url: str,
    endpoint: str,
    result_key: str,
    description: str,
    unavailable: tuple[int, ...] = (),
) -> list[dict[str, Any]] | None:
    """
    Fetch a per-repo Actions listing, or None when it is unknown.

    One repo's endpoint can answer 5xx on every request while the rest of the
    org reads fine. Once the retries in `fetch_all_rest_api_pages` run out, the
    listing is unknown rather than empty: the caller skips the repo and keeps
    cleanup from reaping what an earlier sync loaded for it.
    """
    try:
        return fetch_all_rest_api_pages_or_none(
            token,
            _get_rest_api_base_url(api_url),
            endpoint,
            result_key,
            description,
            unavailable=unavailable,
        )
    except requests.exceptions.HTTPError as err:
        status = err.response.status_code if err.response is not None else None
        if status is None or status < 500:
            raise
        logger.warning(
            "Skipping GitHub %s (%s): HTTP %s after retries.",
            description,
            endpoint,
            status,
        )
        return None


@timeit
def get_repo_workflows(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch repository workflows, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/actions/workflows
    """
    endpoint = f"/repos/{organization}/{repo_name}/actions/workflows"
    return _get_repo_listing(
        token, api_url, endpoint, "workflows", "repository Actions workflows"
    )


@timeit
def get_repo_environments(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch repository deployment environments, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/environments
    """
    endpoint = f"/repos/{organization}/{repo_name}/environments"
    return _get_repo_listing(
        token, api_url, endpoint, "environments", "repository environments"
    )


@timeit
def get_repo_secrets(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch repository-level Actions secrets, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/actions/secrets
    """
    endpoint = f"/repos/{organization}/{repo_name}/actions/secrets"
    # GHES answers 500, not 404, when Actions is not enabled on the appliance,
    # which is its default. Retrying would only stall every repo in the org.
    unavailable = (
        () if is_github_dotcom_api_url(api_url) else (*UNAVAILABLE_STATUSES, 500)
    )
    return _get_repo_listing(
        token,
        api_url,
        endpoint,
        "secrets",
        "repository Actions secrets",
        unavailable=unavailable,
    )


@timeit
def get_repo_variables(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch repository-level Actions variables, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/actions/variables
    """
    endpoint = f"/repos/{organization}/{repo_name}/actions/variables"
    return _get_repo_listing(
        token, api_url, endpoint, "variables", "repository Actions variables"
    )


@timeit
def get_env_secrets(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
    env_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch environment-level Actions secrets, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/environments/{environment_name}/secrets
    """
    # Environment names may contain special characters, so URL-encode them
    encoded_env = quote(env_name, safe="")
    endpoint = f"/repos/{organization}/{repo_name}/environments/{encoded_env}/secrets"
    return _get_repo_listing(
        token, api_url, endpoint, "secrets", "environment Actions secrets"
    )


@timeit
def get_env_variables(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
    env_name: str,
) -> list[dict[str, Any]] | None:
    """
    Fetch environment-level Actions variables, or None when the listing is unknown.
    GET /repos/{owner}/{repo}/environments/{environment_name}/variables
    """
    # Environment names may contain special characters, so URL-encode them
    encoded_env = quote(env_name, safe="")
    endpoint = f"/repos/{organization}/{repo_name}/environments/{encoded_env}/variables"
    return _get_repo_listing(
        token, api_url, endpoint, "variables", "environment Actions variables"
    )


# =============================================================================
# Transform Functions
# =============================================================================


def transform_org_secrets(
    secrets: list[dict[str, Any]],
    org_url: str,
) -> list[dict[str, Any]]:
    """
    Transform organization-level secrets, adding computed fields.
    """
    result = []
    for secret in secrets:
        result.append(
            {
                **secret,
                "id": f"{org_url}/actions/secrets/{secret['name']}",
                "level": "organization",
                "org_url": org_url,
            }
        )
    return result


def transform_org_variables(
    variables: list[dict[str, Any]],
    org_url: str,
) -> list[dict[str, Any]]:
    """
    Transform organization-level variables, adding computed fields.
    """
    result = []
    for var in variables:
        result.append(
            {
                **var,
                "id": f"{org_url}/actions/variables/{var['name']}",
                "level": "organization",
                "org_url": org_url,
            }
        )
    return result


def transform_workflows(
    workflows: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
) -> list[dict[str, Any]]:
    """
    Transform workflows, adding computed fields.
    """
    repo_url = f"{org_url}/{repo_name}"
    result = []
    for wf in workflows:
        result.append(
            {
                **wf,
                "repo_url": repo_url,
            }
        )
    return result


def transform_environments(
    environments: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
) -> list[dict[str, Any]]:
    """
    Transform environments, adding computed fields.
    """
    repo_url = f"{org_url}/{repo_name}"
    result = []
    for env in environments:
        result.append(
            {
                **env,
                "repo_url": repo_url,
            }
        )
    return result


def transform_repo_secrets(
    secrets: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
) -> list[dict[str, Any]]:
    """
    Transform repository-level secrets, adding computed fields.
    """
    repo_url = f"{org_url}/{repo_name}"
    result = []
    for secret in secrets:
        result.append(
            {
                **secret,
                "id": f"{repo_url}/actions/secrets/{secret['name']}",
                "level": "repository",
                "repo_url": repo_url,
                # repo-level secrets don't have visibility
                "visibility": None,
            }
        )
    return result


def transform_repo_variables(
    variables: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
) -> list[dict[str, Any]]:
    """
    Transform repository-level variables, adding computed fields.
    """
    repo_url = f"{org_url}/{repo_name}"
    result = []
    for var in variables:
        result.append(
            {
                **var,
                "id": f"{repo_url}/actions/variables/{var['name']}",
                "level": "repository",
                "repo_url": repo_url,
                # repo-level variables don't have visibility
                "visibility": None,
            }
        )
    return result


def transform_env_secrets(
    secrets: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
    env_name: str,
    env_id: int,
) -> list[dict[str, Any]]:
    """
    Transform environment-level secrets, adding computed fields.
    """
    result = []
    for secret in secrets:
        result.append(
            {
                **secret,
                "id": f"{org_url}/{repo_name}/environments/{env_name}/secrets/{secret['name']}",
                "level": "environment",
                "env_id": env_id,
                # env-level secrets don't have visibility
                "visibility": None,
            }
        )
    return result


def transform_env_variables(
    variables: list[dict[str, Any]],
    org_url: str,
    repo_name: str,
    env_name: str,
    env_id: int,
) -> list[dict[str, Any]]:
    """
    Transform environment-level variables, adding computed fields.
    """
    result = []
    for var in variables:
        result.append(
            {
                **var,
                "id": f"{org_url}/{repo_name}/environments/{env_name}/variables/{var['name']}",
                "level": "environment",
                "env_id": env_id,
                # env-level variables don't have visibility
                "visibility": None,
            }
        )
    return result


# =============================================================================
# Workflow Content Fetching and Parsing
# =============================================================================


@timeit
def get_workflow_content(
    token: str,
    api_url: str,
    organization: str,
    repo_name: str,
    workflow_path: str,
) -> str | None:
    """
    Fetch the content of a workflow file from GitHub.

    :param token: The GitHub API token
    :param api_url: The GitHub API URL
    :param organization: The organization name
    :param repo_name: The repository name
    :param workflow_path: The path to the workflow file (e.g., .github/workflows/ci.yml)
    :return: The workflow file content, or None if fetching fails
    """
    base_url = _get_rest_api_base_url(api_url)
    return get_file_content(
        token, organization, repo_name, workflow_path, base_url=base_url
    )


def enrich_workflow_with_parsed_content(
    workflow: dict[str, Any],
    parsed: ParsedWorkflow | None,
    org_url: str,
    repo_name: str,
) -> dict[str, Any]:
    """
    Enrich a workflow dict with parsed content from the YAML file.

    :param workflow: The workflow dict from transform_workflows
    :param parsed: The parsed workflow content, or None if parsing failed
    :param org_url: The organization URL, as GitHub reports it.
    :param repo_name: The repository name
    :return: Enriched workflow dict with parsed fields
    """
    if parsed is None:
        return {
            **workflow,
            "trigger_events": None,
            "permissions_actions": None,
            "permissions_contents": None,
            "permissions_packages": None,
            "permissions_pull_requests": None,
            "permissions_issues": None,
            "permissions_deployments": None,
            "permissions_statuses": None,
            "permissions_checks": None,
            "permissions_id_token": None,
            "permissions_security_events": None,
            "env_vars": None,
            "job_count": None,
            "has_reusable_workflow_calls": None,
            "secret_ids": [],
        }

    # Build secret IDs for both org-level and repo-level secrets
    # The relationship will only be created if the secret exists
    secret_ids = []
    for secret_name in parsed.secret_refs:
        # Add repo-level secret ID
        secret_ids.append(f"{org_url}/{repo_name}/actions/secrets/{secret_name}")
        # Add org-level secret ID
        secret_ids.append(f"{org_url}/actions/secrets/{secret_name}")

    return {
        **workflow,
        "trigger_events": parsed.trigger_events if parsed.trigger_events else None,
        "permissions_actions": parsed.permissions.get("actions"),
        "permissions_contents": parsed.permissions.get("contents"),
        "permissions_packages": parsed.permissions.get("packages"),
        "permissions_pull_requests": parsed.permissions.get("pull_requests"),
        "permissions_issues": parsed.permissions.get("issues"),
        "permissions_deployments": parsed.permissions.get("deployments"),
        "permissions_statuses": parsed.permissions.get("statuses"),
        "permissions_checks": parsed.permissions.get("checks"),
        "permissions_id_token": parsed.permissions.get("id_token"),
        "permissions_security_events": parsed.permissions.get("security_events"),
        "env_vars": list(parsed.env_vars) if parsed.env_vars else None,
        "job_count": parsed.job_count,
        "has_reusable_workflow_calls": len(parsed.reusable_workflow_calls) > 0,
        "secret_ids": secret_ids,
    }


def transform_actions(
    parsed: ParsedWorkflow,
    workflow_id: int,
    organization: str,
    repo_name: str,
) -> list[dict[str, Any]]:
    """
    Transform parsed actions into data dicts for loading.

    :param parsed: The parsed workflow content
    :param workflow_id: The workflow ID (for relationship)
    :param organization: The organization name
    :param repo_name: The repository name
    :return: List of action data dicts
    """
    actions = deduplicate_actions(parsed.actions)
    result = []

    for action in actions:
        # Local actions (e.g., ./.github/actions/build) are repo-specific,
        # so include repo_name to avoid cross-repo ID collisions.
        if action.is_local:
            action_id = f"{organization}/{repo_name}:{action.raw_uses}"
        else:
            action_id = f"{organization}:{action.raw_uses}"

        result.append(
            {
                "id": action_id,
                "owner": action.owner or None,
                "name": action.name,
                "version": action.version or None,
                "is_pinned": action.is_pinned,
                "is_local": action.is_local,
                "full_name": action.full_name,
                "workflow_id": workflow_id,
            }
        )

    return result


# =============================================================================
# Load Functions
# =============================================================================


@timeit
def load_org_secrets(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubOrgActionsSecretSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_org_variables(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubOrgActionsVariableSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_workflows(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubWorkflowSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_environments(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubEnvironmentSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_repo_secrets(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubRepoActionsSecretSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_repo_variables(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubRepoActionsVariableSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_env_secrets(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubEnvActionsSecretSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_env_variables(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubEnvActionsVariableSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


@timeit
def load_actions(
    neo4j_session: neo4j.Session,
    data: list[dict[str, Any]],
    update_tag: int,
    org_url: str,
) -> None:
    load(
        neo4j_session,
        GitHubActionSchema(),
        data,
        lastupdated=update_tag,
        org_url=org_url,
    )


# =============================================================================
# Cleanup Functions
# =============================================================================


@timeit
def cleanup_org_level(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
    secrets_complete: bool = True,
    *,
    workflows_complete: bool = True,
    environments_complete: bool = True,
    variables_complete: bool = True,
) -> None:
    """
    Clean up stale GitHub Actions nodes scoped to the organization.
    Requires org_url in common_job_parameters.

    All GitHub Actions resources (workflows, environments, secrets, variables, actions)
    use org as their sub_resource, so they are all cleaned up here. This ensures
    resources are properly cleaned up even when their parent repo/environment is deleted.

    Each node kind's cleanup covers the whole org, so when a repo's listing of
    that kind was unknown, nothing was loaded for the repo and cleaning up would
    delete nodes that still exist. The matching `*_complete` flag skips that
    kind's cleanup for this run.
    """
    if workflows_complete:
        GraphJob.from_node_schema(GitHubWorkflowSchema(), common_job_parameters).run(
            neo4j_session,
        )
        # Actions come from workflow content, so they are known only when
        # every repo's workflows are.
        GraphJob.from_node_schema(GitHubActionSchema(), common_job_parameters).run(
            neo4j_session,
        )
    if environments_complete:
        GraphJob.from_node_schema(GitHubEnvironmentSchema(), common_job_parameters).run(
            neo4j_session,
        )
    # Every variable schema shares the GitHubActionsVariable label and the org
    # as sub_resource, so any of these jobs reaps all variables. The same holds
    # for secrets below.
    if variables_complete:
        for variable_schema in (
            GitHubOrgActionsVariableSchema(),
            GitHubEnvActionsVariableSchema(),
            GitHubRepoActionsVariableSchema(),
        ):
            GraphJob.from_node_schema(variable_schema, common_job_parameters).run(
                neo4j_session,
            )
    if not secrets_complete:
        return
    for secret_schema in (
        GitHubOrgActionsSecretSchema(),
        GitHubEnvActionsSecretSchema(),
        GitHubRepoActionsSecretSchema(),
    ):
        GraphJob.from_node_schema(secret_schema, common_job_parameters).run(
            neo4j_session,
        )


# =============================================================================
# Helper Functions
# =============================================================================


def _get_repos_from_graph(neo4j_session: neo4j.Session, org_url: str) -> list[str]:
    """
    Get repository names for an organization from the graph.
    """
    query = """
    MATCH (org:GitHubOrganization {id: $org_url})<-[:OWNER]-(repo:GitHubRepository)
    RETURN repo.name
    ORDER BY repo.name
    """
    result: list[str] = neo4j_session.execute_read(
        read_list_of_values_tx,
        query,
        org_url=org_url,
    )
    return result


# =============================================================================
# Main Sync Function
# =============================================================================


@timeit
def sync(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
    github_api_key: str,
    github_url: str,
    organization: str,
    *,
    org_url: str | None = None,
) -> list[dict[str, Any]]:
    """
    Sync GitHub Actions data (workflows, secrets, variables, environments) for an organization.

    Sync order:
    1. Organization-level secrets and variables
    2. For each repo: workflows, environments, repo secrets/variables
    3. For each environment: env secrets/variables
    4. Cleanup stale nodes

    :return: List of all transformed workflows (with repo_url and path) for supply chain sync.
    """
    org_url = org_url or github_org_url(github_url, organization)
    update_tag = common_job_parameters["UPDATE_TAG"]
    all_workflows: list[dict[str, Any]] = []

    # 1. Sync organization-level secrets and variables
    logger.info(f"Syncing GitHub Actions for organization: {organization}")

    org_secrets = get_org_secrets(github_api_key, github_url, organization)
    if org_secrets:
        transformed_org_secrets = transform_org_secrets(org_secrets, org_url)
        load_org_secrets(neo4j_session, transformed_org_secrets, update_tag, org_url)

    org_variables = get_org_variables(github_api_key, github_url, organization)
    if org_variables:
        transformed_org_variables = transform_org_variables(org_variables, org_url)
        load_org_variables(
            neo4j_session, transformed_org_variables, update_tag, org_url
        )

    # 2. Get repos from graph and sync repo-level resources
    repo_names = _get_repos_from_graph(neo4j_session, org_url)
    logger.info(f"Syncing GitHub Actions for {len(repo_names)} repositories")

    workflows_complete = True
    environments_complete = True
    secrets_complete = True
    variables_complete = True
    for repo_name in repo_names:
        # Sync workflows
        workflows = get_repo_workflows(
            github_api_key, github_url, organization, repo_name
        )
        if workflows is None:
            workflows_complete = False
        elif workflows:
            transformed_workflows = transform_workflows(workflows, org_url, repo_name)

            # Fetch and parse workflow content for each workflow
            repo_actions: list[dict[str, Any]] = []
            enriched_workflows = []

            for wf in transformed_workflows:
                workflow_path = wf.get("path")
                workflow_id = wf.get("id")

                # Fetch workflow YAML content
                content = None
                if workflow_path:
                    content = get_workflow_content(
                        github_api_key,
                        github_url,
                        organization,
                        repo_name,
                        workflow_path,
                    )

                # Parse the workflow content
                parsed = None
                if content:
                    parsed = parse_workflow_yaml(content)

                # Enrich workflow with parsed data
                enriched_wf = enrich_workflow_with_parsed_content(
                    wf, parsed, org_url, repo_name
                )
                enriched_workflows.append(enriched_wf)

                # Extract actions for loading
                if parsed and workflow_id is not None:
                    actions = transform_actions(
                        parsed, workflow_id, organization, repo_name
                    )
                    repo_actions.extend(actions)

            # Load enriched workflows
            load_workflows(neo4j_session, enriched_workflows, update_tag, org_url)
            all_workflows.extend(enriched_workflows)

            # Load actions
            if repo_actions:
                load_actions(neo4j_session, repo_actions, update_tag, org_url)

        # Sync environments (must come before env secrets/variables)
        environments = get_repo_environments(
            github_api_key, github_url, organization, repo_name
        )
        if environments is None:
            # Without the repo's environments, its environment secrets and
            # variables are unknown too.
            environments_complete = False
            secrets_complete = False
            variables_complete = False
        elif environments:
            transformed_environments = transform_environments(
                environments, org_url, repo_name
            )
            load_environments(
                neo4j_session, transformed_environments, update_tag, org_url
            )

        # Sync repo-level secrets
        repo_secrets = get_repo_secrets(
            github_api_key, github_url, organization, repo_name
        )
        if repo_secrets is None:
            secrets_complete = False
        elif repo_secrets:
            transformed_repo_secrets = transform_repo_secrets(
                repo_secrets, org_url, repo_name
            )
            load_repo_secrets(
                neo4j_session, transformed_repo_secrets, update_tag, org_url
            )

        # Sync repo-level variables
        repo_variables = get_repo_variables(
            github_api_key, github_url, organization, repo_name
        )
        if repo_variables is None:
            variables_complete = False
        elif repo_variables:
            transformed_repo_variables = transform_repo_variables(
                repo_variables, org_url, repo_name
            )
            load_repo_variables(
                neo4j_session, transformed_repo_variables, update_tag, org_url
            )

        # 3. Sync environment-level secrets and variables
        for env in environments or []:
            env_name = env["name"]
            env_id = env["id"]

            env_secrets = get_env_secrets(
                github_api_key, github_url, organization, repo_name, env_name
            )
            if env_secrets is None:
                secrets_complete = False
            elif env_secrets:
                transformed_env_secrets = transform_env_secrets(
                    env_secrets,
                    org_url,
                    repo_name,
                    env_name,
                    env_id,
                )
                load_env_secrets(
                    neo4j_session, transformed_env_secrets, update_tag, org_url
                )

            env_variables = get_env_variables(
                github_api_key, github_url, organization, repo_name, env_name
            )
            if env_variables is None:
                variables_complete = False
            elif env_variables:
                transformed_env_variables = transform_env_variables(
                    env_variables,
                    org_url,
                    repo_name,
                    env_name,
                    env_id,
                )
                load_env_variables(
                    neo4j_session, transformed_env_variables, update_tag, org_url
                )

    # 4. Cleanup all stale nodes scoped to the organization. Repo-level secrets
    # and variables are now scoped to the org as well, so cleanup_org_level
    # picks them up here.
    org_cleanup_params = {**common_job_parameters, "org_url": org_url}
    # DEPRECATED: compatibility migration to backfill the RESOURCE edge from
    # GitHubOrganization to repo-level GitHubActionsSecret and
    # GitHubActionsVariable. Remove in v1.0.0.
    run_analysis_job(
        "github_repo_actions_secret_resource_edge_migration.json",
        neo4j_session,
        org_cleanup_params,
    )
    cleanup_org_level(
        neo4j_session,
        org_cleanup_params,
        secrets_complete,
        workflows_complete=workflows_complete,
        environments_complete=environments_complete,
        variables_complete=variables_complete,
    )

    return all_workflows
