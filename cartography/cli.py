import getpass
import logging
import os
import sys
from typing import TYPE_CHECKING

import typer
from typing_extensions import Annotated

from cartography import _MIN_PYTHON
from cartography import _MIN_PYTHON_STR
from cartography.config import Config
from cartography.version import get_release_version_and_commit_revision

if TYPE_CHECKING:
    from cartography.sync import Sync

logger = logging.getLogger(__name__)


def _apply_timestamp_log_format() -> None:
    """
    Install a formatter that prepends an ISO-8601 timestamp, level, and logger name
    to every log line emitted through the root logger's handlers.

    This is opt-in (via --log-timestamps) rather than the default because log
    aggregators (e.g. Kibana) attach their own timestamp field to each record, and
    embedding a second timestamp inside the message would be redundant there. See
    https://github.com/cartography-cncf/cartography/issues/1213 for discussion.
    """
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    for handler in logging.getLogger().handlers:
        handler.setFormatter(formatter)


# Keep these local to avoid importing cartography.util (and its heavy deps) on --help/--version paths.
STATUS_SUCCESS = 0
STATUS_FAILURE = 1
STATUS_KEYBOARD_INTERRUPT = 130

# Help Panel Names - Used to organize options in --help output
PANEL_CORE = "Core Options"
PANEL_NEO4J = "Neo4j Connection"
PANEL_AWS = "AWS Options"
PANEL_AZURE = "Azure Options"
PANEL_MICROSOFT = "Microsoft Options"
PANEL_GCP = "GCP Options"
PANEL_OCI = "OCI Options"
PANEL_OKTA = "Okta Options"
PANEL_GITHUB = "GitHub Options"
PANEL_GITLAB = "GitLab Options"
PANEL_BITBUCKET = "Bitbucket Cloud Options"
PANEL_GSUITE = "GSuite Options"
PANEL_GOOGLE_WORKSPACE = "Google Workspace Options"
PANEL_DIGITALOCEAN = "DigitalOcean Options"
PANEL_CROWDSTRIKE = "CrowdStrike Options"
PANEL_HUNTRESS = "Huntress Options"
PANEL_JAMF = "Jamf Options"
PANEL_KANDJI = "Kandji Options"
PANEL_HARBOR = "Harbor Options"
PANEL_OCI_REGISTRY = "OCI Registry Options"
PANEL_MIRADORE = "Miradore Options"
PANEL_KUBERNETES = "Kubernetes Options"
PANEL_CVE = "CVE Options"
PANEL_CVE_METADATA = "CVE Metadata Options"
PANEL_PAGERDUTY = "PagerDuty Options"
PANEL_JIRA = "Jira Options"
PANEL_OPSGENIE = "Opsgenie Options"
PANEL_LASTPASS = "LastPass Options"
PANEL_BIGFIX = "BigFix Options"
PANEL_DUO = "Duo Options"
PANEL_WORKDAY = "Workday Options"
PANEL_SEMGREP = "Semgrep Options"
PANEL_SNIPEIT = "SnipeIT Options"
PANEL_CLOUDFLARE = "Cloudflare Options"
PANEL_TAILSCALE = "Tailscale Options"
PANEL_DEVIN = "Devin Enterprise Options"
PANEL_OPENAI = "OpenAI Options"
PANEL_ANTHROPIC = "Anthropic Options"
PANEL_FIREWORKS = "Fireworks AI Options"
PANEL_HEX = "Hex Options"
PANEL_FIVETRAN = "Fivetran Options"
PANEL_PYLON = "Pylon Options"
PANEL_BASETEN = "Baseten Options"
PANEL_AIRBYTE = "Airbyte Options"
PANEL_LANGSMITH = "LangSmith Options"
PANEL_DATADOG = "Datadog Options"
PANEL_DATABRICKS = "Databricks Options"
PANEL_BBOT = "BBOT Options"
PANEL_BLOODHOUND = "BloodHound Options"
PANEL_DOCKER_SCOUT = "Docker Scout Options"
PANEL_TRIVY = "Trivy Options"
PANEL_SYFT = "Syft Options"
PANEL_AIBOM = "AIBOM Options"
PANEL_TRUFFLEHOG = "TruffleHog Options"
PANEL_ZIZMOR = "Zizmor Options"
PANEL_ONEPASSWORD = "1Password Options"
PANEL_UBUNTU = "Ubuntu Security Options"
PANEL_ONTOLOGY = "Ontology Options"
PANEL_SCALEWAY = "Scaleway Options"
PANEL_SENTINELONE = "SentinelOne Options"
PANEL_SENTRA = "Sentra Options"
PANEL_TENABLE = "Tenable Options"
PANEL_WIZ = "Wiz Options"
PANEL_ORCA = "Orca Security Options"
PANEL_SWEET = "Sweet Security Options"
PANEL_KEYCLOAK = "Keycloak Options"
PANEL_SALESFORCE = "Salesforce Options"
PANEL_SLACK = "Slack Options"
PANEL_NOTION = "Notion Options"
PANEL_SENTRY = "Sentry Options"
PANEL_SUBIMAGE = "Subimage Options"
PANEL_SPACELIFT = "Spacelift Options"
PANEL_WORKOS = "WorkOS Options"
PANEL_ZITADEL = "ZITADEL Options"
PANEL_ZOOM = "Zoom Options"
PANEL_JUMPCLOUD = "JumpCloud Options"
PANEL_SOCKETDEV = "Socket.dev Options"
PANEL_VERCEL = "Vercel Options"
PANEL_SUPABASE = "Supabase Options"
PANEL_NEON = "Neon Options"
PANEL_RAILWAY = "Railway Options"
PANEL_NETLIFY = "Netlify Options"
PANEL_CIRCLECI = "CircleCI Options"
PANEL_MODAL = "Modal Options"
PANEL_SNOWFLAKE = "Snowflake Options"
PANEL_ZENDESK = "Zendesk Options"
PANEL_STATSD = "StatsD Metrics"
PANEL_ANALYSIS = "Analysis Options"

# Mapping of module names to their help panels
MODULE_PANELS = {
    "aws": PANEL_AWS,
    "azure": PANEL_AZURE,
    "entra": PANEL_MICROSOFT,
    "microsoft": PANEL_MICROSOFT,
    "gcp": PANEL_GCP,
    "oci": PANEL_OCI,
    "okta": PANEL_OKTA,
    "github": PANEL_GITHUB,
    "gitlab": PANEL_GITLAB,
    "bitbucket": PANEL_BITBUCKET,
    "gsuite": PANEL_GSUITE,
    "googleworkspace": PANEL_GOOGLE_WORKSPACE,
    "digitalocean": PANEL_DIGITALOCEAN,
    "crowdstrike": PANEL_CROWDSTRIKE,
    "huntress": PANEL_HUNTRESS,
    "jamf": PANEL_JAMF,
    "kandji": PANEL_KANDJI,
    "harbor": PANEL_HARBOR,
    "oci_registry": PANEL_OCI_REGISTRY,
    "miradore": PANEL_MIRADORE,
    "kubernetes": PANEL_KUBERNETES,
    "cve": PANEL_CVE,
    "cve_metadata": PANEL_CVE_METADATA,
    "pagerduty": PANEL_PAGERDUTY,
    "zoom": PANEL_ZOOM,
    "opsgenie": PANEL_OPSGENIE,
    "jumpcloud": PANEL_JUMPCLOUD,
    "socketdev": PANEL_SOCKETDEV,
    "jira": PANEL_JIRA,
    "lastpass": PANEL_LASTPASS,
    "bigfix": PANEL_BIGFIX,
    "duo": PANEL_DUO,
    "workday": PANEL_WORKDAY,
    "semgrep": PANEL_SEMGREP,
    "snipeit": PANEL_SNIPEIT,
    "cloudflare": PANEL_CLOUDFLARE,
    "tailscale": PANEL_TAILSCALE,
    "devin": PANEL_DEVIN,
    "openai": PANEL_OPENAI,
    "anthropic": PANEL_ANTHROPIC,
    "fireworks": PANEL_FIREWORKS,
    "hex": PANEL_HEX,
    "fivetran": PANEL_FIVETRAN,
    "pylon": PANEL_PYLON,
    "baseten": PANEL_BASETEN,
    "airbyte": PANEL_AIRBYTE,
    "langsmith": PANEL_LANGSMITH,
    "datadog": PANEL_DATADOG,
    "databricks": PANEL_DATABRICKS,
    "bbot": PANEL_BBOT,
    "bloodhound": PANEL_BLOODHOUND,
    "docker_scout": PANEL_DOCKER_SCOUT,
    "trivy": PANEL_TRIVY,
    "syft": PANEL_SYFT,
    "aibom": PANEL_AIBOM,
    "trufflehog": PANEL_TRUFFLEHOG,
    "zizmor": PANEL_ZIZMOR,
    "onepassword": PANEL_ONEPASSWORD,
    "ubuntu": PANEL_UBUNTU,
    "ontology": PANEL_ONTOLOGY,
    "scaleway": PANEL_SCALEWAY,
    "sentry": PANEL_SENTRY,
    "sentinelone": PANEL_SENTINELONE,
    "sentra": PANEL_SENTRA,
    "tenable": PANEL_TENABLE,
    "wiz": PANEL_WIZ,
    "orca": PANEL_ORCA,
    "sweet": PANEL_SWEET,
    "keycloak": PANEL_KEYCLOAK,
    "salesforce": PANEL_SALESFORCE,
    "slack": PANEL_SLACK,
    "notion": PANEL_NOTION,
    "subimage": PANEL_SUBIMAGE,
    "spacelift": PANEL_SPACELIFT,
    "workos": PANEL_WORKOS,
    "zitadel": PANEL_ZITADEL,
    "vercel": PANEL_VERCEL,
    "supabase": PANEL_SUPABASE,
    "neon": PANEL_NEON,
    "railway": PANEL_RAILWAY,
    "netlify": PANEL_NETLIFY,
    "circleci": PANEL_CIRCLECI,
    "modal": PANEL_MODAL,
    "snowflake": PANEL_SNOWFLAKE,
    "zendesk": PANEL_ZENDESK,
    "analysis": PANEL_ANALYSIS,
}

# Panels that should always be shown (not module-specific)
ALWAYS_SHOW_PANELS = {PANEL_CORE, PANEL_NEO4J, PANEL_STATSD, PANEL_ANALYSIS}


def _version_callback(value: bool) -> None:
    """
    Handle eager --version processing before command execution.
    """
    if not value:
        return

    release_version, commit_revision = get_release_version_and_commit_revision()
    typer.echo(
        f"cartography release {release_version}, commit revision {commit_revision}"
    )
    raise typer.Exit(code=0)


def _parse_selected_modules_from_argv(argv: list[str]) -> set[str]:
    """
    Pre-parse argv to extract --selected-modules value for dynamic help visibility.

    Returns:
        Set of visible panel names. If no modules specified, returns all panels.
    """
    # We pre-parse argv to extract --selected-modules BEFORE building the Typer app.
    # This allows us to show only relevant options in --help output.
    # Example: `cartography --selected-modules aws --help` shows only AWS options.

    # Why pre-parse? Typer generates help BEFORE parsing arguments, so we need to
    # know selected modules earlier. Hidden options still work (backward compat),
    # they just don't clutter --help.
    selected_modules: str | None = None

    for i, arg in enumerate(argv):
        if arg == "--selected-modules" and i + 1 < len(argv):
            selected_modules = argv[i + 1]
            break
        elif arg.startswith("--selected-modules="):
            selected_modules = arg.split("=", 1)[1]
            break

    if not selected_modules:
        # No filter: show all panels
        return set(MODULE_PANELS.values()) | ALWAYS_SHOW_PANELS

    # Build set of visible panels from selected modules
    visible_panels = set(ALWAYS_SHOW_PANELS)
    for module in selected_modules.split(","):
        module = module.strip().lower()
        if module in MODULE_PANELS:
            visible_panels.add(MODULE_PANELS[module])

    return visible_panels


def _resolve_report_source_option(
    *,
    module: str,
    source: str | None,
    local_path: str | None,
    s3_bucket: str | None,
    s3_prefix: str | None,
) -> str | None:
    from cartography.intel.common.report_source import LegacyReportSourceNames
    from cartography.intel.common.report_source import (
        resolve_report_source_with_legacy_fields,
    )

    try:
        return resolve_report_source_with_legacy_fields(
            source=source,
            local_path=local_path,
            s3_bucket=s3_bucket,
            s3_prefix=s3_prefix,
            names=LegacyReportSourceNames.for_cli(module),
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _read_access_token_env_var(product: str, env_var: str) -> str:
    logger.debug(
        "Reading access token for %s from environment variable %s", product, env_var
    )
    access_token = os.environ.get(env_var)
    if not access_token:
        raise typer.BadParameter(
            f"Environment variable {env_var} is not set or is empty."
        )
    return access_token


def _resolve_microsoft_credential_options(
    *,
    microsoft_delegated_auth: bool,
    microsoft_tenant_id: str | None,
    microsoft_client_id: str | None,
    microsoft_client_secret_env_var: str | None,
    entra_tenant_id: str | None,
    entra_client_id: str | None,
    entra_client_secret_env_var: str | None,
) -> tuple[str | None, str | None, str | None]:
    """Resolve CLI option names before reading the secret environment variable.

    This intentionally remains separate from the config-layer resolver: CLI errors
    use ``typer.BadParameter`` and operate on environment-variable names, while the
    config layer validates resolved secret values and raises ``ValueError``.
    """
    microsoft_values = (
        microsoft_tenant_id,
        microsoft_client_id,
        microsoft_client_secret_env_var,
    )
    entra_values = (entra_tenant_id, entra_client_id, entra_client_secret_env_var)

    has_microsoft_values = any(value is not None for value in microsoft_values)
    has_entra_values = any(value is not None for value in entra_values)
    client_credentials = (
        microsoft_client_id,
        microsoft_client_secret_env_var,
        entra_client_id,
        entra_client_secret_env_var,
    )
    if microsoft_delegated_auth and any(
        value is not None for value in client_credentials
    ):
        raise typer.BadParameter(
            "--microsoft-delegated-auth cannot be combined with a Microsoft "
            "client ID or client secret.",
        )
    if (
        microsoft_delegated_auth
        and microsoft_tenant_id is None
        and entra_tenant_id is None
    ):
        raise typer.BadParameter(
            "--microsoft-delegated-auth requires --microsoft-tenant-id.",
        )
    if has_microsoft_values and has_entra_values:
        raise typer.BadParameter(
            "Cannot mix Microsoft credential flags "
            "(--microsoft-tenant-id, --microsoft-client-id, "
            "--microsoft-client-secret-env-var) with deprecated Entra "
            "credential flags (--entra-tenant-id, --entra-client-id, "
            "--entra-client-secret-env-var). Use the Microsoft flags instead.",
        )

    if has_entra_values:
        logger.warning(
            "DEPRECATED: --entra-tenant-id/--entra-client-id/"
            "--entra-client-secret-env-var will be removed in Cartography "
            "v1.0.0; use --microsoft-tenant-id/--microsoft-client-id/"
            "--microsoft-client-secret-env-var instead.",
        )
        return entra_values

    return microsoft_values


class CLI:
    """
    Command Line Interface for cartography using Typer.

    This class provides the main command line interface for cartography, handling
    argument parsing, configuration, and execution of sync operations.

    Note:
        We maintain this class-based structure (rather than using module-level Typer
        functions like cartography-rules does) for backward compatibility. The existing
        codebase and tests rely on being able to:

        1. Inject a custom Sync object: `CLI(sync=my_custom_sync)`
        2. Set a custom program name: `CLI(prog="my-cartography")`
        3. Call main() with explicit argv: `cli.main(["--neo4j-uri", "..."])`

        This allows users to create custom sync configurations and test the CLI
        with mock objects. See tests/integration/cartography/test_cli.py for examples.

    Attributes:
        sync: A cartography.sync.Sync object for executing sync operations.
        prog: The name of the command line program for display in help output.

    Example:
        >>> sync = cartography.sync.build_default_sync()
        >>> cli = CLI(sync=sync, prog="cartography")
        >>> exit_code = cli.main(["--neo4j-uri", "bolt://localhost:7687"])
    """

    def __init__(
        self,
        sync: "Sync | None" = None,
        prog: str | None = None,
    ):
        # Defer default sync construction until command execution to keep --help fast.
        self.sync = sync
        self.prog = prog

    def main(self, argv: list[str]) -> int:
        """
        Main entrypoint for the command line interface.

        This method parses command line arguments, configures logging and various
        service connections, validates input parameters, and executes the cartography
        sync operation with the provided configuration.

        Args:
            argv: The command line arguments to parse. Should be a list of strings
                  representing the command line parameters (excluding the program name).

        Returns:
            An integer exit code. Returns 0 for successful execution, or a non-zero
            value for errors or keyboard interruption.
        """
        # Pre-parse argv to determine which help panels to show
        visible_panels = _parse_selected_modules_from_argv(argv)

        # Build the Typer app with our sync object in closure
        app = self._build_app(visible_panels)

        # Typer doesn't return exit codes directly, so we catch SystemExit
        try:
            app(argv, standalone_mode=False)
            return STATUS_SUCCESS
        except typer.Exit as e:
            if e.exit_code is None:
                return STATUS_SUCCESS
            return e.exit_code
        except SystemExit as e:
            if e.code is None:
                return STATUS_SUCCESS
            elif isinstance(e.code, int):
                return e.code
            else:
                # e.code can be a string message in some cases
                return STATUS_FAILURE
        except KeyboardInterrupt:
            return STATUS_KEYBOARD_INTERRUPT
        except Exception as e:
            logger.error("Cartography failed: %s", e)
            return STATUS_FAILURE

    def _build_app(self, visible_panels: set[str]) -> typer.Typer:
        """
        Build the Typer application with all CLI options.

        Args:
            visible_panels: Set of panel names to show in help. Options in other
                panels are hidden but still functional (backward compatibility).

        Returns:
            A configured Typer application.
        """
        app = typer.Typer(
            name=self.prog,
            help=(
                "Cartography consolidates infrastructure assets and the relationships "
                "between them in an intuitive graph view. This application can be used "
                "to pull configuration data from multiple sources, load it into Neo4j, "
                "and run arbitrary enrichment and analysis on that data."
            ),
            epilog="For more documentation please visit: https://github.com/cartography-cncf/cartography",
            no_args_is_help=False,
            add_completion=True,
            context_settings={"help_option_names": ["-h", "--help"]},
        )

        # Store reference to self for use in the command function
        cli_instance = self

        @app.command()  # type: ignore[misc]
        def run(
            # =================================================================
            # Core Options
            # =================================================================
            # DEPRECATED: `--verbose` will be removed in v1.0.0. Use `--debug` instead.
            verbose: Annotated[
                bool,
                typer.Option(
                    "--verbose",
                    "-v",
                    "--debug",
                    "-d",
                    help=(
                        "Enable verbose logging for cartography. "
                        "DEPRECATED: --verbose will be removed in v1.0.0; use --debug instead."
                    ),
                    rich_help_panel=PANEL_CORE,
                ),
            ] = False,
            show_version: Annotated[
                bool,
                typer.Option(
                    "--version",
                    callback=_version_callback,
                    is_eager=True,
                    help="Show cartography release version and commit revision, then exit.",
                    rich_help_panel=PANEL_CORE,
                ),
            ] = False,
            quiet: Annotated[
                bool,
                typer.Option(
                    "--quiet",
                    "-q",
                    help="Restrict cartography logging to warnings and errors only.",
                    rich_help_panel=PANEL_CORE,
                ),
            ] = False,
            log_timestamps: Annotated[
                bool,
                typer.Option(
                    "--log-timestamps",
                    help=(
                        "Prepend an ISO-8601 timestamp and level to each log line. "
                        "Off by default so log aggregators that attach their own "
                        "timestamp field do not get a redundant one embedded in the "
                        "message; enable it for interactive/terminal runs."
                    ),
                    rich_help_panel=PANEL_CORE,
                ),
            ] = False,
            selected_modules: Annotated[
                str | None,
                typer.Option(
                    "--selected-modules",
                    help=(
                        "Comma-separated list of cartography top-level modules to sync. "
                        'Example: "aws,gcp" to run AWS and GCP modules. '
                        "If not specified, cartography will run all available modules. "
                        'We recommend including "create-indexes" first and "analysis" last.'
                    ),
                    rich_help_panel=PANEL_CORE,
                ),
            ] = None,
            update_tag: Annotated[
                int | None,
                typer.Option(
                    "--update-tag",
                    help=(
                        "A unique tag to apply to all Neo4j nodes and relationships created "
                        "or updated during the sync run. Used by cleanup jobs to identify stale data. "
                        "By default, cartography will use a UNIX timestamp."
                    ),
                    rich_help_panel=PANEL_CORE,
                ),
            ] = None,
            # =================================================================
            # Neo4j Connection Options
            # =================================================================
            neo4j_uri: Annotated[
                str,
                typer.Option(
                    "--neo4j-uri",
                    help=(
                        "A valid Neo4j URI to sync against. See "
                        "https://neo4j.com/docs/browser-manual/current/operations/dbms-connection/#uri-scheme"
                    ),
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = "bolt://localhost:7687",
            neo4j_user: Annotated[
                str | None,
                typer.Option(
                    "--neo4j-user",
                    help="A username with which to authenticate to Neo4j.",
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = None,
            neo4j_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--neo4j-password-env-var",
                    help="The name of an environment variable containing the Neo4j password.",
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = None,
            neo4j_password_prompt: Annotated[
                bool,
                typer.Option(
                    "--neo4j-password-prompt",
                    help="Present an interactive prompt for the Neo4j password. Supersedes other password methods.",
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = False,
            neo4j_max_connection_lifetime: Annotated[
                int,
                typer.Option(
                    "--neo4j-max-connection-lifetime",
                    help="Time in seconds for the Neo4j driver to consider a TCP connection alive. Default: 3600.",
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = 3600,
            neo4j_liveness_check_timeout: Annotated[
                int | None,
                typer.Option(
                    "--neo4j-liveness-check-timeout",
                    help=(
                        "Time in seconds that a connection can be idle before the driver performs a liveness check "
                        "(RESET ping) before reusing it. Helps prevent SessionExpired or ConnectionResetError on "
                        "Aura or clustered Neo4j instances that close idle connections server-side. "
                        "Uses the Neo4j driver default when not specified."
                    ),
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = None,
            neo4j_database: Annotated[
                str | None,
                typer.Option(
                    "--neo4j-database",
                    help="The name of the database in Neo4j to connect to. Uses Neo4j default if not specified.",
                    rich_help_panel=PANEL_NEO4J,
                ),
            ] = None,
            # =================================================================
            # AWS Options
            # =================================================================
            aws_sync_all_profiles: Annotated[
                bool,
                typer.Option(
                    "--aws-sync-all-profiles",
                    help=(
                        "Enable AWS sync for all discovered named profiles. "
                        "Cartography will discover all configured AWS named profiles and run the AWS sync "
                        'for each profile not named "default".'
                    ),
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = False,
            aws_regions: Annotated[
                str | None,
                typer.Option(
                    "--aws-regions",
                    help=(
                        "[EXPERIMENTAL] Comma-separated list of AWS regions to sync. "
                        'Example: "us-east-1,us-east-2". '
                        "CAUTION: Previously synced regions not in this list will have their assets deleted."
                    ),
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            aws_organization_account_ids: Annotated[
                str | None,
                typer.Option(
                    "--aws-organization-account-ids",
                    help=(
                        "Comma-separated AWS account IDs to use for AWS Organizations hierarchy sync. "
                        "Use this to provide the management or delegated administrator account and skip "
                        "Organizations candidate discovery."
                    ),
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            aws_best_effort_mode: Annotated[
                bool,
                typer.Option(
                    "--aws-best-effort-mode",
                    help="Continue syncing other accounts if one fails, raising exceptions at the end.",
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = False,
            aws_cloudtrail_management_events_lookback_hours: Annotated[
                int | None,
                typer.Option(
                    "--aws-cloudtrail-management-events-lookback-hours",
                    help="Number of hours back to retrieve CloudTrail management events. Not retrieved if not specified.",
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            aws_requested_syncs: Annotated[
                str | None,
                typer.Option(
                    "--aws-requested-syncs",
                    help=(
                        "Comma-separated list of AWS resources to sync. "
                        'Example: "ecr,s3,ec2:instance". See cartography.intel.aws.resources for full list.'
                    ),
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            aws_guardduty_severity_threshold: Annotated[
                str | None,
                typer.Option(
                    "--aws-guardduty-severity-threshold",
                    help="GuardDuty severity threshold. Valid values: LOW, MEDIUM, HIGH, CRITICAL.",
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            experimental_aws_inspector_batch: Annotated[
                int,
                typer.Option(
                    "--experimental-aws-inspector-batch",
                    help="[EXPERIMENTAL] Batch size for AWS Inspector findings sync. Default: 1000.",
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = 1000,
            aws_inspector_ecr_in_use_days: Annotated[
                int | None,
                typer.Option(
                    "--aws-inspector-ecr-in-use-days",
                    help=(
                        "Sync AWS Inspector findings on an ECR image only when an ECS task or EKS pod "
                        "used the image within this many days. Findings on other resources are unaffected. "
                        "Default: findings on every image."
                    ),
                    min=2,
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            aws_tagging_api_cleanup_batch: Annotated[
                int,
                typer.Option(
                    "--aws-tagging-api-cleanup-batch",
                    help="Batch size for Resource Groups Tagging API cleanup (AWSTag nodes). Default: 1000.",
                    min=1,
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = 1000,
            aws_ssm_public_parameter_prefix_allowlist: Annotated[
                str | None,
                typer.Option(
                    "--aws-ssm-public-parameter-prefix-allowlist",
                    help=(
                        "Comma-separated AWS-managed public SSM parameter prefixes to ingest. "
                        "For example: /aws/service/eks/optimized-ami/. "
                        "Public parameter ingestion is disabled by default."
                    ),
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = None,
            permission_relationships_file: Annotated[
                str,
                typer.Option(
                    "--permission-relationships-file",
                    help="Path to the AWS permission relationships mapping file.",
                    rich_help_panel=PANEL_AWS,
                    hidden=PANEL_AWS not in visible_panels,
                ),
            ] = "cartography/data/permission_relationships.yaml",
            # =================================================================
            # Azure Options
            # =================================================================
            azure_sync_all_subscriptions: Annotated[
                bool,
                typer.Option(
                    "--azure-sync-all-subscriptions",
                    help="Enable Azure sync for all discovered subscriptions.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = False,
            azure_sp_auth: Annotated[
                bool,
                typer.Option(
                    "--azure-sp-auth",
                    help="Use Service Principal authentication for Azure sync.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = False,
            azure_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--azure-tenant-id",
                    help="Azure Tenant ID for Service Principal Authentication.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_client_id: Annotated[
                str | None,
                typer.Option(
                    "--azure-client-id",
                    help="Azure Client ID for Service Principal Authentication.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--azure-client-secret-env-var",
                    help="Environment variable name containing Azure Client Secret.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_subscription_id: Annotated[
                str | None,
                typer.Option(
                    "--azure-subscription-id",
                    help="The Azure Subscription ID to sync.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_access_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--azure-access-token-env-var",
                    help=(
                        "Environment variable name containing an Azure Resource "
                        "Manager access token, such as a signed-in user's "
                        "delegated token. Cannot be combined with --azure-sp-auth."
                    ),
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_requested_syncs: Annotated[
                str | None,
                typer.Option(
                    "--azure-requested-syncs",
                    help=(
                        "Comma-separated list of Azure resources to sync. "
                        'Example: "rbac,compute". See '
                        "cartography.intel.azure.resources for full list."
                    ),
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = None,
            azure_permission_relationships_file: Annotated[
                str,
                typer.Option(
                    "--azure-permission-relationships-file",
                    help="Path to the Azure permission relationships mapping file.",
                    rich_help_panel=PANEL_AZURE,
                    hidden=PANEL_AZURE not in visible_panels,
                ),
            ] = "cartography/data/azure_permission_relationships.yaml",
            # =================================================================
            # Microsoft Options
            # =================================================================
            microsoft_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--microsoft-tenant-id",
                    help="Microsoft tenant ID for Service Principal Authentication.",
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = None,
            microsoft_client_id: Annotated[
                str | None,
                typer.Option(
                    "--microsoft-client-id",
                    help="Microsoft client ID for Service Principal Authentication.",
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = None,
            microsoft_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--microsoft-client-secret-env-var",
                    help="Environment variable name containing Microsoft client secret.",
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = None,
            microsoft_delegated_auth: Annotated[
                bool,
                typer.Option(
                    "--microsoft-delegated-auth",
                    help=(
                        "EXPERIMENTAL: use the current Azure CLI user for a "
                        "best-effort Entra-only sync. Prefer application authentication."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = False,
            microsoft_access_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--microsoft-access-token-env-var",
                    help=(
                        "EXPERIMENTAL: environment variable name containing a "
                        "Microsoft Graph access token, such as a signed-in user's "
                        "delegated token. Implies --microsoft-delegated-auth."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = None,
            microsoft_requested_syncs: Annotated[
                str | None,
                typer.Option(
                    "--microsoft-requested-syncs",
                    help=(
                        "Comma-separated list of Microsoft resources to sync. "
                        'Example: "users,groups". See '
                        "cartography.intel.microsoft.resources for full list."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=PANEL_MICROSOFT not in visible_panels,
                ),
            ] = None,
            # DEPRECATED: `--entra-*` credential flags will be removed in v1.0.0.
            entra_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--entra-tenant-id",
                    help=(
                        "DEPRECATED: use --microsoft-tenant-id instead. "
                        "Will be removed in Cartography v1.0.0."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=True,
                ),
            ] = None,
            entra_client_id: Annotated[
                str | None,
                typer.Option(
                    "--entra-client-id",
                    help=(
                        "DEPRECATED: use --microsoft-client-id instead. "
                        "Will be removed in Cartography v1.0.0."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=True,
                ),
            ] = None,
            entra_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--entra-client-secret-env-var",
                    help=(
                        "DEPRECATED: use --microsoft-client-secret-env-var instead. "
                        "Will be removed in Cartography v1.0.0."
                    ),
                    rich_help_panel=PANEL_MICROSOFT,
                    hidden=True,
                ),
            ] = None,
            # =================================================================
            # GCP Options
            # =================================================================
            gcp_requested_syncs: Annotated[
                str | None,
                typer.Option(
                    "--gcp-requested-syncs",
                    help=(
                        "Comma-separated list of GCP resources to sync. "
                        'Example: "compute,iam,storage". See cartography.intel.gcp.resources for full list.'
                    ),
                    rich_help_panel=PANEL_GCP,
                    hidden=PANEL_GCP not in visible_panels,
                ),
            ] = None,
            gcp_permission_relationships_file: Annotated[
                str,
                typer.Option(
                    "--gcp-permission-relationships-file",
                    help="Path to the GCP permission relationships mapping file.",
                    rich_help_panel=PANEL_GCP,
                    hidden=PANEL_GCP not in visible_panels,
                ),
            ] = "cartography/data/gcp_permission_relationships.yaml",
            gcp_excluded_org_ids: Annotated[
                str | None,
                typer.Option(
                    "--gcp-excluded-org-ids",
                    help=(
                        "Comma-separated list of GCP organization IDs to exclude from ingestion. "
                        'Example: "123456789012,987654321098".'
                    ),
                    rich_help_panel=PANEL_GCP,
                    hidden=PANEL_GCP not in visible_panels,
                ),
            ] = None,
            gcp_excluded_folder_ids: Annotated[
                str | None,
                typer.Option(
                    "--gcp-excluded-folder-ids",
                    help=(
                        "Comma-separated list of GCP folder IDs to exclude from ingestion. "
                        "The entire subtree under each excluded folder is skipped. "
                        'Example: "123456789012,987654321098".'
                    ),
                    rich_help_panel=PANEL_GCP,
                    hidden=PANEL_GCP not in visible_panels,
                ),
            ] = None,
            gcp_exclude_org_root_projects: Annotated[
                bool,
                typer.Option(
                    "--gcp-exclude-org-root-projects",
                    help=(
                        "If set, projects attached directly to the organization root "
                        "(not inside any folder) are excluded from ingestion. "
                        "Included by default."
                    ),
                    rich_help_panel=PANEL_GCP,
                    hidden=PANEL_GCP not in visible_panels,
                ),
            ] = False,
            # =================================================================
            # OCI Options
            # =================================================================
            oci_sync_all_profiles: Annotated[
                bool,
                typer.Option(
                    "--oci-sync-all-profiles",
                    help='Enable OCI sync for all discovered named profiles (excluding "DEFAULT").',
                    rich_help_panel=PANEL_OCI,
                    hidden=PANEL_OCI not in visible_panels,
                ),
            ] = False,
            # =================================================================
            # Okta Options
            # =================================================================
            okta_org_id: Annotated[
                str | None,
                typer.Option(
                    "--okta-org-id",
                    help="Okta organizational ID to sync. Required for Okta module.",
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--okta-api-key-env-var",
                    help="Environment variable name containing Okta API key.",
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_client_id: Annotated[
                str | None,
                typer.Option(
                    "--okta-client-id",
                    help=(
                        "Client ID of an Okta OAuth service app. Used with "
                        "--okta-private-key-env-var instead of an API key."
                    ),
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_private_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--okta-private-key-env-var",
                    help=(
                        "Environment variable name containing the Okta OAuth "
                        "service app's private key, as a PEM string or a JWK."
                    ),
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_private_key_id: Annotated[
                str | None,
                typer.Option(
                    "--okta-private-key-id",
                    help=(
                        "Key ID (kid) of the Okta OAuth service app's public key. "
                        "Not needed when the private key is a JWK with a kid."
                    ),
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_scopes: Annotated[
                str | None,
                typer.Option(
                    "--okta-scopes",
                    help=(
                        "Comma-separated OAuth scopes to request. Defaults to "
                        "every read scope the Okta sync uses."
                    ),
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = None,
            okta_disable_dpop: Annotated[
                bool,
                typer.Option(
                    "--okta-disable-dpop",
                    help=(
                        "Do not send DPoP proofs when requesting Okta OAuth "
                        "access tokens."
                    ),
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = False,
            okta_base_domain: Annotated[
                str,
                typer.Option(
                    "--okta-base-domain",
                    help="Base domain for Okta API requests. Defaults to 'okta.com'. "
                    "Set this if your organization uses a custom Okta domain.",
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = "okta.com",
            okta_saml_role_regex: Annotated[
                str,
                typer.Option(
                    "--okta-saml-role-regex",
                    help="Regex to map Okta groups to AWS roles. Must contain {{role}} and {{accountid}} tags.",
                    rich_help_panel=PANEL_OKTA,
                    hidden=PANEL_OKTA not in visible_panels,
                ),
            ] = r"^aws\#\S+\#(?{{role}}[\w\-]+)\#(?{{accountid}}\d+)$",
            # =================================================================
            # GitHub Options
            # =================================================================
            github_config_env_var: Annotated[
                str | None,
                typer.Option(
                    "--github-config-env-var",
                    help="Environment variable name containing Base64 encoded GitHub config.",
                    rich_help_panel=PANEL_GITHUB,
                    hidden=PANEL_GITHUB not in visible_panels,
                ),
            ] = None,
            github_commit_lookback_days: Annotated[
                int,
                typer.Option(
                    "--github-commit-lookback-days",
                    help="Number of days to look back for GitHub commit tracking. Default: 30.",
                    rich_help_panel=PANEL_GITHUB,
                    hidden=PANEL_GITHUB not in visible_panels,
                ),
            ] = 30,
            github_enterprise_server_token_source: Annotated[
                str | None,
                typer.Option(
                    "--github-enterprise-server-token-source",
                    help="GitHub Enterprise Server collector token snapshot source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_GITHUB,
                    hidden=PANEL_GITHUB not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Notion Options
            # =================================================================
            notion_config_env_var: Annotated[
                str | None,
                typer.Option(
                    "--notion-config-env-var",
                    help="Environment variable name containing Base64 encoded Notion config.",
                    rich_help_panel=PANEL_NOTION,
                    hidden=PANEL_NOTION not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # GitLab Options
            # =================================================================
            gitlab_url: Annotated[
                str,
                typer.Option(
                    "--gitlab-url",
                    help="GitLab instance URL. Defaults to https://gitlab.com.",
                    rich_help_panel=PANEL_GITLAB,
                    hidden=PANEL_GITLAB not in visible_panels,
                ),
            ] = "https://gitlab.com",
            gitlab_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--gitlab-token-env-var",
                    help="Environment variable name containing GitLab personal access token.",
                    rich_help_panel=PANEL_GITLAB,
                    hidden=PANEL_GITLAB not in visible_panels,
                ),
            ] = None,
            gitlab_organization_id: Annotated[
                int | None,
                typer.Option(
                    "--gitlab-organization-id",
                    help="GitLab organization (top-level group) ID to sync.",
                    rich_help_panel=PANEL_GITLAB,
                    hidden=PANEL_GITLAB not in visible_panels,
                ),
            ] = None,
            gitlab_commits_since_days: Annotated[
                int,
                typer.Option(
                    "--gitlab-commits-since-days",
                    help="Number of days of commit history to fetch. Default: 90.",
                    rich_help_panel=PANEL_GITLAB,
                    hidden=PANEL_GITLAB not in visible_panels,
                ),
            ] = 90,
            # =================================================================
            # Bitbucket Cloud Options
            # =================================================================
            bitbucket_workspaces: Annotated[
                str | None,
                typer.Option(
                    "--bitbucket-workspaces",
                    help="Comma-separated Bitbucket workspace slugs to sync. Required.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = None,
            bitbucket_auth_method: Annotated[
                str,
                typer.Option(
                    "--bitbucket-auth-method",
                    help="Either 'token' or 'oauth'. Defaults to 'token'.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = "token",
            bitbucket_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--bitbucket-token-env-var",
                    help="Environment variable name containing a Bitbucket API "
                    "token or Access token.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = None,
            bitbucket_oauth_client_id: Annotated[
                str | None,
                typer.Option(
                    "--bitbucket-oauth-client-id",
                    help="Bitbucket OAuth consumer key.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = None,
            bitbucket_oauth_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--bitbucket-oauth-client-secret-env-var",
                    help="Environment variable name containing the Bitbucket "
                    "OAuth consumer secret.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = None,
            bitbucket_oauth_refresh_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--bitbucket-oauth-refresh-token-env-var",
                    help="Environment variable name containing a Bitbucket "
                    "OAuth refresh token obtained out-of-band.",
                    rich_help_panel=PANEL_BITBUCKET,
                    hidden=PANEL_BITBUCKET not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # DigitalOcean Options
            # =================================================================
            digitalocean_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--digitalocean-token-env-var",
                    help="Environment variable name containing DigitalOcean access token.",
                    rich_help_panel=PANEL_DIGITALOCEAN,
                    hidden=PANEL_DIGITALOCEAN not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # CrowdStrike Options
            # =================================================================
            crowdstrike_client_id_env_var: Annotated[
                str | None,
                typer.Option(
                    "--crowdstrike-client-id-env-var",
                    help="Environment variable name containing CrowdStrike client ID.",
                    rich_help_panel=PANEL_CROWDSTRIKE,
                    hidden=PANEL_CROWDSTRIKE not in visible_panels,
                ),
            ] = None,
            crowdstrike_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--crowdstrike-client-secret-env-var",
                    help="Environment variable name containing CrowdStrike client secret.",
                    rich_help_panel=PANEL_CROWDSTRIKE,
                    hidden=PANEL_CROWDSTRIKE not in visible_panels,
                ),
            ] = None,
            crowdstrike_api_url: Annotated[
                str | None,
                typer.Option(
                    "--crowdstrike-api-url",
                    help="CrowdStrike API URL for self-hosted instances.",
                    rich_help_panel=PANEL_CROWDSTRIKE,
                    hidden=PANEL_CROWDSTRIKE not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Huntress Options
            # =================================================================
            huntress_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--huntress-api-key-env-var",
                    help="Environment variable name containing the Huntress account API key.",
                    rich_help_panel=PANEL_HUNTRESS,
                    hidden=PANEL_HUNTRESS not in visible_panels,
                ),
            ] = None,
            huntress_api_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--huntress-api-secret-env-var",
                    help="Environment variable name containing the Huntress API secret key.",
                    rich_help_panel=PANEL_HUNTRESS,
                    hidden=PANEL_HUNTRESS not in visible_panels,
                ),
            ] = None,
            huntress_base_uri: Annotated[
                str | None,
                typer.Option(
                    "--huntress-base-uri",
                    help="Huntress API base URI, e.g. https://api.huntress.io.",
                    rich_help_panel=PANEL_HUNTRESS,
                    hidden=PANEL_HUNTRESS not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Jamf Options
            # =================================================================
            jamf_base_uri: Annotated[
                str | None,
                typer.Option(
                    "--jamf-base-uri",
                    help="Jamf base URI, e.g. https://hostname.jamfcloud.com.",
                    rich_help_panel=PANEL_JAMF,
                    hidden=PANEL_JAMF not in visible_panels,
                ),
            ] = None,
            jamf_user: Annotated[
                str | None,
                typer.Option(
                    "--jamf-user",
                    help="Username to authenticate to Jamf.",
                    rich_help_panel=PANEL_JAMF,
                    hidden=PANEL_JAMF not in visible_panels,
                ),
            ] = None,
            jamf_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--jamf-password-env-var",
                    help="Environment variable name containing Jamf password.",
                    rich_help_panel=PANEL_JAMF,
                    hidden=PANEL_JAMF not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Harbor Options
            # =================================================================
            harbor_url: Annotated[
                str | None,
                typer.Option(
                    "--harbor-url",
                    help="Base URL of a Harbor instance, e.g. https://harbor.example.com. Required to enable the harbor module.",
                    rich_help_panel=PANEL_HARBOR,
                    hidden=PANEL_HARBOR not in visible_panels,
                ),
            ] = None,
            harbor_username: Annotated[
                str | None,
                typer.Option(
                    "--harbor-username",
                    help="Harbor username or robot account name. Omit for anonymous access to public projects.",
                    rich_help_panel=PANEL_HARBOR,
                    hidden=PANEL_HARBOR not in visible_panels,
                ),
            ] = None,
            harbor_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--harbor-password-env-var",
                    help="Environment variable name containing the Harbor password or robot account secret.",
                    rich_help_panel=PANEL_HARBOR,
                    hidden=PANEL_HARBOR not in visible_panels,
                ),
            ] = None,
            harbor_sync_sboms: Annotated[
                bool,
                typer.Option(
                    "--harbor-sync-sboms",
                    help="Sync the SBOMs that Harbor 2.11 or later generated, to record every package and link it to PackageVersion.",
                    rich_help_panel=PANEL_HARBOR,
                    hidden=PANEL_HARBOR not in visible_panels,
                ),
            ] = False,
            # =================================================================
            # OCI Registry Options
            # =================================================================
            oci_registry_url: Annotated[
                str | None,
                typer.Option(
                    "--oci-registry-url",
                    help="Base URL of a registry that implements the OCI Distribution Specification, e.g. https://registry.example.com. Required to enable the oci_registry module.",
                    rich_help_panel=PANEL_OCI_REGISTRY,
                    hidden=PANEL_OCI_REGISTRY not in visible_panels,
                ),
            ] = None,
            oci_registry_username: Annotated[
                str | None,
                typer.Option(
                    "--oci-registry-username",
                    help="Username to authenticate to the OCI registry. Omit for anonymous access.",
                    rich_help_panel=PANEL_OCI_REGISTRY,
                    hidden=PANEL_OCI_REGISTRY not in visible_panels,
                ),
            ] = None,
            oci_registry_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--oci-registry-password-env-var",
                    help="Environment variable name containing the OCI registry password or access token.",
                    rich_help_panel=PANEL_OCI_REGISTRY,
                    hidden=PANEL_OCI_REGISTRY not in visible_panels,
                ),
            ] = None,
            oci_registry_repositories: Annotated[
                str | None,
                typer.Option(
                    "--oci-registry-repositories",
                    help="Optional comma-separated repository names to sync, e.g. team/app,team/worker. Required when the registry does not serve /v2/_catalog.",
                    rich_help_panel=PANEL_OCI_REGISTRY,
                    hidden=PANEL_OCI_REGISTRY not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Kandji Options
            # =================================================================
            kandji_base_uri: Annotated[
                str | None,
                typer.Option(
                    "--kandji-base-uri",
                    help="Kandji base URI, e.g. https://company.api.kandji.io.",
                    rich_help_panel=PANEL_KANDJI,
                    hidden=PANEL_KANDJI not in visible_panels,
                ),
            ] = None,
            kandji_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--kandji-tenant-id",
                    help="Kandji tenant ID.",
                    rich_help_panel=PANEL_KANDJI,
                    hidden=PANEL_KANDJI not in visible_panels,
                ),
            ] = None,
            kandji_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--kandji-token-env-var",
                    help="Environment variable name containing Kandji API token.",
                    rich_help_panel=PANEL_KANDJI,
                    hidden=PANEL_KANDJI not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Miradore Options
            # =================================================================
            miradore_base_uri: Annotated[
                str | None,
                typer.Option(
                    "--miradore-base-uri",
                    help="Miradore base URI. Defaults to https://online.miradore.com.",
                    rich_help_panel=PANEL_MIRADORE,
                    hidden=PANEL_MIRADORE not in visible_panels,
                ),
            ] = None,
            miradore_site_name: Annotated[
                str | None,
                typer.Option(
                    "--miradore-site-name",
                    help="Miradore site name, which identifies the tenant.",
                    rich_help_panel=PANEL_MIRADORE,
                    hidden=PANEL_MIRADORE not in visible_panels,
                ),
            ] = None,
            miradore_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--miradore-api-key-env-var",
                    help="Environment variable name containing the Miradore API authentication key.",
                    rich_help_panel=PANEL_MIRADORE,
                    hidden=PANEL_MIRADORE not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Kubernetes Options
            # =================================================================
            k8s_kubeconfig: Annotated[
                str | None,
                typer.Option(
                    "--k8s-kubeconfig",
                    help="Path to kubeconfig file for K8s cluster(s).",
                    rich_help_panel=PANEL_KUBERNETES,
                    hidden=PANEL_KUBERNETES not in visible_panels,
                ),
            ] = None,
            gke_clusters: Annotated[
                list[str] | None,
                typer.Option(
                    "--gke-cluster",
                    help="GKE resource name (projects/PROJECT/locations/LOCATION/clusters/NAME). Repeat for multiple clusters. Uses Google ADC without kubeconfig.",
                    rich_help_panel=PANEL_KUBERNETES,
                    hidden=PANEL_KUBERNETES not in visible_panels,
                ),
            ] = None,
            gke_endpoint: Annotated[
                str,
                typer.Option(
                    "--gke-endpoint",
                    help="GKE API endpoint: dns, private, or public. No automatic fallback.",
                    rich_help_panel=PANEL_KUBERNETES,
                    hidden=PANEL_KUBERNETES not in visible_panels,
                ),
            ] = "dns",
            gke_impersonate_service_account: Annotated[
                str | None,
                typer.Option(
                    "--gke-impersonate-service-account",
                    help="Service account email to impersonate for GKE discovery and Kubernetes reads.",
                    rich_help_panel=PANEL_KUBERNETES,
                    hidden=PANEL_KUBERNETES not in visible_panels,
                ),
            ] = None,
            managed_kubernetes: Annotated[
                str | None,
                typer.Option(
                    "--managed-kubernetes",
                    help="Type of managed Kubernetes service ('eks' or 'gke').",
                    rich_help_panel=PANEL_KUBERNETES,
                    hidden=PANEL_KUBERNETES not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # CVE Options
            # =================================================================
            nist_cve_url: Annotated[
                str,
                typer.Option(
                    "--nist-cve-url",
                    help="Base URL for NIST CVE data.",
                    rich_help_panel=PANEL_CVE,
                    hidden=PANEL_CVE not in visible_panels,
                ),
            ] = "https://services.nvd.nist.gov/rest/json/cves/2.0/",
            cve_enabled: Annotated[
                bool,
                typer.Option(
                    "--cve-enabled",
                    help="Enable CVE data sync from NIST.",
                    rich_help_panel=PANEL_CVE,
                    hidden=PANEL_CVE not in visible_panels,
                ),
            ] = False,
            cve_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--cve-api-key-env-var",
                    help="Environment variable name containing NIST NVD API v2.0 key.",
                    rich_help_panel=PANEL_CVE,
                    hidden=PANEL_CVE not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # CVE Metadata Options
            # =================================================================
            cve_metadata_src: Annotated[
                list[str] | None,
                typer.Option(
                    "--cve-metadata-src",
                    help=(
                        "CVE metadata sources to enable. Valid values: nvd, epss, kev, "
                        "vulnrichment, euvd. All enabled by default."
                    ),
                    rich_help_panel=PANEL_CVE_METADATA,
                    hidden=PANEL_CVE_METADATA not in visible_panels,
                ),
            ] = None,
            cve_metadata_nist_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--cve-metadata-nist-api-key-env-var",
                    help=(
                        "Environment variable name containing the NIST NVD API v2.0 key. "
                        "When set, the module queries the API per-CVE; otherwise it falls back "
                        "to yearly JSON feed downloads."
                    ),
                    rich_help_panel=PANEL_CVE_METADATA,
                    hidden=PANEL_CVE_METADATA not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # PagerDuty Options
            # =================================================================
            pagerduty_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--pagerduty-api-key-env-var",
                    help="Environment variable name containing PagerDuty API key.",
                    rich_help_panel=PANEL_PAGERDUTY,
                    hidden=PANEL_PAGERDUTY not in visible_panels,
                ),
            ] = None,
            pagerduty_request_timeout: Annotated[
                int | None,
                typer.Option(
                    "--pagerduty-request-timeout",
                    help="Timeout in seconds for PagerDuty API requests.",
                    rich_help_panel=PANEL_PAGERDUTY,
                    hidden=PANEL_PAGERDUTY not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Opsgenie Options
            # =================================================================
            opsgenie_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--opsgenie-api-key-env-var",
                    help="Environment variable name containing the Opsgenie API key.",
                    rich_help_panel=PANEL_OPSGENIE,
                    hidden=PANEL_OPSGENIE not in visible_panels,
                ),
            ] = None,
            opsgenie_api_url: Annotated[
                str,
                typer.Option(
                    "--opsgenie-api-url",
                    help="Opsgenie API base URL.",
                    rich_help_panel=PANEL_OPSGENIE,
                    hidden=PANEL_OPSGENIE not in visible_panels,
                ),
            ] = "https://api.opsgenie.com",
            opsgenie_request_timeout: Annotated[
                int,
                typer.Option(
                    "--opsgenie-request-timeout",
                    help="Timeout in seconds for Opsgenie API requests.",
                    min=1,
                    rich_help_panel=PANEL_OPSGENIE,
                    hidden=PANEL_OPSGENIE not in visible_panels,
                ),
            ] = 60,
            # =================================================================
            # GSuite Options
            # =================================================================
            gsuite_auth_method: Annotated[
                str,
                typer.Option(
                    "--gsuite-auth-method",
                    help='GSuite authentication method: "delegated", "oauth", or "default".',
                    rich_help_panel=PANEL_GSUITE,
                    hidden=PANEL_GSUITE not in visible_panels,
                ),
            ] = "delegated",
            gsuite_tokens_env_var: Annotated[
                str,
                typer.Option(
                    "--gsuite-tokens-env-var",
                    help="Environment variable name containing GSuite credentials.",
                    rich_help_panel=PANEL_GSUITE,
                    hidden=PANEL_GSUITE not in visible_panels,
                ),
            ] = "GSUITE_GOOGLE_APPLICATION_CREDENTIALS",
            # =================================================================
            # Google Workspace Options
            # =================================================================
            googleworkspace_auth_method: Annotated[
                str,
                typer.Option(
                    "--googleworkspace-auth-method",
                    help='Google Workspace authentication method: "delegated", "oauth", or "default".',
                    rich_help_panel=PANEL_GOOGLE_WORKSPACE,
                    hidden=PANEL_GOOGLE_WORKSPACE not in visible_panels,
                ),
            ] = "delegated",
            googleworkspace_tokens_env_var: Annotated[
                str,
                typer.Option(
                    "--googleworkspace-tokens-env-var",
                    help="Environment variable name containing Google Workspace credentials.",
                    rich_help_panel=PANEL_GOOGLE_WORKSPACE,
                    hidden=PANEL_GOOGLE_WORKSPACE not in visible_panels,
                ),
            ] = "GOOGLEWORKSPACE_GOOGLE_APPLICATION_CREDENTIALS",
            # =================================================================
            # Jira Options
            # =================================================================
            jira_cloud_id: Annotated[
                str | None,
                typer.Option(
                    "--jira-cloud-id",
                    help="Jira Cloud site ID (UUID).",
                    rich_help_panel=PANEL_JIRA,
                    hidden=PANEL_JIRA not in visible_panels,
                ),
            ] = None,
            jira_email: Annotated[
                str | None,
                typer.Option(
                    "--jira-email",
                    help="Email address of the Jira API-token owner.",
                    rich_help_panel=PANEL_JIRA,
                    hidden=PANEL_JIRA not in visible_panels,
                ),
            ] = None,
            jira_api_token_env_var: Annotated[
                str,
                typer.Option(
                    "--jira-api-token-env-var",
                    help="Environment variable containing the Jira API token.",
                    rich_help_panel=PANEL_JIRA,
                    hidden=PANEL_JIRA not in visible_panels,
                ),
            ] = "JIRA_API_TOKEN",
            jira_site_url: Annotated[
                str | None,
                typer.Option(
                    "--jira-site-url",
                    help="HTTPS *.atlassian.net origin for an unscoped API token; omit for scoped tokens.",
                    rich_help_panel=PANEL_JIRA,
                    hidden=PANEL_JIRA not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # LastPass Options
            # =================================================================
            lastpass_cid_env_var: Annotated[
                str | None,
                typer.Option(
                    "--lastpass-cid-env-var",
                    help="Environment variable name containing LastPass CID.",
                    rich_help_panel=PANEL_LASTPASS,
                    hidden=PANEL_LASTPASS not in visible_panels,
                ),
            ] = None,
            lastpass_provhash_env_var: Annotated[
                str | None,
                typer.Option(
                    "--lastpass-provhash-env-var",
                    help="Environment variable name containing LastPass provhash.",
                    rich_help_panel=PANEL_LASTPASS,
                    hidden=PANEL_LASTPASS not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Zoom Options
            # =================================================================
            zoom_account_id: Annotated[
                str | None,
                typer.Option(
                    "--zoom-account-id",
                    help="Zoom account ID for server-to-server OAuth.",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = None,
            zoom_client_id: Annotated[
                str | None,
                typer.Option(
                    "--zoom-client-id",
                    help="Zoom server-to-server OAuth client ID.",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = None,
            zoom_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--zoom-client-secret-env-var",
                    help="Environment variable containing the Zoom OAuth client secret.",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = "ZOOM_CLIENT_SECRET",
            zoom_sections: Annotated[
                str,
                typer.Option(
                    "--zoom-sections",
                    help="Optional comma-separated Zoom inventories: groups,roles,settings,apps,meetings,recordings,client_versions. Users always sync.",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = "",
            zoom_lookback_days: Annotated[
                int,
                typer.Option(
                    "--zoom-lookback-days",
                    min=1,
                    max=30,
                    help="UTC days of recordings to inventory (1-30).",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = 7,
            zoom_request_limit: Annotated[
                int,
                typer.Option(
                    "--zoom-request-limit",
                    min=1,
                    help="Maximum logical Zoom GET requests per sync; retries of one request count once. Optional sections that reach it keep prior data.",
                    rich_help_panel=PANEL_ZOOM,
                    hidden=PANEL_ZOOM not in visible_panels,
                ),
            ] = 100000,
            # =================================================================
            # JumpCloud Options
            # =================================================================
            jumpcloud_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--jumpcloud-api-key-env-var",
                    help="Environment variable name containing JumpCloud API key.",
                    rich_help_panel=PANEL_JUMPCLOUD,
                    hidden=PANEL_JUMPCLOUD not in visible_panels,
                ),
            ] = None,
            jumpcloud_org_id: Annotated[
                str | None,
                typer.Option(
                    "--jumpcloud-org-id",
                    help="JumpCloud organization ID to sync. Required when the API key reaches several organizations, such as a multi-tenant admin key; otherwise Cartography uses the one organization the key reaches.",
                    rich_help_panel=PANEL_JUMPCLOUD,
                    hidden=PANEL_JUMPCLOUD not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Socket.dev Options
            # =================================================================
            socketdev_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--socketdev-token-env-var",
                    help="Environment variable name containing Socket.dev API token.",
                    rich_help_panel=PANEL_SOCKETDEV,
                    hidden=PANEL_SOCKETDEV not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # BigFix Options
            # =================================================================
            bigfix_username: Annotated[
                str | None,
                typer.Option(
                    "--bigfix-username",
                    help="BigFix username for authentication.",
                    rich_help_panel=PANEL_BIGFIX,
                    hidden=PANEL_BIGFIX not in visible_panels,
                ),
            ] = None,
            bigfix_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--bigfix-password-env-var",
                    help="Environment variable name containing BigFix password.",
                    rich_help_panel=PANEL_BIGFIX,
                    hidden=PANEL_BIGFIX not in visible_panels,
                ),
            ] = None,
            bigfix_root_url: Annotated[
                str | None,
                typer.Option(
                    "--bigfix-root-url",
                    help="BigFix API URL.",
                    rich_help_panel=PANEL_BIGFIX,
                    hidden=PANEL_BIGFIX not in visible_panels,
                ),
            ] = None,
            bigfix_ca_bundle: Annotated[
                str | None,
                typer.Option(
                    "--bigfix-ca-bundle",
                    help=(
                        "Path to a PEM file of CA certificates for BigFix's server certificate, "
                        "for a private CA. Defaults to Requests' CA bundle."
                    ),
                    rich_help_panel=PANEL_BIGFIX,
                    hidden=PANEL_BIGFIX not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Duo Options
            # =================================================================
            duo_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--duo-api-key-env-var",
                    help="Environment variable name containing Duo API key.",
                    rich_help_panel=PANEL_DUO,
                    hidden=PANEL_DUO not in visible_panels,
                ),
            ] = None,
            duo_api_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--duo-api-secret-env-var",
                    help="Environment variable name containing Duo API secret.",
                    rich_help_panel=PANEL_DUO,
                    hidden=PANEL_DUO not in visible_panels,
                ),
            ] = None,
            duo_api_hostname: Annotated[
                str | None,
                typer.Option(
                    "--duo-api-hostname",
                    help="Duo API hostname.",
                    rich_help_panel=PANEL_DUO,
                    hidden=PANEL_DUO not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Workday Options
            # =================================================================
            workday_api_url: Annotated[
                str | None,
                typer.Option(
                    "--workday-api-url",
                    help="Workday API URL.",
                    rich_help_panel=PANEL_WORKDAY,
                    hidden=PANEL_WORKDAY not in visible_panels,
                ),
            ] = None,
            workday_api_login: Annotated[
                str | None,
                typer.Option(
                    "--workday-api-login",
                    help="Workday API login username.",
                    rich_help_panel=PANEL_WORKDAY,
                    hidden=PANEL_WORKDAY not in visible_panels,
                ),
            ] = None,
            workday_api_password_env_var: Annotated[
                str | None,
                typer.Option(
                    "--workday-api-password-env-var",
                    help="Environment variable name containing Workday API password.",
                    rich_help_panel=PANEL_WORKDAY,
                    hidden=PANEL_WORKDAY not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Semgrep Options
            # =================================================================
            semgrep_app_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--semgrep-app-token-env-var",
                    help="Environment variable name containing Semgrep app token.",
                    rich_help_panel=PANEL_SEMGREP,
                    hidden=PANEL_SEMGREP not in visible_panels,
                ),
            ] = None,
            semgrep_dependency_ecosystems: Annotated[
                str | None,
                typer.Option(
                    "--semgrep-dependency-ecosystems",
                    help='Comma-separated list of ecosystems for Semgrep dependencies. Example: "gomod,npm".',
                    rich_help_panel=PANEL_SEMGREP,
                    hidden=PANEL_SEMGREP not in visible_panels,
                ),
            ] = None,
            semgrep_oss_source: Annotated[
                str | None,
                typer.Option(
                    "--semgrep-oss-source",
                    help="Semgrep OSS repository mapping file source. Accepts a local file, s3://bucket/key, gs://bucket/object, or azblob://account/container/blob.",
                    rich_help_panel=PANEL_SEMGREP,
                    hidden=PANEL_SEMGREP not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # SnipeIT Options
            # =================================================================
            snipeit_base_uri: Annotated[
                str | None,
                typer.Option(
                    "--snipeit-base-uri",
                    help="SnipeIT base URI.",
                    rich_help_panel=PANEL_SNIPEIT,
                    hidden=PANEL_SNIPEIT not in visible_panels,
                ),
            ] = None,
            snipeit_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--snipeit-token-env-var",
                    help="Environment variable name containing SnipeIT API token.",
                    rich_help_panel=PANEL_SNIPEIT,
                    hidden=PANEL_SNIPEIT not in visible_panels,
                ),
            ] = None,
            snipeit_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--snipeit-tenant-id",
                    help="SnipeIT tenant ID.",
                    rich_help_panel=PANEL_SNIPEIT,
                    hidden=PANEL_SNIPEIT not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Cloudflare Options
            # =================================================================
            cloudflare_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--cloudflare-token-env-var",
                    help="Environment variable name containing Cloudflare API key.",
                    rich_help_panel=PANEL_CLOUDFLARE,
                    hidden=PANEL_CLOUDFLARE not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Tailscale Options
            # =================================================================
            tailscale_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--tailscale-token-env-var",
                    help="Environment variable name containing Tailscale API token.",
                    rich_help_panel=PANEL_TAILSCALE,
                    hidden=PANEL_TAILSCALE not in visible_panels,
                ),
            ] = None,
            tailscale_org: Annotated[
                str | None,
                typer.Option(
                    "--tailscale-org",
                    help=(
                        "Tailnet ID to sync, such as T1234CNTRL. Tailnets created "
                        "before Oct 2025 also accept their legacy ID, such as example.com."
                    ),
                    rich_help_panel=PANEL_TAILSCALE,
                    hidden=PANEL_TAILSCALE not in visible_panels,
                ),
            ] = None,
            tailscale_base_url: Annotated[
                str,
                typer.Option(
                    "--tailscale-base-url",
                    help="Tailscale API base URL.",
                    rich_help_panel=PANEL_TAILSCALE,
                    hidden=PANEL_TAILSCALE not in visible_panels,
                ),
            ] = "https://api.tailscale.com/api/v2",
            tailscale_oauth_client_id_env_var: Annotated[
                str | None,
                typer.Option(
                    "--tailscale-oauth-client-id-env-var",
                    help=(
                        "Environment variable name containing a Tailscale OAuth "
                        "client ID. Used together with "
                        "--tailscale-oauth-client-secret-env-var to mint a "
                        "short-lived bearer token at sync time."
                    ),
                    rich_help_panel=PANEL_TAILSCALE,
                    hidden=PANEL_TAILSCALE not in visible_panels,
                ),
            ] = None,
            tailscale_oauth_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--tailscale-oauth-client-secret-env-var",
                    help=(
                        "Environment variable name containing a Tailscale OAuth "
                        "client secret."
                    ),
                    rich_help_panel=PANEL_TAILSCALE,
                    hidden=PANEL_TAILSCALE not in visible_panels,
                ),
            ] = None,
            devin_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--devin-api-key-env-var",
                    help="Environment variable name containing the Devin Enterprise API key.",
                    rich_help_panel=PANEL_DEVIN,
                    hidden=PANEL_DEVIN not in visible_panels,
                ),
            ] = None,
            devin_enterprise_id: Annotated[
                str | None,
                typer.Option(
                    "--devin-enterprise-id",
                    help="Stable graph identifier for this Devin enterprise.",
                    rich_help_panel=PANEL_DEVIN,
                    hidden=PANEL_DEVIN not in visible_panels,
                ),
            ] = None,
            devin_api_url: Annotated[
                str | None,
                typer.Option(
                    "--devin-api-url",
                    help="HTTPS Devin API origin. Defaults to https://api.devin.ai.",
                    rich_help_panel=PANEL_DEVIN,
                    hidden=PANEL_DEVIN not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # OpenAI Options
            # =================================================================
            openai_apikey_env_var: Annotated[
                str | None,
                typer.Option(
                    "--openai-apikey-env-var",
                    help="Environment variable name containing OpenAI API key.",
                    rich_help_panel=PANEL_OPENAI,
                    hidden=PANEL_OPENAI not in visible_panels,
                ),
            ] = None,
            openai_org_id: Annotated[
                str | None,
                typer.Option(
                    "--openai-org-id",
                    help="OpenAI organization ID to sync.",
                    rich_help_panel=PANEL_OPENAI,
                    hidden=PANEL_OPENAI not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Anthropic Options
            # =================================================================
            anthropic_apikey_env_var: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-apikey-env-var",
                    help="Environment variable name containing Anthropic API key.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_identity_token_file: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-identity-token-file",
                    help="Path to an OIDC token file to exchange for an Anthropic access token through workload identity federation. Use instead of an Admin API key.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_federation_rule_id: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-federation-rule-id",
                    help="Anthropic federation rule ID (fdrl_...) for workload identity federation.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_organization_id: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-organization-id",
                    help="Anthropic organization UUID for workload identity federation.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_service_account_id: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-service-account-id",
                    help="Anthropic service account ID (svac_...) for workload identity federation.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_workspace_id: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-workspace-id",
                    help="Anthropic workspace ID, required when the federation rule covers several workspaces.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            anthropic_compliance_apikey_env_var: Annotated[
                str | None,
                typer.Option(
                    "--anthropic-compliance-apikey-env-var",
                    help="Environment variable name containing an Anthropic Compliance Access Key with the read:compliance_org_data scope, used to read organization settings such as zero data retention.",
                    rich_help_panel=PANEL_ANTHROPIC,
                    hidden=PANEL_ANTHROPIC not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Fireworks AI Options
            # =================================================================
            fireworks_apikey_env_var: Annotated[
                str | None,
                typer.Option(
                    "--fireworks-apikey-env-var",
                    help="Environment variable name containing a Fireworks AI API key. Use a key owned by an admin user or service account to read every API key.",
                    rich_help_panel=PANEL_FIREWORKS,
                    hidden=PANEL_FIREWORKS not in visible_panels,
                ),
            ] = None,
            fireworks_account_id: Annotated[
                str | None,
                typer.Option(
                    "--fireworks-account-id",
                    help="Fireworks AI account ID to sync.",
                    rich_help_panel=PANEL_FIREWORKS,
                    hidden=PANEL_FIREWORKS not in visible_panels,
                ),
            ] = None,
            fivetran_account_id: Annotated[
                str | None,
                typer.Option(
                    "--fivetran-account-id",
                    help="Stable Fivetran account ID to scope the sync.",
                    rich_help_panel=PANEL_FIVETRAN,
                    hidden=PANEL_FIVETRAN not in visible_panels,
                ),
            ] = None,
            fivetran_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--fivetran-api-key-env-var",
                    help="Environment variable name containing the Fivetran API key.",
                    rich_help_panel=PANEL_FIVETRAN,
                    hidden=PANEL_FIVETRAN not in visible_panels,
                ),
            ] = None,
            fivetran_api_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--fivetran-api-secret-env-var",
                    help="Environment variable name containing the Fivetran API secret.",
                    rich_help_panel=PANEL_FIVETRAN,
                    hidden=PANEL_FIVETRAN not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Hex Options
            # =================================================================
            hex_api_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--hex-api-token-env-var",
                    help="Environment variable name containing a read-only Hex workspace token.",
                    rich_help_panel=PANEL_HEX,
                    hidden=PANEL_HEX not in visible_panels,
                ),
            ] = None,
            hex_workspace_id: Annotated[
                str | None,
                typer.Option(
                    "--hex-workspace-id",
                    help="Expected Hex workspace ID. Defaults to the token's workspace.",
                    rich_help_panel=PANEL_HEX,
                    hidden=PANEL_HEX not in visible_panels,
                ),
            ] = None,
            hex_api_url: Annotated[
                str | None,
                typer.Option(
                    "--hex-api-url",
                    help="Hex HTTPS origin, without /api/v1. Defaults to https://app.hex.tech.",
                    rich_help_panel=PANEL_HEX,
                    hidden=PANEL_HEX not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Pylon Options
            # =================================================================
            pylon_api_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--pylon-api-token-env-var",
                    help="Environment variable name containing a Pylon API token.",
                    rich_help_panel=PANEL_PYLON,
                    hidden=PANEL_PYLON not in visible_panels,
                ),
            ] = None,
            pylon_base_url: Annotated[
                str | None,
                typer.Option(
                    "--pylon-base-url",
                    help=(
                        "Pylon API base URL. Defaults to the region in the token "
                        "prefix: https://api.eu.usepylon.com for pylon_api_eu_ "
                        "tokens, https://api.usepylon.com otherwise."
                    ),
                    rich_help_panel=PANEL_PYLON,
                    hidden=PANEL_PYLON not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Baseten Options
            # =================================================================
            baseten_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--baseten-api-key-env-var",
                    help="Environment variable name containing a Baseten API key.",
                    rich_help_panel=PANEL_BASETEN,
                    hidden=PANEL_BASETEN not in visible_panels,
                ),
            ] = None,
            baseten_skip_cleanup: Annotated[
                bool,
                typer.Option(
                    "--baseten-skip-cleanup",
                    help="Load Baseten data without removing stale nodes. Use when the API key can't see the full organization.",
                    rich_help_panel=PANEL_BASETEN,
                    hidden=PANEL_BASETEN not in visible_panels,
                ),
            ] = False,
            # =================================================================
            # Sentry Options
            # =================================================================
            sentry_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--sentry-token-env-var",
                    help="Environment variable name containing Sentry internal integration token.",
                    rich_help_panel=PANEL_SENTRY,
                    hidden=PANEL_SENTRY not in visible_panels,
                ),
            ] = None,
            sentry_org: Annotated[
                str | None,
                typer.Option(
                    "--sentry-org",
                    help="Sentry organization slug. Required when using an internal integration token.",
                    rich_help_panel=PANEL_SENTRY,
                    hidden=PANEL_SENTRY not in visible_panels,
                ),
            ] = None,
            sentry_host: Annotated[
                str,
                typer.Option(
                    "--sentry-host",
                    help="Sentry host URL (default: https://sentry.io). Use for self-hosted instances.",
                    rich_help_panel=PANEL_SENTRY,
                    hidden=PANEL_SENTRY not in visible_panels,
                ),
            ] = "https://sentry.io",
            # =================================================================
            # Subimage Options
            # =================================================================
            subimage_client_id_env_var: Annotated[
                str | None,
                typer.Option(
                    "--subimage-client-id-env-var",
                    help="Environment variable name containing Subimage client ID.",
                    rich_help_panel=PANEL_SUBIMAGE,
                    hidden=PANEL_SUBIMAGE not in visible_panels,
                ),
            ] = None,
            subimage_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--subimage-client-secret-env-var",
                    help="Environment variable name containing Subimage client secret.",
                    rich_help_panel=PANEL_SUBIMAGE,
                    hidden=PANEL_SUBIMAGE not in visible_panels,
                ),
            ] = None,
            subimage_tenant_url: Annotated[
                str | None,
                typer.Option(
                    "--subimage-tenant-url",
                    help="Subimage tenant URL, e.g. https://tenant.subimage.io.",
                    rich_help_panel=PANEL_SUBIMAGE,
                    hidden=PANEL_SUBIMAGE not in visible_panels,
                ),
            ] = None,
            subimage_authkit_url: Annotated[
                str,
                typer.Option(
                    "--subimage-authkit-url",
                    help="Subimage AuthKit URL for OAuth2 token exchange.",
                    rich_help_panel=PANEL_SUBIMAGE,
                    hidden=PANEL_SUBIMAGE not in visible_panels,
                ),
            ] = "https://auth.subimage.io",
            # =================================================================
            # Airbyte Options
            # =================================================================
            airbyte_client_id: Annotated[
                str | None,
                typer.Option(
                    "--airbyte-client-id",
                    help="Airbyte client ID for authentication.",
                    rich_help_panel=PANEL_AIRBYTE,
                    hidden=PANEL_AIRBYTE not in visible_panels,
                ),
            ] = None,
            airbyte_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--airbyte-client-secret-env-var",
                    help="Environment variable name containing Airbyte client secret.",
                    rich_help_panel=PANEL_AIRBYTE,
                    hidden=PANEL_AIRBYTE not in visible_panels,
                ),
            ] = None,
            airbyte_api_url: Annotated[
                str,
                typer.Option(
                    "--airbyte-api-url",
                    help="Airbyte API base URL.",
                    rich_help_panel=PANEL_AIRBYTE,
                    hidden=PANEL_AIRBYTE not in visible_panels,
                ),
            ] = "https://api.airbyte.com/v1",
            # =================================================================
            # LangSmith Options
            # =================================================================
            langsmith_pat_env_var: Annotated[
                str | None,
                typer.Option(
                    "--langsmith-pat-env-var",
                    help="Environment variable name containing a LangSmith personal access token.",
                    rich_help_panel=PANEL_LANGSMITH,
                    hidden=PANEL_LANGSMITH not in visible_panels,
                ),
            ] = None,
            langsmith_api_url: Annotated[
                str,
                typer.Option(
                    "--langsmith-api-url",
                    help="LangSmith control plane base URL.",
                    rich_help_panel=PANEL_LANGSMITH,
                    hidden=PANEL_LANGSMITH not in visible_panels,
                ),
            ] = "https://api.smith.langchain.com",
            langsmith_host_api_url: Annotated[
                str,
                typer.Option(
                    "--langsmith-host-api-url",
                    help="LangGraph Platform (api-host) base URL.",
                    rich_help_panel=PANEL_LANGSMITH,
                    hidden=PANEL_LANGSMITH not in visible_panels,
                ),
            ] = "https://api.host.langchain.com",
            langsmith_org_id: Annotated[
                str | None,
                typer.Option(
                    "--langsmith-org-id",
                    help=(
                        "Restrict the LangSmith sync to a single organization UUID. "
                        "Omit to sync every organization the token can see."
                    ),
                    rich_help_panel=PANEL_LANGSMITH,
                    hidden=PANEL_LANGSMITH not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Datadog Options
            # =================================================================
            datadog_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--datadog-api-key-env-var",
                    help=(
                        "Environment variable name containing a Datadog API key. "
                        "Required with an application key; not needed with a "
                        "service access token."
                    ),
                    rich_help_panel=PANEL_DATADOG,
                    hidden=PANEL_DATADOG not in visible_panels,
                ),
            ] = None,
            datadog_app_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--datadog-app-key-env-var",
                    help=(
                        "Environment variable name containing a Datadog application "
                        "key or service access token. Enables the Datadog module."
                    ),
                    rich_help_panel=PANEL_DATADOG,
                    hidden=PANEL_DATADOG not in visible_panels,
                ),
            ] = None,
            datadog_site: Annotated[
                str,
                typer.Option(
                    "--datadog-site",
                    help=(
                        "Datadog site of the organization, for example datadoghq.com, "
                        "us3.datadoghq.com, us5.datadoghq.com, datadoghq.eu, "
                        "ap1.datadoghq.com, or ddog-gov.com."
                    ),
                    rich_help_panel=PANEL_DATADOG,
                    hidden=PANEL_DATADOG not in visible_panels,
                ),
            ] = "datadoghq.com",
            # =================================================================
            # Databricks Options
            # =================================================================
            databricks_workspace_url: Annotated[
                str | None,
                typer.Option(
                    "--databricks-workspace-url",
                    help="Databricks workspace URL, e.g. https://dbc-xxxx.cloud.databricks.com.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--databricks-token-env-var",
                    help="Environment variable name containing the Databricks personal access token (PAT).",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_client_id: Annotated[
                str | None,
                typer.Option(
                    "--databricks-client-id",
                    help="Databricks OAuth M2M client ID (workspace-level service principal).",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--databricks-client-secret-env-var",
                    help="Environment variable name containing the Databricks OAuth M2M client secret.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_azure_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--databricks-azure-tenant-id",
                    help="Microsoft Entra ID tenant ID of the service principal for an Azure Databricks workspace.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_azure_client_id: Annotated[
                str | None,
                typer.Option(
                    "--databricks-azure-client-id",
                    help="Microsoft Entra ID service principal client ID for an Azure Databricks workspace.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_azure_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--databricks-azure-client-secret-env-var",
                    help="Environment variable name containing the Microsoft Entra ID service principal client secret.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_account_id: Annotated[
                str | None,
                typer.Option(
                    "--databricks-account-id",
                    help="Databricks account ID (AWS / GCP account console). Enables the account-level API surface.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_account_host: Annotated[
                str,
                typer.Option(
                    "--databricks-account-host",
                    help="Databricks account API host.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = "https://accounts.cloud.databricks.com",
            databricks_account_client_id: Annotated[
                str | None,
                typer.Option(
                    "--databricks-account-client-id",
                    help="Databricks account-level OAuth M2M client ID (account service principal).",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            databricks_account_client_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--databricks-account-client-secret-env-var",
                    help="Environment variable name containing the Databricks account-level OAuth M2M client secret.",
                    rich_help_panel=PANEL_DATABRICKS,
                    hidden=PANEL_DATABRICKS not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # BBOT Options
            # =================================================================
            bbot_source: Annotated[
                str | None,
                typer.Option(
                    "--bbot-source",
                    help="BBOT report source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_BBOT,
                    hidden=PANEL_BBOT not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # BloodHound Options
            # =================================================================
            bloodhound_source: Annotated[
                str | None,
                typer.Option(
                    "--bloodhound-source",
                    help="BloodHound CE collector output (SharpHound zip archives or JSON files). Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_BLOODHOUND,
                    hidden=PANEL_BLOODHOUND not in visible_panels,
                ),
            ] = None,
            bloodhound_collected_at: Annotated[
                str | None,
                typer.Option(
                    "--bloodhound-collected-at",
                    help="ISO 8601 collection time to record on imported BloodHound data. Required only when file names lack SharpHound's timestamp prefix.",
                    rich_help_panel=PANEL_BLOODHOUND,
                    hidden=PANEL_BLOODHOUND not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Zendesk Options
            # =================================================================
            zendesk_subdomain: Annotated[
                str | None,
                typer.Option(
                    "--zendesk-subdomain",
                    help="Zendesk subdomain, e.g. acme for acme.zendesk.com.",
                    rich_help_panel=PANEL_ZENDESK,
                    hidden=PANEL_ZENDESK not in visible_panels,
                ),
            ] = None,
            zendesk_oauth_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--zendesk-oauth-token-env-var",
                    help="Environment variable name containing the Zendesk OAuth access token used to authenticate ingestion.",
                    rich_help_panel=PANEL_ZENDESK,
                    hidden=PANEL_ZENDESK not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Snowflake Options
            # =================================================================
            snowflake_account: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-account",
                    help="Snowflake account identifier, e.g. MYORG-MYACCOUNT.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_user: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-user",
                    help="Snowflake user Cartography authenticates as.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_pat_env_var: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-pat-env-var",
                    help="Environment variable name containing the Snowflake programmatic access token (PAT).",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_private_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-private-key-env-var",
                    help="Environment variable name containing the PEM-encoded RSA private key for key-pair (JWT) authentication.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_private_key_passphrase_env_var: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-private-key-passphrase-env-var",
                    help="Environment variable name containing the passphrase protecting the Snowflake private key.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_role: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-role",
                    help="Snowflake role used for SQL API statements. Should match the user's default role, which is what the object API uses.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_warehouse: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-warehouse",
                    help="Snowflake warehouse used to run SQL API statements.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            snowflake_databases: Annotated[
                str | None,
                typer.Option(
                    "--snowflake-databases",
                    help="Comma-separated list of Snowflake databases to sync. If unset, every readable database is synced.",
                    rich_help_panel=PANEL_SNOWFLAKE,
                    hidden=PANEL_SNOWFLAKE not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Docker Scout Options
            # =================================================================
            docker_scout_source: Annotated[
                str | None,
                typer.Option(
                    "--docker-scout-source",
                    help="Docker Scout report source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_DOCKER_SCOUT,
                    hidden=PANEL_DOCKER_SCOUT not in visible_panels,
                ),
            ] = None,
            # DEPRECATED: `--docker-scout-results-dir` will be removed in Cartography v1.0.0.
            docker_scout_results_dir: Annotated[
                str | None,
                typer.Option(
                    "--docker-scout-results-dir",
                    help="DEPRECATED: use --docker-scout-source with a local path. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_DOCKER_SCOUT,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--docker-scout-s3-bucket` will be removed in Cartography v1.0.0.
            docker_scout_s3_bucket: Annotated[
                str | None,
                typer.Option(
                    "--docker-scout-s3-bucket",
                    help="DEPRECATED: use --docker-scout-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_DOCKER_SCOUT,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--docker-scout-s3-prefix` will be removed in Cartography v1.0.0.
            docker_scout_s3_prefix: Annotated[
                str | None,
                typer.Option(
                    "--docker-scout-s3-prefix",
                    help="DEPRECATED: use --docker-scout-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_DOCKER_SCOUT,
                    hidden=True,
                ),
            ] = None,
            # =================================================================
            # Trivy Options
            # =================================================================
            trivy_source: Annotated[
                str | None,
                typer.Option(
                    "--trivy-source",
                    help="Trivy report source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_TRIVY,
                    hidden=PANEL_TRIVY not in visible_panels,
                ),
            ] = None,
            # DEPRECATED: `--trivy-s3-bucket` will be removed in Cartography v1.0.0.
            trivy_s3_bucket: Annotated[
                str | None,
                typer.Option(
                    "--trivy-s3-bucket",
                    help="DEPRECATED: use --trivy-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_TRIVY,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--trivy-s3-prefix` will be removed in Cartography v1.0.0.
            trivy_s3_prefix: Annotated[
                str | None,
                typer.Option(
                    "--trivy-s3-prefix",
                    help="DEPRECATED: use --trivy-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_TRIVY,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--trivy-results-dir` will be removed in Cartography v1.0.0.
            trivy_results_dir: Annotated[
                str | None,
                typer.Option(
                    "--trivy-results-dir",
                    help="DEPRECATED: use --trivy-source with a local path. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_TRIVY,
                    hidden=True,
                ),
            ] = None,
            # =================================================================
            # Syft Options
            # =================================================================
            syft_source: Annotated[
                str | None,
                typer.Option(
                    "--syft-source",
                    help="Syft report source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_SYFT,
                    hidden=PANEL_SYFT not in visible_panels,
                ),
            ] = None,
            # DEPRECATED: `--syft-s3-bucket` will be removed in Cartography v1.0.0.
            syft_s3_bucket: Annotated[
                str | None,
                typer.Option(
                    "--syft-s3-bucket",
                    help="DEPRECATED: use --syft-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_SYFT,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--syft-s3-prefix` will be removed in Cartography v1.0.0.
            syft_s3_prefix: Annotated[
                str | None,
                typer.Option(
                    "--syft-s3-prefix",
                    help="DEPRECATED: use --syft-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_SYFT,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--syft-results-dir` will be removed in Cartography v1.0.0.
            syft_results_dir: Annotated[
                str | None,
                typer.Option(
                    "--syft-results-dir",
                    help="DEPRECATED: use --syft-source with a local path. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_SYFT,
                    hidden=True,
                ),
            ] = None,
            # =================================================================
            # AIBOM Options
            # =================================================================
            aibom_source: Annotated[
                str | None,
                typer.Option(
                    "--aibom-source",
                    help="AIBOM report source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_AIBOM,
                    hidden=PANEL_AIBOM not in visible_panels,
                ),
            ] = None,
            # DEPRECATED: `--aibom-s3-bucket` will be removed in Cartography v1.0.0.
            aibom_s3_bucket: Annotated[
                str | None,
                typer.Option(
                    "--aibom-s3-bucket",
                    help="DEPRECATED: use --aibom-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_AIBOM,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--aibom-s3-prefix` will be removed in Cartography v1.0.0.
            aibom_s3_prefix: Annotated[
                str | None,
                typer.Option(
                    "--aibom-s3-prefix",
                    help="DEPRECATED: use --aibom-source with an s3:// URI. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_AIBOM,
                    hidden=True,
                ),
            ] = None,
            # DEPRECATED: `--aibom-results-dir` will be removed in Cartography v1.0.0.
            aibom_results_dir: Annotated[
                str | None,
                typer.Option(
                    "--aibom-results-dir",
                    help="DEPRECATED: use --aibom-source with a local path. Will be removed in Cartography v1.0.0.",
                    rich_help_panel=PANEL_AIBOM,
                    hidden=True,
                ),
            ] = None,
            # =================================================================
            # TruffleHog Options
            # =================================================================
            trufflehog_source: Annotated[
                str | None,
                typer.Option(
                    "--trufflehog-source",
                    help="TruffleHog image scan results source. Accepts a local path, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_TRUFFLEHOG,
                    hidden=PANEL_TRUFFLEHOG not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Zizmor Options
            # =================================================================
            zizmor_source: Annotated[
                str | None,
                typer.Option(
                    "--zizmor-source",
                    help="Zizmor repository mapping file source. Accepts a local file, s3://bucket/key, gs://bucket/object, or azblob://account/container/blob.",
                    rich_help_panel=PANEL_ZIZMOR,
                    hidden=PANEL_ZIZMOR not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # 1Password Options
            # =================================================================
            onepassword_source: Annotated[
                str | None,
                typer.Option(
                    "--onepassword-source",
                    help="1Password collector snapshot source. Accepts a local file or directory, s3://bucket/prefix, gs://bucket/prefix, or azblob://account/container/prefix.",
                    rich_help_panel=PANEL_ONEPASSWORD,
                    hidden=PANEL_ONEPASSWORD not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Ubuntu Security Options
            # =================================================================
            ubuntu_security_enabled: Annotated[
                bool,
                typer.Option(
                    "--ubuntu-security-enabled",
                    help="Enable Ubuntu Security CVE and Notice ingestion.",
                    rich_help_panel=PANEL_UBUNTU,
                    hidden=PANEL_UBUNTU not in visible_panels,
                ),
            ] = False,
            ubuntu_security_api_url: Annotated[
                str | None,
                typer.Option(
                    "--ubuntu-security-api-url",
                    help="Ubuntu Security API base URL. Defaults to https://ubuntu.com.",
                    rich_help_panel=PANEL_UBUNTU,
                    hidden=PANEL_UBUNTU not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Ontology Options
            # =================================================================
            ontology_users_source: Annotated[
                str | None,
                typer.Option(
                    "--ontology-users-source",
                    help="Comma-separated list of sources of truth for user data in the ontology.",
                    rich_help_panel=PANEL_ONTOLOGY,
                    hidden=PANEL_ONTOLOGY not in visible_panels,
                ),
            ] = None,
            ontology_devices_source: Annotated[
                str | None,
                typer.Option(
                    "--ontology-devices-source",
                    help="Comma-separated list of sources of truth for device data in the ontology.",
                    rich_help_panel=PANEL_ONTOLOGY,
                    hidden=PANEL_ONTOLOGY not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Scaleway Options
            # =================================================================
            scaleway_org: Annotated[
                str | None,
                typer.Option(
                    "--scaleway-org",
                    help="Scaleway organization ID to sync.",
                    rich_help_panel=PANEL_SCALEWAY,
                    hidden=PANEL_SCALEWAY not in visible_panels,
                ),
            ] = None,
            scaleway_access_key: Annotated[
                str | None,
                typer.Option(
                    "--scaleway-access-key",
                    help="Scaleway access key for authentication.",
                    rich_help_panel=PANEL_SCALEWAY,
                    hidden=PANEL_SCALEWAY not in visible_panels,
                ),
            ] = None,
            scaleway_secret_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--scaleway-secret-key-env-var",
                    help="Environment variable name containing Scaleway secret key.",
                    rich_help_panel=PANEL_SCALEWAY,
                    hidden=PANEL_SCALEWAY not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # SentinelOne Options
            # =================================================================
            sentinelone_account_ids: Annotated[
                str | None,
                typer.Option(
                    "--sentinelone-account-ids",
                    help="Comma-separated list of SentinelOne account IDs to sync.",
                    rich_help_panel=PANEL_SENTINELONE,
                    hidden=PANEL_SENTINELONE not in visible_panels,
                ),
            ] = None,
            sentinelone_site_ids: Annotated[
                str | None,
                typer.Option(
                    "--sentinelone-site-ids",
                    help="Comma-separated list of SentinelOne site IDs to sync.",
                    rich_help_panel=PANEL_SENTINELONE,
                    hidden=PANEL_SENTINELONE not in visible_panels,
                ),
            ] = None,
            sentinelone_api_url: Annotated[
                str | None,
                typer.Option(
                    "--sentinelone-api-url",
                    help="SentinelOne API URL.",
                    rich_help_panel=PANEL_SENTINELONE,
                    hidden=PANEL_SENTINELONE not in visible_panels,
                ),
            ] = None,
            sentinelone_api_token_env_var: Annotated[
                str,
                typer.Option(
                    "--sentinelone-api-token-env-var",
                    help="Environment variable name containing SentinelOne API token.",
                    rich_help_panel=PANEL_SENTINELONE,
                    hidden=PANEL_SENTINELONE not in visible_panels,
                ),
            ] = "SENTINELONE_API_TOKEN",
            # =================================================================
            # Sentra Options
            # =================================================================
            sentra_api_url: Annotated[
                str | None,
                typer.Option(
                    "--sentra-api-url",
                    help="Sentra API base URL. Defaults to https://app.sentra.io.",
                    rich_help_panel=PANEL_SENTRA,
                    hidden=PANEL_SENTRA not in visible_panels,
                ),
            ] = None,
            sentra_api_key_env_var: Annotated[
                str,
                typer.Option(
                    "--sentra-api-key-env-var",
                    help="Environment variable name containing the Sentra API key.",
                    rich_help_panel=PANEL_SENTRA,
                    hidden=PANEL_SENTRA not in visible_panels,
                ),
            ] = "SENTRA_API_KEY",
            # =================================================================
            # Tenable Options
            # =================================================================
            tenable_url: Annotated[
                str | None,
                typer.Option(
                    "--tenable-url",
                    help="Tenable API base URL. Defaults to https://cloud.tenable.com.",
                    rich_help_panel=PANEL_TENABLE,
                    hidden=PANEL_TENABLE not in visible_panels,
                ),
            ] = None,
            tenable_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--tenable-tenant-id",
                    help=(
                        "Identifier used to scope all Tenable nodes in the graph "
                        "(the TenableTenant node id). When not set, defaults to "
                        "--tenable-url with a leading http:// or https:// removed."
                    ),
                    rich_help_panel=PANEL_TENABLE,
                    hidden=PANEL_TENABLE not in visible_panels,
                ),
            ] = None,
            tenable_access_key_env_var: Annotated[
                str,
                typer.Option(
                    "--tenable-access-key-env-var",
                    help="Environment variable name containing the Tenable access key.",
                    rich_help_panel=PANEL_TENABLE,
                    hidden=PANEL_TENABLE not in visible_panels,
                ),
            ] = "TENABLE_ACCESS_KEY",
            tenable_secret_key_env_var: Annotated[
                str,
                typer.Option(
                    "--tenable-secret-key-env-var",
                    help="Environment variable name containing the Tenable secret key.",
                    rich_help_panel=PANEL_TENABLE,
                    hidden=PANEL_TENABLE not in visible_panels,
                ),
            ] = "TENABLE_SECRET_KEY",
            tenable_findings_lookback_days: Annotated[
                int,
                typer.Option(
                    "--tenable-findings-lookback-days",
                    help=(
                        "Number of days to look back for Tenable findings exports on each run. "
                        "Stale findings outside this window are removed from the graph by the cleanup job. Defaults to 180."
                    ),
                    min=1,
                    rich_help_panel=PANEL_TENABLE,
                    hidden=PANEL_TENABLE not in visible_panels,
                ),
            ] = 180,
            # =================================================================
            # Wiz Options
            # =================================================================
            wiz_graphql_url: Annotated[
                str | None,
                typer.Option(
                    "--wiz-graphql-url",
                    help="Wiz GraphQL API endpoint, e.g. https://api.us17.app.wiz.io/graphql.",
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = None,
            wiz_auth_url: Annotated[
                str,
                typer.Option(
                    "--wiz-auth-url",
                    help="Wiz OAuth token endpoint.",
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = "https://auth.app.wiz.io/oauth/token",
            wiz_client_id_env_var: Annotated[
                str,
                typer.Option(
                    "--wiz-client-id-env-var",
                    help="Environment variable name containing the Wiz API client ID.",
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = "WIZ_CLIENT_ID",
            wiz_client_secret_env_var: Annotated[
                str,
                typer.Option(
                    "--wiz-client-secret-env-var",
                    help="Environment variable name containing the Wiz API client secret.",
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = "WIZ_CLIENT_SECRET",
            wiz_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--wiz-tenant-id",
                    help=(
                        "Identifier used to scope all Wiz nodes in the graph "
                        "(the WizTenant node id). Defaults to the hostname of --wiz-graphql-url."
                    ),
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = None,
            wiz_project_ids: Annotated[
                str | None,
                typer.Option(
                    "--wiz-project-ids",
                    help="Comma-separated list of Wiz project IDs to import when project metadata is present.",
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = None,
            wiz_lookback_days: Annotated[
                int | None,
                typer.Option(
                    "--wiz-lookback-days",
                    help=(
                        "Fetch only Wiz issue and finding updates from the last N days. "
                        "When set, Wiz cleanup is skipped so older unchanged records are preserved. "
                        "Omit for a complete sync with cleanup."
                    ),
                    min=1,
                    rich_help_panel=PANEL_WIZ,
                    hidden=PANEL_WIZ not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Orca Security Options
            # =================================================================
            orca_api_endpoint: Annotated[
                str | None,
                typer.Option(
                    "--orca-api-endpoint",
                    help=(
                        "Region-specific Orca Security API origin, without the "
                        "/api path."
                    ),
                    rich_help_panel=PANEL_ORCA,
                    hidden=PANEL_ORCA not in visible_panels,
                ),
            ] = None,
            orca_api_token_env_var: Annotated[
                str,
                typer.Option(
                    "--orca-api-token-env-var",
                    help=(
                        "Environment variable name containing the Orca Security "
                        "API token."
                    ),
                    rich_help_panel=PANEL_ORCA,
                    hidden=PANEL_ORCA not in visible_panels,
                ),
            ] = "ORCASECURITY_API_TOKEN",
            # =================================================================
            # Sweet Security Options
            # =================================================================
            sweet_tenant_id: Annotated[
                str | None,
                typer.Option(
                    "--sweet-tenant-id",
                    help=(
                        "Stable identifier for the Sweet Security tenant, such as "
                        "its name. Required to enable the Sweet module."
                    ),
                    rich_help_panel=PANEL_SWEET,
                    hidden=PANEL_SWEET not in visible_panels,
                ),
            ] = None,
            sweet_api_key_env_var: Annotated[
                str,
                typer.Option(
                    "--sweet-api-key-env-var",
                    help="Environment variable name containing the Sweet Security API key.",
                    rich_help_panel=PANEL_SWEET,
                    hidden=PANEL_SWEET not in visible_panels,
                ),
            ] = "SWEET_API_KEY",
            sweet_api_secret_env_var: Annotated[
                str,
                typer.Option(
                    "--sweet-api-secret-env-var",
                    help="Environment variable name containing the Sweet Security API secret.",
                    rich_help_panel=PANEL_SWEET,
                    hidden=PANEL_SWEET not in visible_panels,
                ),
            ] = "SWEET_API_SECRET",
            sweet_api_url: Annotated[
                str | None,
                typer.Option(
                    "--sweet-api-url",
                    help=(
                        "Sweet Security API origin. Defaults to "
                        "https://eapi.sweet.security."
                    ),
                    rich_help_panel=PANEL_SWEET,
                    hidden=PANEL_SWEET not in visible_panels,
                ),
            ] = None,
            sweet_min_score: Annotated[
                float | None,
                typer.Option(
                    "--sweet-min-score",
                    help=(
                        "Lowest Sweet score, from 0 to 10, of the vulnerabilities to "
                        "sync. Defaults to syncing every active vulnerability."
                    ),
                    min=0,
                    max=10,
                    rich_help_panel=PANEL_SWEET,
                    hidden=PANEL_SWEET not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Keycloak Options
            # =================================================================
            keycloak_client_id: Annotated[
                str | None,
                typer.Option(
                    "--keycloak-client-id",
                    help="Keycloak client ID to sync.",
                    rich_help_panel=PANEL_KEYCLOAK,
                    hidden=PANEL_KEYCLOAK not in visible_panels,
                ),
            ] = None,
            keycloak_client_secret_env_var: Annotated[
                str,
                typer.Option(
                    "--keycloak-client-secret-env-var",
                    help="Environment variable name containing Keycloak client secret.",
                    rich_help_panel=PANEL_KEYCLOAK,
                    hidden=PANEL_KEYCLOAK not in visible_panels,
                ),
            ] = "KEYCLOAK_CLIENT_SECRET",
            keycloak_url: Annotated[
                str | None,
                typer.Option(
                    "--keycloak-url",
                    help="Keycloak base URL.",
                    rich_help_panel=PANEL_KEYCLOAK,
                    hidden=PANEL_KEYCLOAK not in visible_panels,
                ),
            ] = None,
            keycloak_realm: Annotated[
                str,
                typer.Option(
                    "--keycloak-realm",
                    help="Keycloak realm for authentication (all realms will be synced).",
                    rich_help_panel=PANEL_KEYCLOAK,
                    hidden=PANEL_KEYCLOAK not in visible_panels,
                ),
            ] = "master",
            # =================================================================
            # Salesforce Options
            # =================================================================
            salesforce_login_url: Annotated[
                str,
                typer.Option(
                    "--salesforce-login-url",
                    help="Salesforce OAuth login URL (e.g. https://login.salesforce.com or a My Domain URL).",
                    rich_help_panel=PANEL_SALESFORCE,
                    hidden=PANEL_SALESFORCE not in visible_panels,
                ),
            ] = "https://login.salesforce.com",
            salesforce_client_id: Annotated[
                str | None,
                typer.Option(
                    "--salesforce-client-id",
                    help="Salesforce connected app consumer key.",
                    rich_help_panel=PANEL_SALESFORCE,
                    hidden=PANEL_SALESFORCE not in visible_panels,
                ),
            ] = None,
            salesforce_client_secret_env_var: Annotated[
                str,
                typer.Option(
                    "--salesforce-client-secret-env-var",
                    help="Environment variable name containing the Salesforce connected app consumer secret (client credentials flow).",
                    rich_help_panel=PANEL_SALESFORCE,
                    hidden=PANEL_SALESFORCE not in visible_panels,
                ),
            ] = "SALESFORCE_CLIENT_SECRET",
            salesforce_username: Annotated[
                str | None,
                typer.Option(
                    "--salesforce-username",
                    help="Salesforce username to impersonate (JWT bearer flow).",
                    rich_help_panel=PANEL_SALESFORCE,
                    hidden=PANEL_SALESFORCE not in visible_panels,
                ),
            ] = None,
            salesforce_private_key_env_var: Annotated[
                str,
                typer.Option(
                    "--salesforce-private-key-env-var",
                    help="Environment variable name containing the PEM-encoded private key (JWT bearer flow).",
                    rich_help_panel=PANEL_SALESFORCE,
                    hidden=PANEL_SALESFORCE not in visible_panels,
                ),
            ] = "SALESFORCE_PRIVATE_KEY",
            # =================================================================
            # Slack Options
            # =================================================================
            slack_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--slack-token-env-var",
                    help="Environment variable name containing Slack token.",
                    rich_help_panel=PANEL_SLACK,
                    hidden=PANEL_SLACK not in visible_panels,
                ),
            ] = None,
            slack_teams: Annotated[
                str | None,
                typer.Option(
                    "--slack-teams",
                    help="Comma-separated list of Slack Team IDs to sync.",
                    rich_help_panel=PANEL_SLACK,
                    hidden=PANEL_SLACK not in visible_panels,
                ),
            ] = None,
            slack_channels_memberships: Annotated[
                bool,
                typer.Option(
                    "--slack-channels-memberships",
                    help="Pull memberships for Slack channels (can be time consuming).",
                    rich_help_panel=PANEL_SLACK,
                    hidden=PANEL_SLACK not in visible_panels,
                ),
            ] = False,
            # =================================================================
            # Spacelift Options
            # =================================================================
            spacelift_api_endpoint: Annotated[
                str | None,
                typer.Option(
                    "--spacelift-api-endpoint",
                    help="Spacelift GraphQL API endpoint.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = None,
            spacelift_api_token_env_var: Annotated[
                str,
                typer.Option(
                    "--spacelift-api-token-env-var",
                    help="Environment variable name containing Spacelift API token.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = "SPACELIFT_API_TOKEN",
            spacelift_api_key_id_env_var: Annotated[
                str,
                typer.Option(
                    "--spacelift-api-key-id-env-var",
                    help="Environment variable name containing Spacelift API key ID.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = "SPACELIFT_API_KEY_ID",
            spacelift_api_key_secret_env_var: Annotated[
                str,
                typer.Option(
                    "--spacelift-api-key-secret-env-var",
                    help="Environment variable name containing Spacelift API key secret.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = "SPACELIFT_API_KEY_SECRET",
            spacelift_ec2_ownership_aws_profile: Annotated[
                str | None,
                typer.Option(
                    "--spacelift-ec2-ownership-aws-profile",
                    help="AWS profile for fetching EC2 ownership data from S3.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = None,
            spacelift_ec2_ownership_s3_bucket: Annotated[
                str | None,
                typer.Option(
                    "--spacelift-ec2-ownership-s3-bucket",
                    help="S3 bucket for EC2 ownership CloudTrail data.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = None,
            spacelift_ec2_ownership_s3_prefix: Annotated[
                str | None,
                typer.Option(
                    "--spacelift-ec2-ownership-s3-prefix",
                    help="S3 prefix for EC2 ownership CloudTrail data.",
                    rich_help_panel=PANEL_SPACELIFT,
                    hidden=PANEL_SPACELIFT not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # WorkOS Options
            # =================================================================
            workos_apikey_env_var: Annotated[
                str | None,
                typer.Option(
                    "--workos-apikey-env-var",
                    help="Environment variable name containing WorkOS API key.",
                    rich_help_panel=PANEL_WORKOS,
                    hidden=PANEL_WORKOS not in visible_panels,
                ),
            ] = None,
            workos_client_id: Annotated[
                str | None,
                typer.Option(
                    "--workos-client-id",
                    help="WorkOS client ID.",
                    rich_help_panel=PANEL_WORKOS,
                    hidden=PANEL_WORKOS not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # ZITADEL Options
            # =================================================================
            zitadel_url: Annotated[
                str | None,
                typer.Option(
                    "--zitadel-url",
                    help="ZITADEL instance base URL, e.g. https://auth.example.com.",
                    rich_help_panel=PANEL_ZITADEL,
                    hidden=PANEL_ZITADEL not in visible_panels,
                ),
            ] = None,
            zitadel_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--zitadel-token-env-var",
                    help="Environment variable name containing a ZITADEL service user personal access token.",
                    rich_help_panel=PANEL_ZITADEL,
                    hidden=PANEL_ZITADEL not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Vercel Options
            # =================================================================
            vercel_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--vercel-token-env-var",
                    help="Environment variable name containing Vercel API token.",
                    rich_help_panel=PANEL_VERCEL,
                    hidden=PANEL_VERCEL not in visible_panels,
                ),
            ] = None,
            vercel_team_id: Annotated[
                str | None,
                typer.Option(
                    "--vercel-team-id",
                    help="Vercel team ID to sync.",
                    rich_help_panel=PANEL_VERCEL,
                    hidden=PANEL_VERCEL not in visible_panels,
                ),
            ] = None,
            vercel_base_url: Annotated[
                str,
                typer.Option(
                    "--vercel-base-url",
                    help="Vercel API base URL.",
                    rich_help_panel=PANEL_VERCEL,
                    hidden=PANEL_VERCEL not in visible_panels,
                ),
            ] = "https://api.vercel.com",
            # =================================================================
            # Supabase Options
            # =================================================================
            supabase_access_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--supabase-access-token-env-var",
                    help="Environment variable name containing a Supabase personal access token.",
                    rich_help_panel=PANEL_SUPABASE,
                    hidden=PANEL_SUPABASE not in visible_panels,
                ),
            ] = None,
            supabase_organizations: Annotated[
                str | None,
                typer.Option(
                    "--supabase-organizations",
                    help=(
                        "Comma-separated list of Supabase organization slugs to sync. "
                        "Defaults to every organization the access token can see."
                    ),
                    rich_help_panel=PANEL_SUPABASE,
                    hidden=PANEL_SUPABASE not in visible_panels,
                ),
            ] = None,
            supabase_base_url: Annotated[
                str,
                typer.Option(
                    "--supabase-base-url",
                    help="Supabase Management API base URL.",
                    rich_help_panel=PANEL_SUPABASE,
                    hidden=PANEL_SUPABASE not in visible_panels,
                ),
            ] = "https://api.supabase.com",
            # =================================================================
            # Neon Options
            # =================================================================
            neon_api_key_env_var: Annotated[
                str | None,
                typer.Option(
                    "--neon-api-key-env-var",
                    help="Environment variable name containing a Neon API key (personal or organization).",
                    rich_help_panel=PANEL_NEON,
                    hidden=PANEL_NEON not in visible_panels,
                ),
            ] = None,
            neon_org_ids: Annotated[
                str | None,
                typer.Option(
                    "--neon-org-ids",
                    help=(
                        "Comma-separated list of Neon organization IDs to sync. "
                        "Required with an organization API key. Defaults to every "
                        "organization a personal API key's user belongs to."
                    ),
                    rich_help_panel=PANEL_NEON,
                    hidden=PANEL_NEON not in visible_panels,
                ),
            ] = None,
            neon_base_url: Annotated[
                str,
                typer.Option(
                    "--neon-base-url",
                    help="Neon API base URL.",
                    rich_help_panel=PANEL_NEON,
                    hidden=PANEL_NEON not in visible_panels,
                ),
            ] = "https://console.neon.tech/api/v2",
            # =================================================================
            # Railway Options
            # =================================================================
            railway_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--railway-token-env-var",
                    help="Environment variable name containing a Railway account or workspace API token.",
                    rich_help_panel=PANEL_RAILWAY,
                    hidden=PANEL_RAILWAY not in visible_panels,
                ),
            ] = None,
            railway_workspace_id: Annotated[
                str | None,
                typer.Option(
                    "--railway-workspace-id",
                    help="Railway workspace ID to sync. If unset, every workspace visible to the token is synced.",
                    rich_help_panel=PANEL_RAILWAY,
                    hidden=PANEL_RAILWAY not in visible_panels,
                ),
            ] = None,
            railway_base_url: Annotated[
                str,
                typer.Option(
                    "--railway-base-url",
                    help="Railway GraphQL API base URL.",
                    rich_help_panel=PANEL_RAILWAY,
                    hidden=PANEL_RAILWAY not in visible_panels,
                ),
            ] = "https://backboard.railway.com/graphql/v2",
            # =================================================================
            # Netlify Options
            # =================================================================
            netlify_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--netlify-token-env-var",
                    help="Environment variable name containing a Netlify personal access token.",
                    rich_help_panel=PANEL_NETLIFY,
                    hidden=PANEL_NETLIFY not in visible_panels,
                ),
            ] = None,
            netlify_account_slug: Annotated[
                str | None,
                typer.Option(
                    "--netlify-account-slug",
                    help="Netlify team slug to sync. Required for the Netlify module.",
                    rich_help_panel=PANEL_NETLIFY,
                    hidden=PANEL_NETLIFY not in visible_panels,
                ),
            ] = None,
            netlify_base_url: Annotated[
                str,
                typer.Option(
                    "--netlify-base-url",
                    help="Netlify API base URL.",
                    rich_help_panel=PANEL_NETLIFY,
                    hidden=PANEL_NETLIFY not in visible_panels,
                ),
            ] = "https://api.netlify.com/api/v1",
            # =================================================================
            # CircleCI Options
            # =================================================================
            circleci_token_env_var: Annotated[
                str | None,
                typer.Option(
                    "--circleci-token-env-var",
                    help="Environment variable name containing a CircleCI personal API token.",
                    rich_help_panel=PANEL_CIRCLECI,
                    hidden=PANEL_CIRCLECI not in visible_panels,
                ),
            ] = None,
            circleci_base_url: Annotated[
                str,
                typer.Option(
                    "--circleci-base-url",
                    help="CircleCI API v2 base URL.",
                    rich_help_panel=PANEL_CIRCLECI,
                    hidden=PANEL_CIRCLECI not in visible_panels,
                ),
            ] = "https://circleci.com/api/v2",
            circleci_project_slugs: Annotated[
                str | None,
                typer.Option(
                    "--circleci-project-slugs",
                    help=(
                        "Comma-separated CircleCI project slugs (e.g. gh/org/repo) to sync "
                        "in addition to those auto-discovered from each org's pipeline feed. "
                        "Use this for projects with no recent pipeline activity, which the "
                        "feed will not surface."
                    ),
                    rich_help_panel=PANEL_CIRCLECI,
                    hidden=PANEL_CIRCLECI not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # Modal Options
            # =================================================================
            modal_token_id: Annotated[
                str | None,
                typer.Option(
                    "--modal-token-id",
                    help=(
                        "Modal API token id (ak-...). The workspace to sync is derived "
                        "from the token itself."
                    ),
                    rich_help_panel=PANEL_MODAL,
                    hidden=PANEL_MODAL not in visible_panels,
                ),
            ] = None,
            modal_token_secret_env_var: Annotated[
                str | None,
                typer.Option(
                    "--modal-token-secret-env-var",
                    help="Environment variable name containing the Modal API token secret (as-...).",
                    rich_help_panel=PANEL_MODAL,
                    hidden=PANEL_MODAL not in visible_panels,
                ),
            ] = None,
            modal_environments: Annotated[
                str | None,
                typer.Option(
                    "--modal-environments",
                    help=(
                        "Comma-separated Modal environment names to sync. Defaults to every "
                        "environment in the workspace. Environments outside this list are "
                        "still inventoried as nodes, but their contents are not refreshed."
                    ),
                    rich_help_panel=PANEL_MODAL,
                    hidden=PANEL_MODAL not in visible_panels,
                ),
            ] = None,
            # =================================================================
            # StatsD Metrics Options
            # =================================================================
            statsd_enabled: Annotated[
                bool,
                typer.Option(
                    "--statsd-enabled",
                    help="Enable sending metrics using statsd.",
                    rich_help_panel=PANEL_STATSD,
                ),
            ] = False,
            statsd_prefix: Annotated[
                str,
                typer.Option(
                    "--statsd-prefix",
                    help="Prefix for statsd metrics.",
                    rich_help_panel=PANEL_STATSD,
                ),
            ] = "",
            statsd_host: Annotated[
                str,
                typer.Option(
                    "--statsd-host",
                    help="StatsD server IP address.",
                    rich_help_panel=PANEL_STATSD,
                ),
            ] = "127.0.0.1",
            statsd_port: Annotated[
                int,
                typer.Option(
                    "--statsd-port",
                    help="StatsD server port.",
                    rich_help_panel=PANEL_STATSD,
                ),
            ] = 8125,
            # =================================================================
            # Analysis Options
            # =================================================================
            analysis_job_directory: Annotated[
                str | None,
                typer.Option(
                    "--analysis-job-directory",
                    help="Path to directory containing analysis jobs to run at sync conclusion.",
                    rich_help_panel=PANEL_ANALYSIS,
                ),
            ] = None,
        ) -> None:
            """
            Run cartography sync to pull infrastructure data into Neo4j.

            This command pulls configuration data from multiple sources, loads it
            into Neo4j, and runs arbitrary enrichment and analysis on that data.
            """
            # Configure logging based on verbosity
            if verbose:
                logging.getLogger("cartography").setLevel(logging.DEBUG)
            elif quiet:
                logging.getLogger("cartography").setLevel(logging.WARNING)
            else:
                logging.getLogger("cartography").setLevel(logging.INFO)

            if log_timestamps:
                _apply_timestamp_log_format()

            logger.debug("Launching cartography with CLI configuration")

            # Handle Neo4j password
            neo4j_password = None
            if neo4j_user:
                if neo4j_password_prompt:
                    logger.info(
                        "Reading password for Neo4j user '%s' interactively.",
                        neo4j_user,
                    )
                    neo4j_password = getpass.getpass()
                elif neo4j_password_env_var:
                    logger.debug(
                        "Reading password for Neo4j user '%s' from environment variable '%s'.",
                        neo4j_user,
                        neo4j_password_env_var,
                    )
                    neo4j_password = os.environ.get(neo4j_password_env_var)
                if not neo4j_password:
                    logger.warning(
                        "Neo4j username was provided but a password could not be found.",
                    )

            # Load sync helpers lazily so --help/--version don't import all intel modules.
            import cartography.sync

            # Update sync if selected_modules specified
            sync = cli_instance.sync
            if selected_modules:
                sync = cartography.sync.build_sync(selected_modules)
            elif sync is None:
                sync = cartography.sync.build_default_sync()

            # Validate AWS options
            if aws_requested_syncs:
                from cartography.intel.aws.util.common import (
                    parse_and_validate_aws_requested_syncs,
                )

                parse_and_validate_aws_requested_syncs(aws_requested_syncs)
            if aws_regions:
                from cartography.intel.aws.util.common import (
                    parse_and_validate_aws_regions,
                )

                parse_and_validate_aws_regions(aws_regions)
            if aws_organization_account_ids:
                from cartography.intel.aws.util.common import (
                    parse_and_validate_aws_account_ids,
                )

                parse_and_validate_aws_account_ids(aws_organization_account_ids)

            # Validate GCP options
            if gcp_requested_syncs:
                from cartography.intel.gcp.util import (
                    parse_and_validate_gcp_requested_syncs,
                )

                parse_and_validate_gcp_requested_syncs(gcp_requested_syncs)

            # Validate Azure options
            if azure_requested_syncs:
                from cartography.intel.azure.util.common import (
                    parse_and_validate_azure_requested_syncs,
                )

                parse_and_validate_azure_requested_syncs(azure_requested_syncs)

            # Validate Microsoft options
            if microsoft_requested_syncs:
                from cartography.intel.microsoft.util import (
                    parse_and_validate_microsoft_requested_syncs,
                )

                parse_and_validate_microsoft_requested_syncs(microsoft_requested_syncs)

            # Read Azure client secret
            azure_client_secret = None
            if azure_sp_auth and azure_client_secret_env_var:
                logger.debug(
                    "Reading Client Secret for Azure from environment variable %s",
                    azure_client_secret_env_var,
                )
                azure_client_secret = os.environ.get(azure_client_secret_env_var)

            azure_access_token = None
            if azure_access_token_env_var:
                if azure_sp_auth:
                    raise typer.BadParameter(
                        "--azure-access-token-env-var cannot be combined with "
                        "--azure-sp-auth.",
                    )
                azure_access_token = _read_access_token_env_var(
                    "Azure", azure_access_token_env_var
                )

            microsoft_access_token = None
            if microsoft_access_token_env_var:
                microsoft_access_token = _read_access_token_env_var(
                    "Microsoft", microsoft_access_token_env_var
                )
                microsoft_delegated_auth = True

            (
                microsoft_tenant_id,
                microsoft_client_id,
                microsoft_client_secret_env_var,
            ) = _resolve_microsoft_credential_options(
                microsoft_delegated_auth=microsoft_delegated_auth,
                microsoft_tenant_id=microsoft_tenant_id,
                microsoft_client_id=microsoft_client_id,
                microsoft_client_secret_env_var=microsoft_client_secret_env_var,
                entra_tenant_id=entra_tenant_id,
                entra_client_id=entra_client_id,
                entra_client_secret_env_var=entra_client_secret_env_var,
            )

            # Read Microsoft client secret
            microsoft_client_secret = None
            if (
                microsoft_tenant_id
                and microsoft_client_id
                and microsoft_client_secret_env_var
            ):
                logger.debug(
                    "Reading Client Secret for Microsoft from environment variable %s",
                    microsoft_client_secret_env_var,
                )
                microsoft_client_secret = os.environ.get(
                    microsoft_client_secret_env_var
                )

            # Read Okta API key
            okta_api_key = None
            if okta_org_id and okta_api_key_env_var:
                logger.debug(
                    "Reading API key for Okta from environment variable %s",
                    okta_api_key_env_var,
                )
                okta_api_key = os.environ.get(okta_api_key_env_var)
            okta_private_key = None
            if bool(okta_client_id) != bool(okta_private_key_env_var):
                raise typer.BadParameter(
                    "--okta-client-id and --okta-private-key-env-var must be set "
                    "together.",
                )
            if okta_client_id and not okta_org_id:
                raise typer.BadParameter(
                    "--okta-client-id requires --okta-org-id.",
                )
            if okta_private_key_env_var:
                okta_private_key = _read_access_token_env_var(
                    "Okta",
                    okta_private_key_env_var,
                )

            # Read GitHub config
            github_config = None
            if github_config_env_var:
                logger.debug(
                    "Reading config for GitHub from environment variable %s",
                    github_config_env_var,
                )
                github_config = os.environ.get(github_config_env_var)

            # Read Notion config
            notion_config = None
            if notion_config_env_var:
                logger.debug(
                    "Reading config for Notion from environment variable %s",
                    notion_config_env_var,
                )
                notion_config = os.environ.get(notion_config_env_var)

            # Read DigitalOcean token
            digitalocean_token = None
            if digitalocean_token_env_var:
                logger.debug(
                    "Reading token for DigitalOcean from environment variable %s",
                    digitalocean_token_env_var,
                )
                digitalocean_token = os.environ.get(digitalocean_token_env_var)

            # Read Jamf password
            jamf_password = None
            if jamf_base_uri:
                if jamf_user and jamf_password_env_var:
                    logger.debug(
                        "Reading password for Jamf from environment variable %s",
                        jamf_password_env_var,
                    )
                    jamf_password = os.environ.get(jamf_password_env_var)
                if not jamf_user:
                    logger.warning("A Jamf base URI was provided but a user was not.")
                if jamf_user and not jamf_password:
                    logger.warning("A Jamf password could not be found.")

            # Read Harbor password
            harbor_password = None
            if harbor_url and harbor_password_env_var:
                logger.debug(
                    "Reading Harbor password from environment variable %s",
                    harbor_password_env_var,
                )
                harbor_password = os.environ.get(harbor_password_env_var)
                if not harbor_password:
                    logger.warning("A Harbor password could not be found.")

            # Read OCI registry password
            oci_registry_password = None
            if oci_registry_url and oci_registry_password_env_var:
                logger.debug(
                    "Reading OCI registry password from environment variable %s",
                    oci_registry_password_env_var,
                )
                oci_registry_password = os.environ.get(oci_registry_password_env_var)
                if not oci_registry_password:
                    logger.warning("An OCI registry password could not be found.")

            # Read Kandji token
            kandji_token = None
            if kandji_base_uri:
                if kandji_token_env_var:
                    logger.debug(
                        "Reading Kandji API token from environment variable %s",
                        kandji_token_env_var,
                    )
                    kandji_token = os.environ.get(kandji_token_env_var)
                elif os.environ.get("KANDJI_TOKEN"):
                    logger.debug(
                        "Reading Kandji API token from environment variable KANDJI_TOKEN",
                    )
                    kandji_token = os.environ.get("KANDJI_TOKEN")
                else:
                    logger.warning(
                        "A Kandji base URI was provided but a token was not."
                    )

            # Read Miradore API key
            miradore_api_key = None
            if miradore_site_name:
                if miradore_api_key_env_var:
                    logger.debug(
                        "Reading Miradore API key from environment variable %s",
                        miradore_api_key_env_var,
                    )
                    miradore_api_key = os.environ.get(miradore_api_key_env_var)
                elif os.environ.get("MIRADORE_API_KEY"):
                    logger.debug(
                        "Reading Miradore API key from environment variable MIRADORE_API_KEY",
                    )
                    miradore_api_key = os.environ.get("MIRADORE_API_KEY")
                else:
                    logger.warning(
                        "A Miradore site name was provided but an API key was not."
                    )

            huntress_api_key = None
            if huntress_api_key_env_var:
                logger.debug(
                    "Reading Huntress API key from environment variable %s",
                    huntress_api_key_env_var,
                )
                huntress_api_key = os.environ.get(huntress_api_key_env_var)
            elif os.environ.get("HUNTRESS_API_KEY"):
                logger.debug(
                    "Reading Huntress API key from environment variable HUNTRESS_API_KEY",
                )
                huntress_api_key = os.environ.get("HUNTRESS_API_KEY")

            huntress_api_secret = None
            if huntress_api_secret_env_var:
                logger.debug(
                    "Reading Huntress API secret from environment variable %s",
                    huntress_api_secret_env_var,
                )
                huntress_api_secret = os.environ.get(huntress_api_secret_env_var)
            elif os.environ.get("HUNTRESS_API_SECRET"):
                logger.debug(
                    "Reading Huntress API secret from environment variable HUNTRESS_API_SECRET",
                )
                huntress_api_secret = os.environ.get("HUNTRESS_API_SECRET")

            # Both halves of the basic auth pair are needed. Warn when only one turned up,
            # otherwise the module would silently skip itself and look like a no-op.
            if bool(huntress_api_key) != bool(huntress_api_secret):
                logger.warning(
                    "A Huntress API key or secret was provided but not both; "
                    "the Huntress module will be skipped.",
                )

            if statsd_enabled:
                logger.debug(
                    "statsd enabled. Sending metrics to server %s:%d. Metrics have prefix '%s'.",
                    statsd_host,
                    statsd_port,
                    statsd_prefix,
                )

            # Read PagerDuty API key
            pagerduty_api_key = None
            if pagerduty_api_key_env_var:
                logger.debug(
                    "Reading API key for PagerDuty from environment variable %s",
                    pagerduty_api_key_env_var,
                )
                pagerduty_api_key = os.environ.get(pagerduty_api_key_env_var)

            opsgenie_api_key = None
            if opsgenie_api_key_env_var:
                logger.debug(
                    "Reading API key for Opsgenie from environment variable %s",
                    opsgenie_api_key_env_var,
                )
                opsgenie_api_key = os.environ.get(opsgenie_api_key_env_var)

            # Read CrowdStrike credentials
            crowdstrike_client_id = None
            if crowdstrike_client_id_env_var:
                logger.debug(
                    "Reading client ID for CrowdStrike from environment variable %s",
                    crowdstrike_client_id_env_var,
                )
                crowdstrike_client_id = os.environ.get(crowdstrike_client_id_env_var)

            crowdstrike_client_secret = None
            if crowdstrike_client_secret_env_var:
                logger.debug(
                    "Reading client secret for CrowdStrike from environment variable %s",
                    crowdstrike_client_secret_env_var,
                )
                crowdstrike_client_secret = os.environ.get(
                    crowdstrike_client_secret_env_var
                )

            # Read GSuite config
            gsuite_config = None
            if gsuite_tokens_env_var:
                logger.debug(
                    "Reading config for GSuite from environment variable %s",
                    gsuite_tokens_env_var,
                )
                gsuite_config = os.environ.get(gsuite_tokens_env_var)

            # Read Google Workspace config
            googleworkspace_config = None
            if googleworkspace_tokens_env_var:
                logger.debug(
                    "Reading config for Google Workspace from environment variable %s",
                    googleworkspace_tokens_env_var,
                )
                googleworkspace_config = os.environ.get(googleworkspace_tokens_env_var)

            # Read JumpCloud API key
            jumpcloud_api_key = None
            if jumpcloud_api_key_env_var:
                logger.debug(
                    "Reading API key for JumpCloud from environment variable %s",
                    jumpcloud_api_key_env_var,
                )
                jumpcloud_api_key = os.environ.get(jumpcloud_api_key_env_var)

            # Read Socket.dev token
            socketdev_token = None
            if socketdev_token_env_var:
                logger.debug(
                    "Reading Socket.dev API token from environment variable %s",
                    socketdev_token_env_var,
                )
                socketdev_token = os.environ.get(socketdev_token_env_var)

            # Read LastPass credentials
            lastpass_cid = None
            if lastpass_cid_env_var:
                logger.debug(
                    "Reading CID for LastPass from environment variable %s",
                    lastpass_cid_env_var,
                )
                lastpass_cid = os.environ.get(lastpass_cid_env_var)

            lastpass_provhash = None
            if lastpass_provhash_env_var:
                logger.debug(
                    "Reading provhash for LastPass from environment variable %s",
                    lastpass_provhash_env_var,
                )
                lastpass_provhash = os.environ.get(lastpass_provhash_env_var)

            # Read BigFix password
            bigfix_password = None
            if bigfix_username and bigfix_password_env_var and bigfix_root_url:
                logger.debug(
                    "Reading BigFix password from environment variable %s",
                    bigfix_password_env_var,
                )
                bigfix_password = os.environ.get(bigfix_password_env_var)

            # Read Duo credentials
            duo_api_key = None
            duo_api_secret = None
            if duo_api_key_env_var and duo_api_secret_env_var and duo_api_hostname:
                logger.debug(
                    "Reading Duo credentials from environment variables %s, %s",
                    duo_api_key_env_var,
                    duo_api_secret_env_var,
                )
                duo_api_key = os.environ.get(duo_api_key_env_var)
                duo_api_secret = os.environ.get(duo_api_secret_env_var)

            # Read GitLab token
            gitlab_token = None
            if gitlab_url and gitlab_token_env_var:
                logger.debug(
                    "Reading GitLab token from environment variable %s",
                    gitlab_token_env_var,
                )
                gitlab_token = os.environ.get(gitlab_token_env_var)

            # Read Bitbucket credentials
            bitbucket_token = None
            if bitbucket_token_env_var:
                logger.debug(
                    "Reading Bitbucket token from environment variable %s",
                    bitbucket_token_env_var,
                )
                bitbucket_token = os.environ.get(bitbucket_token_env_var)
            bitbucket_oauth_client_secret = None
            if bitbucket_oauth_client_secret_env_var:
                bitbucket_oauth_client_secret = os.environ.get(
                    bitbucket_oauth_client_secret_env_var
                )
            bitbucket_oauth_refresh_token = None
            if bitbucket_oauth_refresh_token_env_var:
                bitbucket_oauth_refresh_token = os.environ.get(
                    bitbucket_oauth_refresh_token_env_var
                )

            # Read Workday password
            workday_api_password = None
            if workday_api_url and workday_api_login and workday_api_password_env_var:
                logger.debug(
                    "Reading Workday API password from environment variable %s",
                    workday_api_password_env_var,
                )
                workday_api_password = os.environ.get(workday_api_password_env_var)

            # Read Semgrep token
            semgrep_app_token = None
            if semgrep_app_token_env_var:
                logger.debug(
                    "Reading Semgrep app token from environment variable %s",
                    semgrep_app_token_env_var,
                )
                semgrep_app_token = os.environ.get(semgrep_app_token_env_var)

            if semgrep_dependency_ecosystems:
                from cartography.intel.semgrep.dependencies import (
                    parse_and_validate_semgrep_ecosystems,
                )

                parse_and_validate_semgrep_ecosystems(semgrep_dependency_ecosystems)

            # Read CVE API key
            cve_api_key = None
            if cve_api_key_env_var:
                logger.debug(
                    "Reading CVE API key from environment variable %s",
                    cve_api_key_env_var,
                )
                cve_api_key = os.environ.get(cve_api_key_env_var)

            # Read CVE Metadata NIST API key
            cve_metadata_nist_api_key = None
            if cve_metadata_nist_api_key_env_var:
                logger.debug(
                    "Reading CVE Metadata NIST API key from environment variable %s",
                    cve_metadata_nist_api_key_env_var,
                )
                cve_metadata_nist_api_key = os.environ.get(
                    cve_metadata_nist_api_key_env_var,
                )

            # Read SnipeIT token
            snipeit_token = None
            if snipeit_base_uri:
                if snipeit_token_env_var:
                    logger.debug(
                        "Reading SnipeIT API token from environment variable %s",
                        snipeit_token_env_var,
                    )
                    snipeit_token = os.environ.get(snipeit_token_env_var)
                elif os.environ.get("SNIPEIT_TOKEN"):
                    logger.debug(
                        "Reading SnipeIT API token from environment variable SNIPEIT_TOKEN",
                    )
                    snipeit_token = os.environ.get("SNIPEIT_TOKEN")
                else:
                    logger.warning(
                        "A SnipeIT base URI was provided but a token was not."
                    )

            # Read Tailscale token
            tailscale_token = None
            if tailscale_token_env_var:
                logger.debug(
                    "Reading Tailscale API token from environment variable %s",
                    tailscale_token_env_var,
                )
                tailscale_token = os.environ.get(tailscale_token_env_var)

            # Read Tailscale OAuth client credentials
            tailscale_oauth_client_id = None
            if tailscale_oauth_client_id_env_var:
                tailscale_oauth_client_id = os.environ.get(
                    tailscale_oauth_client_id_env_var,
                )
            tailscale_oauth_client_secret = None
            if tailscale_oauth_client_secret_env_var:
                tailscale_oauth_client_secret = os.environ.get(
                    tailscale_oauth_client_secret_env_var,
                )

            # Read Vercel token
            vercel_token = None
            if vercel_token_env_var:
                logger.debug(
                    "Reading Vercel API token from environment variable %s",
                    vercel_token_env_var,
                )
                vercel_token = os.environ.get(vercel_token_env_var)

            # Read Supabase access token
            supabase_access_token = None
            if supabase_access_token_env_var:
                logger.debug(
                    "Reading Supabase access token from environment variable %s",
                    supabase_access_token_env_var,
                )
                supabase_access_token = os.environ.get(supabase_access_token_env_var)

            # Read Neon API key
            neon_api_key = None
            if neon_api_key_env_var:
                logger.debug(
                    "Reading Neon API key from environment variable %s",
                    neon_api_key_env_var,
                )
                neon_api_key = os.environ.get(neon_api_key_env_var)
            # Read Railway token
            railway_token = None
            if railway_token_env_var:
                logger.debug(
                    "Reading Railway API token from environment variable %s",
                    railway_token_env_var,
                )
                railway_token = os.environ.get(railway_token_env_var)

            # Read Netlify token
            netlify_token = None
            if netlify_token_env_var:
                logger.debug(
                    "Reading Netlify API token from environment variable %s",
                    netlify_token_env_var,
                )
                netlify_token = os.environ.get(netlify_token_env_var)

            # Read CircleCI token
            circleci_token = None
            if circleci_token_env_var:
                logger.debug(
                    "Reading CircleCI API token from environment variable %s",
                    circleci_token_env_var,
                )
                circleci_token = os.environ.get(circleci_token_env_var)
            circleci_project_slug_list = (
                [s.strip() for s in circleci_project_slugs.split(",") if s.strip()]
                if circleci_project_slugs
                else None
            )

            # Read Modal token secret
            modal_token_secret = None
            if modal_token_secret_env_var:
                # Read the secret whenever the env-var flag is set, even if
                # --modal-token-id is missing, so the module entry's guard sees the
                # asymmetric configuration and fails loudly instead of silently skipping.
                logger.debug(
                    "Reading Modal token secret from environment variable %s",
                    modal_token_secret_env_var,
                )
                modal_token_secret = os.environ.get(modal_token_secret_env_var)
            modal_environment_list = (
                [e.strip() for e in modal_environments.split(",") if e.strip()]
                if modal_environments
                else None
            )

            # Read Cloudflare token
            cloudflare_token = None
            if cloudflare_token_env_var:
                logger.debug(
                    "Reading Cloudflare API key from environment variable %s",
                    cloudflare_token_env_var,
                )
                cloudflare_token = os.environ.get(cloudflare_token_env_var)

            # Read OpenAI API key
            openai_apikey = None
            if openai_apikey_env_var:
                logger.debug(
                    "Reading OpenAI API key from environment variable %s",
                    openai_apikey_env_var,
                )
                openai_apikey = os.environ.get(openai_apikey_env_var)

            # Read Anthropic API key
            anthropic_apikey = None
            if anthropic_apikey_env_var:
                logger.debug(
                    "Reading Anthropic API key from environment variable %s",
                    anthropic_apikey_env_var,
                )
                anthropic_apikey = os.environ.get(anthropic_apikey_env_var)
            anthropic_compliance_apikey = None
            if anthropic_compliance_apikey_env_var:
                logger.debug(
                    "Reading Anthropic Compliance Access Key from environment variable %s",
                    anthropic_compliance_apikey_env_var,
                )
                anthropic_compliance_apikey = os.environ.get(
                    anthropic_compliance_apikey_env_var
                )

            # Read Fireworks AI API key
            fireworks_apikey = None
            if fireworks_apikey_env_var:
                logger.debug(
                    "Reading Fireworks AI API key from environment variable %s",
                    fireworks_apikey_env_var,
                )
                fireworks_apikey = os.environ.get(fireworks_apikey_env_var)

            hex_api_token = (
                _read_access_token_env_var("Hex", hex_api_token_env_var)
                if hex_api_token_env_var
                else None
            )
            fivetran_api_key = (
                os.environ.get(fivetran_api_key_env_var)
                if fivetran_api_key_env_var
                else None
            )
            fivetran_api_secret = (
                os.environ.get(fivetran_api_secret_env_var)
                if fivetran_api_secret_env_var
                else None
            )

            # Read Pylon API token
            pylon_api_token = None
            if pylon_api_token_env_var:
                logger.debug(
                    "Reading Pylon API token from environment variable %s",
                    pylon_api_token_env_var,
                )
                pylon_api_token = os.environ.get(pylon_api_token_env_var)

            # Read Baseten API key
            baseten_api_key = None
            if baseten_api_key_env_var:
                logger.debug(
                    "Reading Baseten API key from environment variable %s",
                    baseten_api_key_env_var,
                )
                baseten_api_key = os.environ.get(baseten_api_key_env_var)

            # Read Sentry token
            sentry_token = None
            if sentry_token_env_var:
                logger.debug(
                    "Reading Sentry token from environment variable %s",
                    sentry_token_env_var,
                )
                sentry_token = os.environ.get(sentry_token_env_var)

            # Read Subimage credentials
            subimage_client_id = None
            if subimage_client_id_env_var:
                logger.debug(
                    "Reading Subimage client ID from environment variable %s",
                    subimage_client_id_env_var,
                )
                subimage_client_id = os.environ.get(subimage_client_id_env_var)

            subimage_client_secret = None
            if subimage_client_secret_env_var:
                logger.debug(
                    "Reading Subimage client secret from environment variable %s",
                    subimage_client_secret_env_var,
                )
                subimage_client_secret = os.environ.get(subimage_client_secret_env_var)

            # Read Airbyte client secret
            airbyte_client_secret = None
            if airbyte_client_id and airbyte_client_secret_env_var:
                logger.debug(
                    "Reading Airbyte client secret from environment variable %s",
                    airbyte_client_secret_env_var,
                )
                airbyte_client_secret = os.environ.get(airbyte_client_secret_env_var)

            # Read LangSmith personal access token
            langsmith_pat = None
            if langsmith_pat_env_var:
                logger.debug(
                    "Reading LangSmith personal access token from environment variable %s",
                    langsmith_pat_env_var,
                )
                langsmith_pat = os.environ.get(langsmith_pat_env_var)

            # Read Datadog credentials
            datadog_api_key = (
                _read_access_token_env_var("Datadog", datadog_api_key_env_var)
                if datadog_api_key_env_var
                else None
            )
            datadog_app_key = (
                _read_access_token_env_var("Datadog", datadog_app_key_env_var)
                if datadog_app_key_env_var
                else None
            )

            # Read Databricks credentials
            databricks_token = None
            if databricks_token_env_var:
                logger.debug(
                    "Reading Databricks PAT from environment variable %s",
                    databricks_token_env_var,
                )
                databricks_token = os.environ.get(databricks_token_env_var)
            databricks_client_secret = None
            if databricks_client_secret_env_var:
                # Read the secret whenever the env-var flag is set, even if
                # --databricks-client-id is missing, so the module entry's
                # partial-OAuth guard sees the asymmetric configuration and
                # fails loudly instead of silently skipping ingestion.
                logger.debug(
                    "Reading Databricks OAuth M2M secret from environment variable %s",
                    databricks_client_secret_env_var,
                )
                databricks_client_secret = os.environ.get(
                    databricks_client_secret_env_var,
                )
            databricks_azure_client_secret = None
            if databricks_azure_client_secret_env_var:
                logger.debug(
                    "Reading Databricks Entra ID client secret from environment variable %s",
                    databricks_azure_client_secret_env_var,
                )
                databricks_azure_client_secret = os.environ.get(
                    databricks_azure_client_secret_env_var,
                )
            databricks_account_client_secret = None
            if databricks_account_client_secret_env_var:
                # Read the secret whenever the env-var flag is set, even if
                # --databricks-account-client-id is missing, so the module
                # entry's partial-OAuth guard sees the asymmetric configuration
                # and fails loudly instead of silently skipping the account API.
                logger.debug(
                    "Reading Databricks account OAuth M2M secret from environment variable %s",
                    databricks_account_client_secret_env_var,
                )
                databricks_account_client_secret = os.environ.get(
                    databricks_account_client_secret_env_var,
                )

            resolved_bbot_source = _resolve_report_source_option(
                module="bbot",
                source=bbot_source,
                local_path=None,
                s3_bucket=None,
                s3_prefix=None,
            )
            resolved_bloodhound_source = _resolve_report_source_option(
                module="bloodhound",
                source=bloodhound_source,
                local_path=None,
                s3_bucket=None,
                s3_prefix=None,
            )
            zendesk_oauth_token = None
            if zendesk_oauth_token_env_var:
                zendesk_oauth_token = os.environ.get(zendesk_oauth_token_env_var)
            snowflake_pat = None
            if snowflake_pat_env_var:
                logger.debug(
                    "Reading Snowflake programmatic access token from environment variable %s",
                    snowflake_pat_env_var,
                )
                snowflake_pat = os.environ.get(snowflake_pat_env_var)
            snowflake_private_key = None
            if snowflake_private_key_env_var:
                # Read the key whenever the env-var flag is set, even if the
                # passphrase is missing, so the module entry's credential guard
                # sees the asymmetric configuration and fails loudly instead of
                # silently skipping ingestion.
                logger.debug(
                    "Reading Snowflake private key from environment variable %s",
                    snowflake_private_key_env_var,
                )
                snowflake_private_key = os.environ.get(snowflake_private_key_env_var)
            snowflake_private_key_passphrase = None
            if snowflake_private_key_passphrase_env_var:
                logger.debug(
                    "Reading Snowflake private key passphrase from environment variable %s",
                    snowflake_private_key_passphrase_env_var,
                )
                snowflake_private_key_passphrase = os.environ.get(
                    snowflake_private_key_passphrase_env_var,
                )

            resolved_docker_scout_source = _resolve_report_source_option(
                module="docker_scout",
                source=docker_scout_source,
                local_path=docker_scout_results_dir,
                s3_bucket=docker_scout_s3_bucket,
                s3_prefix=docker_scout_s3_prefix,
            )
            resolved_trivy_source = _resolve_report_source_option(
                module="trivy",
                source=trivy_source,
                local_path=trivy_results_dir,
                s3_bucket=trivy_s3_bucket,
                s3_prefix=trivy_s3_prefix,
            )
            resolved_syft_source = _resolve_report_source_option(
                module="syft",
                source=syft_source,
                local_path=syft_results_dir,
                s3_bucket=syft_s3_bucket,
                s3_prefix=syft_s3_prefix,
            )
            resolved_aibom_source = _resolve_report_source_option(
                module="aibom",
                source=aibom_source,
                local_path=aibom_results_dir,
                s3_bucket=aibom_s3_bucket,
                s3_prefix=aibom_s3_prefix,
            )

            if resolved_bbot_source:
                logger.debug("BBOT source: %s", resolved_bbot_source)
            if resolved_bloodhound_source:
                logger.debug("BloodHound source: %s", resolved_bloodhound_source)
            if resolved_docker_scout_source:
                logger.debug("Docker Scout source: %s", resolved_docker_scout_source)
            if resolved_trivy_source:
                logger.debug("Trivy source: %s", resolved_trivy_source)
            if resolved_syft_source:
                logger.debug("Syft source: %s", resolved_syft_source)
            if resolved_aibom_source:
                logger.debug("AIBOM source: %s", resolved_aibom_source)
            # Read Scaleway secret key
            scaleway_secret_key = None
            if scaleway_secret_key_env_var:
                logger.debug(
                    "Reading Scaleway secret key from environment variable %s",
                    scaleway_secret_key_env_var,
                )
                scaleway_secret_key = os.environ.get(scaleway_secret_key_env_var)

            # Parse SentinelOne account IDs
            sentinelone_account_ids_list = None
            if sentinelone_account_ids:
                sentinelone_account_ids_list = [
                    id.strip() for id in sentinelone_account_ids.split(",")
                ]
                logger.debug(
                    "Parsed %d SentinelOne account IDs to sync",
                    len(sentinelone_account_ids_list),
                )

            sentinelone_site_ids_list = None
            if sentinelone_site_ids:
                sentinelone_site_ids_list = [
                    id.strip() for id in sentinelone_site_ids.split(",")
                ]
                logger.debug(
                    "Parsed %d SentinelOne site IDs to sync",
                    len(sentinelone_site_ids_list),
                )

            # Read SentinelOne API token
            sentinelone_api_token = None
            if sentinelone_api_url and sentinelone_api_token_env_var:
                logger.debug(
                    "Reading SentinelOne API token from environment variable %s",
                    sentinelone_api_token_env_var,
                )
                sentinelone_api_token = os.environ.get(sentinelone_api_token_env_var)

            # Read Sentra API key
            sentra_api_key = None
            if sentra_api_key_env_var:
                logger.debug(
                    "Reading Sentra API key from environment variable %s",
                    sentra_api_key_env_var,
                )
                sentra_api_key = os.environ.get(sentra_api_key_env_var)

            # Read Tenable API keys
            tenable_access_key = None
            if tenable_access_key_env_var:
                logger.debug(
                    "Reading Tenable access key from environment variable %s",
                    tenable_access_key_env_var,
                )
                tenable_access_key = os.environ.get(tenable_access_key_env_var)
            tenable_secret_key = None
            if tenable_secret_key_env_var:
                logger.debug(
                    "Reading Tenable secret key from environment variable %s",
                    tenable_secret_key_env_var,
                )
                tenable_secret_key = os.environ.get(tenable_secret_key_env_var)

            # Read Wiz API credentials
            wiz_client_id = None
            if wiz_client_id_env_var:
                logger.debug(
                    "Reading Wiz client ID from environment variable %s",
                    wiz_client_id_env_var,
                )
                wiz_client_id = os.environ.get(wiz_client_id_env_var)
            wiz_client_secret = None
            if wiz_client_secret_env_var:
                logger.debug(
                    "Reading Wiz client secret from environment variable %s",
                    wiz_client_secret_env_var,
                )
                wiz_client_secret = os.environ.get(wiz_client_secret_env_var)

            wiz_project_ids_list = None
            if wiz_project_ids:
                wiz_project_ids_list = [
                    project_id.strip()
                    for project_id in wiz_project_ids.split(",")
                    if project_id.strip()
                ]
                logger.debug(
                    "Parsed %d Wiz project IDs to sync",
                    len(wiz_project_ids_list),
                )

            # Read Orca Security API token
            orca_api_token = None
            if orca_api_token_env_var:
                logger.debug(
                    "Reading Orca Security API token from environment variable %s",
                    orca_api_token_env_var,
                )
                orca_api_token = os.environ.get(orca_api_token_env_var)

            # Read Sweet Security API key and secret
            sweet_api_key = None
            sweet_api_secret = None
            if sweet_tenant_id:
                logger.debug(
                    "Reading Sweet Security API key from environment variable %s",
                    sweet_api_key_env_var,
                )
                sweet_api_key = os.environ.get(sweet_api_key_env_var)
                logger.debug(
                    "Reading Sweet Security API secret from environment variable %s",
                    sweet_api_secret_env_var,
                )
                sweet_api_secret = os.environ.get(sweet_api_secret_env_var)

            # Read Keycloak client secret
            keycloak_client_secret = None
            if keycloak_client_secret_env_var:
                logger.debug(
                    "Reading Keycloak client secret from environment variable %s",
                    keycloak_client_secret_env_var,
                )
                keycloak_client_secret = os.environ.get(keycloak_client_secret_env_var)

            # Read Salesforce secrets
            salesforce_client_secret = None
            if salesforce_client_secret_env_var:
                logger.debug(
                    "Reading Salesforce client secret from environment variable %s",
                    salesforce_client_secret_env_var,
                )
                salesforce_client_secret = os.environ.get(
                    salesforce_client_secret_env_var
                )
            salesforce_private_key = None
            if salesforce_private_key_env_var:
                logger.debug(
                    "Reading Salesforce private key from environment variable %s",
                    salesforce_private_key_env_var,
                )
                salesforce_private_key = os.environ.get(salesforce_private_key_env_var)

            # Read Slack token
            slack_token = None
            if slack_token_env_var:
                logger.debug(
                    "Reading Slack token from environment variable %s",
                    slack_token_env_var,
                )
                slack_token = os.environ.get(slack_token_env_var)

            # Read Spacelift credentials
            spacelift_api_endpoint_resolved = spacelift_api_endpoint
            if not spacelift_api_endpoint_resolved:
                spacelift_api_endpoint_resolved = os.environ.get(
                    "SPACELIFT_API_ENDPOINT"
                )

            spacelift_api_token = None
            spacelift_api_key_id = None
            spacelift_api_key_secret = None

            if spacelift_api_endpoint_resolved:
                if spacelift_api_token_env_var:
                    logger.debug(
                        "Reading Spacelift API token from environment variable %s",
                        spacelift_api_token_env_var,
                    )
                    spacelift_api_token = os.environ.get(spacelift_api_token_env_var)

                if spacelift_api_key_id_env_var:
                    logger.debug(
                        "Reading Spacelift API key ID from environment variable %s",
                        spacelift_api_key_id_env_var,
                    )
                    spacelift_api_key_id = os.environ.get(spacelift_api_key_id_env_var)

                if spacelift_api_key_secret_env_var:
                    logger.debug(
                        "Reading Spacelift API key secret from environment variable %s",
                        spacelift_api_key_secret_env_var,
                    )
                    spacelift_api_key_secret = os.environ.get(
                        spacelift_api_key_secret_env_var
                    )

            # Read WorkOS API key
            workos_api_key = None
            if workos_apikey_env_var:
                logger.debug(
                    "Reading WorkOS API key from environment variable %s",
                    workos_apikey_env_var,
                )
                workos_api_key = os.environ.get(workos_apikey_env_var)

            zitadel_token = None
            if zitadel_token_env_var:
                logger.debug(
                    "Reading ZITADEL token from environment variable %s",
                    zitadel_token_env_var,
                )
                zitadel_token = os.environ.get(zitadel_token_env_var)

            if gke_endpoint not in ("dns", "private", "public"):
                raise typer.BadParameter(
                    "--gke-endpoint must be one of: dns, private, public."
                )

            # Build the Config object
            config = Config(
                neo4j_uri=neo4j_uri,
                neo4j_user=neo4j_user,
                neo4j_password=neo4j_password,
                neo4j_max_connection_lifetime=neo4j_max_connection_lifetime,
                neo4j_liveness_check_timeout=neo4j_liveness_check_timeout,
                neo4j_database=neo4j_database,
                selected_modules=selected_modules,
                update_tag=update_tag,
                aws_sync_all_profiles=aws_sync_all_profiles,
                aws_regions=aws_regions,
                aws_organization_account_ids=aws_organization_account_ids,
                aws_best_effort_mode=aws_best_effort_mode,
                aws_cloudtrail_management_events_lookback_hours=aws_cloudtrail_management_events_lookback_hours,
                experimental_aws_inspector_batch=experimental_aws_inspector_batch,
                aws_inspector_ecr_in_use_days=aws_inspector_ecr_in_use_days,
                aws_tagging_api_cleanup_batch=aws_tagging_api_cleanup_batch,
                aws_ssm_public_parameter_prefix_allowlist=aws_ssm_public_parameter_prefix_allowlist,
                azure_sync_all_subscriptions=azure_sync_all_subscriptions,
                azure_sp_auth=azure_sp_auth,
                azure_tenant_id=azure_tenant_id,
                azure_client_id=azure_client_id,
                azure_client_secret=azure_client_secret,
                azure_access_token=azure_access_token,
                azure_subscription_id=azure_subscription_id,
                azure_requested_syncs=azure_requested_syncs,
                microsoft_tenant_id=microsoft_tenant_id,
                microsoft_client_id=microsoft_client_id,
                microsoft_client_secret=microsoft_client_secret,
                microsoft_delegated_auth=microsoft_delegated_auth,
                microsoft_requested_syncs=microsoft_requested_syncs,
                microsoft_access_token=microsoft_access_token,
                aws_requested_syncs=aws_requested_syncs,
                aws_guardduty_severity_threshold=aws_guardduty_severity_threshold,
                analysis_job_directory=analysis_job_directory,
                oci_sync_all_profiles=oci_sync_all_profiles,
                okta_org_id=okta_org_id,
                okta_api_key=okta_api_key,
                okta_client_id=okta_client_id,
                okta_private_key=okta_private_key,
                okta_private_key_id=okta_private_key_id,
                okta_scopes=okta_scopes,
                okta_dpop_enabled=not okta_disable_dpop,
                okta_base_domain=okta_base_domain,
                okta_saml_role_regex=okta_saml_role_regex,
                github_config=github_config,
                github_commit_lookback_days=github_commit_lookback_days,
                github_enterprise_server_token_source=github_enterprise_server_token_source,
                notion_config=notion_config,
                digitalocean_token=digitalocean_token,
                permission_relationships_file=permission_relationships_file,
                azure_permission_relationships_file=azure_permission_relationships_file,
                gcp_requested_syncs=gcp_requested_syncs,
                gcp_permission_relationships_file=gcp_permission_relationships_file,
                gcp_excluded_org_ids=(
                    [x.strip() for x in gcp_excluded_org_ids.split(",") if x.strip()]
                    if gcp_excluded_org_ids
                    else None
                ),
                gcp_excluded_folder_ids=(
                    [x.strip() for x in gcp_excluded_folder_ids.split(",") if x.strip()]
                    if gcp_excluded_folder_ids
                    else None
                ),
                gcp_exclude_org_root_projects=gcp_exclude_org_root_projects,
                jamf_base_uri=jamf_base_uri,
                jamf_user=jamf_user,
                jamf_password=jamf_password,
                harbor_url=harbor_url,
                harbor_username=harbor_username,
                harbor_password=harbor_password,
                harbor_sync_sboms=harbor_sync_sboms,
                oci_registry_url=oci_registry_url,
                oci_registry_username=oci_registry_username,
                oci_registry_password=oci_registry_password,
                oci_registry_repositories=(
                    [
                        r.strip()
                        for r in oci_registry_repositories.split(",")
                        if r.strip()
                    ]
                    if oci_registry_repositories
                    else None
                ),
                kandji_base_uri=kandji_base_uri,
                kandji_tenant_id=kandji_tenant_id,
                kandji_token=kandji_token,
                miradore_base_uri=miradore_base_uri,
                miradore_site_name=miradore_site_name,
                miradore_api_key=miradore_api_key,
                huntress_base_uri=huntress_base_uri,
                huntress_api_key=huntress_api_key,
                huntress_api_secret=huntress_api_secret,
                k8s_kubeconfig=k8s_kubeconfig,
                managed_kubernetes=managed_kubernetes,
                gke_clusters=gke_clusters,
                gke_endpoint=gke_endpoint,
                gke_impersonate_service_account=gke_impersonate_service_account,
                statsd_enabled=statsd_enabled,
                statsd_prefix=statsd_prefix,
                statsd_host=statsd_host,
                statsd_port=statsd_port,
                pagerduty_api_key=pagerduty_api_key,
                pagerduty_request_timeout=pagerduty_request_timeout,
                opsgenie_api_key=opsgenie_api_key,
                opsgenie_api_url=opsgenie_api_url,
                opsgenie_request_timeout=opsgenie_request_timeout,
                nist_cve_url=nist_cve_url,
                cve_enabled=cve_enabled,
                cve_api_key=cve_api_key,
                cve_metadata_src=cve_metadata_src,
                cve_metadata_nist_api_key=cve_metadata_nist_api_key,
                crowdstrike_client_id=crowdstrike_client_id,
                crowdstrike_client_secret=crowdstrike_client_secret,
                crowdstrike_api_url=crowdstrike_api_url,
                gsuite_auth_method=gsuite_auth_method,
                gsuite_config=gsuite_config,
                googleworkspace_auth_method=googleworkspace_auth_method,
                googleworkspace_config=googleworkspace_config,
                zoom_sections=zoom_sections,
                zoom_lookback_days=zoom_lookback_days,
                zoom_request_limit=zoom_request_limit,
                zoom_account_id=zoom_account_id,
                zoom_client_id=zoom_client_id,
                zoom_client_secret=(
                    os.environ.get(zoom_client_secret_env_var)
                    if zoom_client_secret_env_var
                    else None
                ),
                jumpcloud_api_key=jumpcloud_api_key,
                jumpcloud_org_id=jumpcloud_org_id,
                socketdev_token=socketdev_token,
                jira_cloud_id=jira_cloud_id,
                jira_email=jira_email,
                jira_api_token=os.environ.get(jira_api_token_env_var),
                jira_site_url=jira_site_url,
                lastpass_cid=lastpass_cid,
                lastpass_provhash=lastpass_provhash,
                bigfix_username=bigfix_username,
                bigfix_password=bigfix_password,
                bigfix_root_url=bigfix_root_url,
                bigfix_ca_bundle=bigfix_ca_bundle,
                duo_api_key=duo_api_key,
                duo_api_secret=duo_api_secret,
                duo_api_hostname=duo_api_hostname,
                workday_api_url=workday_api_url,
                workday_api_login=workday_api_login,
                workday_api_password=workday_api_password,
                gitlab_url=gitlab_url,
                gitlab_token=gitlab_token,
                gitlab_organization_id=gitlab_organization_id,
                gitlab_commits_since_days=gitlab_commits_since_days,
                bitbucket_workspaces=bitbucket_workspaces,
                bitbucket_auth_method=bitbucket_auth_method,
                bitbucket_token=bitbucket_token,
                bitbucket_oauth_client_id=bitbucket_oauth_client_id,
                bitbucket_oauth_client_secret=bitbucket_oauth_client_secret,
                bitbucket_oauth_refresh_token=bitbucket_oauth_refresh_token,
                semgrep_app_token=semgrep_app_token,
                semgrep_dependency_ecosystems=semgrep_dependency_ecosystems,
                semgrep_oss_source=semgrep_oss_source,
                snipeit_base_uri=snipeit_base_uri,
                snipeit_token=snipeit_token,
                snipeit_tenant_id=snipeit_tenant_id,
                tailscale_token=tailscale_token,
                tailscale_org=tailscale_org,
                tailscale_base_url=tailscale_base_url,
                tailscale_oauth_client_id=tailscale_oauth_client_id,
                tailscale_oauth_client_secret=tailscale_oauth_client_secret,
                vercel_token=vercel_token,
                vercel_team_id=vercel_team_id,
                vercel_base_url=vercel_base_url,
                supabase_access_token=supabase_access_token,
                supabase_organizations=supabase_organizations,
                supabase_base_url=supabase_base_url,
                neon_api_key=neon_api_key,
                neon_org_ids=neon_org_ids,
                neon_base_url=neon_base_url,
                railway_token=railway_token,
                railway_workspace_id=railway_workspace_id,
                railway_base_url=railway_base_url,
                netlify_token=netlify_token,
                netlify_account_slug=netlify_account_slug,
                netlify_base_url=netlify_base_url,
                circleci_token=circleci_token,
                circleci_base_url=circleci_base_url,
                circleci_project_slugs=circleci_project_slug_list,
                modal_token_id=modal_token_id,
                modal_token_secret=modal_token_secret,
                modal_environments=modal_environment_list,
                cloudflare_token=cloudflare_token,
                devin_api_key=(
                    os.environ.get(devin_api_key_env_var)
                    if devin_api_key_env_var
                    else None
                ),
                devin_enterprise_id=devin_enterprise_id,
                devin_api_url=devin_api_url,
                openai_apikey=openai_apikey,
                openai_org_id=openai_org_id,
                anthropic_apikey=anthropic_apikey,
                anthropic_identity_token_file=anthropic_identity_token_file,
                anthropic_federation_rule_id=anthropic_federation_rule_id,
                anthropic_organization_id=anthropic_organization_id,
                anthropic_service_account_id=anthropic_service_account_id,
                anthropic_workspace_id=anthropic_workspace_id,
                anthropic_compliance_apikey=anthropic_compliance_apikey,
                fireworks_apikey=fireworks_apikey,
                fireworks_account_id=fireworks_account_id,
                hex_api_token=hex_api_token,
                hex_workspace_id=hex_workspace_id,
                hex_api_url=hex_api_url,
                fivetran_account_id=fivetran_account_id,
                fivetran_api_key=fivetran_api_key,
                fivetran_api_secret=fivetran_api_secret,
                pylon_api_token=pylon_api_token,
                pylon_base_url=pylon_base_url,
                baseten_api_key=baseten_api_key,
                baseten_skip_cleanup=baseten_skip_cleanup,
                sentry_token=sentry_token,
                sentry_org=sentry_org,
                sentry_host=sentry_host,
                subimage_client_id=subimage_client_id,
                subimage_client_secret=subimage_client_secret,
                subimage_tenant_url=subimage_tenant_url,
                subimage_authkit_url=subimage_authkit_url,
                airbyte_client_id=airbyte_client_id,
                airbyte_client_secret=airbyte_client_secret,
                airbyte_api_url=airbyte_api_url,
                langsmith_pat=langsmith_pat,
                langsmith_api_url=langsmith_api_url,
                langsmith_host_api_url=langsmith_host_api_url,
                langsmith_org_id=langsmith_org_id,
                datadog_api_key=datadog_api_key,
                datadog_app_key=datadog_app_key,
                datadog_site=datadog_site,
                databricks_workspace_url=databricks_workspace_url,
                databricks_token=databricks_token,
                databricks_client_id=databricks_client_id,
                databricks_client_secret=databricks_client_secret,
                databricks_account_id=databricks_account_id,
                databricks_account_host=databricks_account_host,
                databricks_account_client_id=databricks_account_client_id,
                databricks_account_client_secret=databricks_account_client_secret,
                databricks_azure_tenant_id=databricks_azure_tenant_id,
                databricks_azure_client_id=databricks_azure_client_id,
                databricks_azure_client_secret=databricks_azure_client_secret,
                bbot_source=bbot_source,
                bloodhound_source=bloodhound_source,
                bloodhound_collected_at=bloodhound_collected_at,
                zendesk_subdomain=zendesk_subdomain,
                zendesk_oauth_token=zendesk_oauth_token,
                snowflake_account=snowflake_account,
                snowflake_user=snowflake_user,
                snowflake_pat=snowflake_pat,
                snowflake_private_key=snowflake_private_key,
                snowflake_private_key_passphrase=snowflake_private_key_passphrase,
                snowflake_role=snowflake_role,
                snowflake_warehouse=snowflake_warehouse,
                snowflake_databases=snowflake_databases,
                # Forward the user-provided values (not resolved). Config calls
                # resolve_report_source_with_legacy_fields() internally; the CLI's
                # _resolve_report_source_option above runs the same logic for early
                # validation/deprecation warning, then we suppress the duplicate
                # config-time warning via _warn_on_legacy_report_source=False below.
                docker_scout_source=docker_scout_source,
                docker_scout_results_dir=docker_scout_results_dir,
                docker_scout_s3_bucket=docker_scout_s3_bucket,
                docker_scout_s3_prefix=docker_scout_s3_prefix,
                trivy_source=trivy_source,
                trivy_results_dir=trivy_results_dir,
                trivy_s3_bucket=trivy_s3_bucket,
                trivy_s3_prefix=trivy_s3_prefix,
                syft_source=syft_source,
                syft_results_dir=syft_results_dir,
                syft_s3_bucket=syft_s3_bucket,
                syft_s3_prefix=syft_s3_prefix,
                aibom_source=aibom_source,
                aibom_results_dir=aibom_results_dir,
                aibom_s3_bucket=aibom_s3_bucket,
                aibom_s3_prefix=aibom_s3_prefix,
                trufflehog_source=trufflehog_source,
                zizmor_source=zizmor_source,
                onepassword_source=onepassword_source,
                sweet_api_key=sweet_api_key,
                sweet_api_secret=sweet_api_secret,
                sweet_tenant_id=sweet_tenant_id,
                sweet_api_url=sweet_api_url,
                sweet_min_score=sweet_min_score,
                ontology_users_source=ontology_users_source,
                ontology_devices_source=ontology_devices_source,
                scaleway_access_key=scaleway_access_key,
                scaleway_secret_key=scaleway_secret_key,
                scaleway_org=scaleway_org,
                sentinelone_api_url=sentinelone_api_url,
                sentinelone_api_token=sentinelone_api_token,
                sentinelone_account_ids=sentinelone_account_ids_list,
                sentinelone_site_ids=sentinelone_site_ids_list,
                sentra_api_key=sentra_api_key,
                sentra_api_url=sentra_api_url,
                tenable_url=tenable_url,
                tenable_tenant_id=tenable_tenant_id,
                tenable_access_key=tenable_access_key,
                tenable_secret_key=tenable_secret_key,
                tenable_findings_lookback_days=tenable_findings_lookback_days,
                wiz_graphql_url=wiz_graphql_url,
                wiz_auth_url=wiz_auth_url,
                wiz_client_id=wiz_client_id,
                wiz_client_secret=wiz_client_secret,
                wiz_tenant_id=wiz_tenant_id,
                wiz_project_ids=wiz_project_ids_list,
                wiz_lookback_days=wiz_lookback_days,
                orca_api_endpoint=orca_api_endpoint,
                orca_api_token=orca_api_token,
                spacelift_api_endpoint=spacelift_api_endpoint_resolved,
                spacelift_api_token=spacelift_api_token,
                spacelift_api_key_id=spacelift_api_key_id,
                spacelift_api_key_secret=spacelift_api_key_secret,
                spacelift_ec2_ownership_aws_profile=spacelift_ec2_ownership_aws_profile,
                spacelift_ec2_ownership_s3_bucket=spacelift_ec2_ownership_s3_bucket,
                spacelift_ec2_ownership_s3_prefix=spacelift_ec2_ownership_s3_prefix,
                keycloak_client_id=keycloak_client_id,
                keycloak_client_secret=keycloak_client_secret,
                keycloak_realm=keycloak_realm,
                keycloak_url=keycloak_url,
                salesforce_login_url=salesforce_login_url,
                salesforce_client_id=salesforce_client_id,
                salesforce_client_secret=salesforce_client_secret,
                salesforce_username=salesforce_username,
                salesforce_private_key=salesforce_private_key,
                slack_token=slack_token,
                slack_teams=slack_teams,
                slack_channels_memberships=slack_channels_memberships,
                workos_api_key=workos_api_key,
                workos_client_id=workos_client_id,
                zitadel_url=zitadel_url,
                zitadel_token=zitadel_token,
                ubuntu_security_enabled=ubuntu_security_enabled,
                ubuntu_security_api_url=ubuntu_security_api_url,
                _warn_on_legacy_report_source=False,
            )

            # Run the sync
            cartography.sync.run_with_config(sync, config)

        return app


def main(argv=None):
    """
    Default entrypoint for the cartography command line interface.

    This function sets up basic logging configuration and creates a CLI instance
    with the default cartography sync configuration. It serves as the main entry
    point when cartography is executed as a command line tool.

    Args:
        argv: Optional command line arguments. If None, uses sys.argv[1:].
              Should be a list of strings representing command line parameters.

    Returns:
        Does not return - calls sys.exit() with the appropriate exit code.
        Exit code 0 indicates successful execution, non-zero indicates errors.
    """
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("botocore").setLevel(logging.WARNING)
    logging.getLogger("googleapiclient").setLevel(logging.WARNING)
    logging.getLogger("neo4j").setLevel(logging.WARNING)
    logging.getLogger("azure.identity").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("slack_sdk").setLevel(logging.WARNING)
    logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(
        logging.WARNING
    )

    # Show Python version deprecation warning visibly to CLI users.
    # The library-level DeprecationWarning in __init__.py is hidden by default.
    if sys.version_info < _MIN_PYTHON:
        logger.warning(
            "Cartography is tested on Python %s+ only. "
            "Backward compatibility with Python 3.11 and 3.12 is not guaranteed. "
            "Python 3.10 and older are not supported.",
            _MIN_PYTHON_STR,
        )

    argv = argv if argv is not None else sys.argv[1:]
    sys.exit(CLI(prog="cartography").main(argv))
