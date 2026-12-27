"""
Provider lifecycle tables read by the `eol_software` rule.

Each table copies the dates that AWS publishes, so updating a lifecycle means
editing one row here. No date is fetched at run time. The queries compare each
date with the current date, so a version is flagged on the day its date passes,
with no code change. Add a row when AWS announces a date for a new version.
Change a row when AWS moves a date. A version missing from a table is never
flagged: no date means no claim.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class LambdaRuntimeLifecycle:
    # The `Runtime` value that `ListFunctions` returns, e.g. `python3.9`.
    runtime: str
    # The date AWS deprecates the runtime: security patches stop and functions on
    # it are no longer eligible for technical support. The fact flags a function
    # from the day after this date.
    deprecation_date: date


@dataclass(frozen=True)
class RDSEngineLifecycle:
    # The `Engine` value that `DescribeDBInstances` returns.
    engine: str
    # The major version: the first two parts of a MySQL version (`8.0`) and the
    # first part of a PostgreSQL version (`13`).
    major_version: str
    # After this date the version runs only on paid RDS Extended Support.
    end_of_standard_support: date
    # After this date RDS no longer supports the version at all.
    end_of_extended_support: date


# AWS Lambda runtime deprecation dates.
# https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtimes.html
# https://docs.aws.amazon.com/lambda/latest/dg/runtime-support-policy.html
# The table has a row for every runtime in the AWS supported and deprecated
# runtime tables, as of November 2026. Dates for runtimes that are not yet
# deprecated are AWS forecasts and can move. Keep rows for deprecated runtimes:
# functions can keep running on them long after AWS deprecates them.
# Out of scope: functions on a customer-managed runtime report `custom`, and AWS
# publishes no date for it. Functions deployed as container images report no
# runtime.
LAMBDA_RUNTIME_LIFECYCLE: tuple[LambdaRuntimeLifecycle, ...] = (
    # Node.js
    LambdaRuntimeLifecycle("nodejs", date(2016, 8, 30)),
    LambdaRuntimeLifecycle("nodejs4.3", date(2020, 3, 5)),
    LambdaRuntimeLifecycle("nodejs4.3-edge", date(2020, 3, 5)),
    LambdaRuntimeLifecycle("nodejs6.10", date(2019, 8, 12)),
    LambdaRuntimeLifecycle("nodejs8.10", date(2020, 3, 6)),
    LambdaRuntimeLifecycle("nodejs10.x", date(2021, 7, 30)),
    LambdaRuntimeLifecycle("nodejs12.x", date(2023, 3, 31)),
    LambdaRuntimeLifecycle("nodejs14.x", date(2023, 12, 4)),
    LambdaRuntimeLifecycle("nodejs16.x", date(2024, 6, 12)),
    LambdaRuntimeLifecycle("nodejs18.x", date(2025, 9, 1)),
    LambdaRuntimeLifecycle("nodejs20.x", date(2026, 4, 30)),
    LambdaRuntimeLifecycle("nodejs22.x", date(2027, 5, 30)),
    LambdaRuntimeLifecycle("nodejs24.x", date(2028, 4, 30)),
    LambdaRuntimeLifecycle("nodejs26.x", date(2029, 4, 30)),
    # Python
    LambdaRuntimeLifecycle("python2.7", date(2021, 7, 15)),
    LambdaRuntimeLifecycle("python3.6", date(2022, 7, 18)),
    LambdaRuntimeLifecycle("python3.7", date(2023, 12, 4)),
    LambdaRuntimeLifecycle("python3.8", date(2024, 10, 14)),
    LambdaRuntimeLifecycle("python3.9", date(2025, 12, 15)),
    LambdaRuntimeLifecycle("python3.10", date(2026, 10, 31)),
    LambdaRuntimeLifecycle("python3.11", date(2027, 6, 30)),
    LambdaRuntimeLifecycle("python3.12", date(2028, 10, 31)),
    LambdaRuntimeLifecycle("python3.13", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("python3.14", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("python3.15", date(2029, 6, 30)),
    # Java
    LambdaRuntimeLifecycle("java8", date(2024, 1, 8)),
    LambdaRuntimeLifecycle("java8.al2", date(2027, 6, 30)),
    LambdaRuntimeLifecycle("java11", date(2027, 6, 30)),
    LambdaRuntimeLifecycle("java17", date(2027, 6, 30)),
    LambdaRuntimeLifecycle("java8.al2023", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("java11.al2023", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("java17.al2023", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("java21", date(2029, 6, 30)),
    LambdaRuntimeLifecycle("java25", date(2029, 6, 30)),
    # .NET
    LambdaRuntimeLifecycle("dotnetcore1.0", date(2019, 6, 27)),
    LambdaRuntimeLifecycle("dotnetcore2.0", date(2019, 5, 30)),
    LambdaRuntimeLifecycle("dotnetcore2.1", date(2022, 1, 5)),
    LambdaRuntimeLifecycle("dotnetcore3.1", date(2023, 4, 3)),
    LambdaRuntimeLifecycle("dotnet5.0", date(2022, 5, 10)),
    LambdaRuntimeLifecycle("dotnet6", date(2024, 12, 20)),
    LambdaRuntimeLifecycle("dotnet7", date(2024, 5, 14)),
    LambdaRuntimeLifecycle("dotnet8", date(2026, 11, 10)),
    LambdaRuntimeLifecycle("dotnet9", date(2026, 11, 10)),
    LambdaRuntimeLifecycle("dotnet10", date(2028, 11, 14)),
    # Ruby
    LambdaRuntimeLifecycle("ruby2.5", date(2021, 7, 30)),
    LambdaRuntimeLifecycle("ruby2.7", date(2023, 12, 7)),
    LambdaRuntimeLifecycle("ruby3.2", date(2026, 3, 31)),
    LambdaRuntimeLifecycle("ruby3.3", date(2027, 3, 31)),
    LambdaRuntimeLifecycle("ruby3.4", date(2028, 3, 31)),
    LambdaRuntimeLifecycle("ruby4.0", date(2029, 3, 31)),
    # Go and OS-only
    LambdaRuntimeLifecycle("go1.x", date(2024, 1, 8)),
    LambdaRuntimeLifecycle("provided", date(2024, 1, 8)),
    LambdaRuntimeLifecycle("provided.al2", date(2026, 7, 31)),
    LambdaRuntimeLifecycle("provided.al2023", date(2029, 6, 30)),
)

# Amazon RDS for MySQL and RDS for PostgreSQL major version support dates.
# https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/MySQL.Concepts.VersionMgmt.html
# https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-release-calendar.html
# Aurora engines follow their own calendars and are not in this table.
# The table lists only the major versions that RDS still runs, on standard or
# Extended Support. RDS upgraded instances off older versions (such as MySQL 5.6
# and PostgreSQL 10) when it retired them, so those versions have no row.
RDS_ENGINE_LIFECYCLE: tuple[RDSEngineLifecycle, ...] = (
    RDSEngineLifecycle("mysql", "5.7", date(2024, 2, 29), date(2029, 6, 30)),
    RDSEngineLifecycle("mysql", "8.0", date(2026, 7, 31), date(2029, 7, 31)),
    RDSEngineLifecycle("mysql", "8.4", date(2029, 7, 31), date(2032, 7, 31)),
    RDSEngineLifecycle("postgres", "11", date(2024, 2, 29), date(2027, 3, 31)),
    RDSEngineLifecycle("postgres", "12", date(2025, 2, 28), date(2028, 2, 29)),
    RDSEngineLifecycle("postgres", "13", date(2026, 2, 28), date(2029, 2, 28)),
    RDSEngineLifecycle("postgres", "14", date(2027, 2, 28), date(2030, 2, 28)),
    RDSEngineLifecycle("postgres", "15", date(2028, 2, 29), date(2031, 2, 28)),
    RDSEngineLifecycle("postgres", "16", date(2029, 2, 28), date(2032, 2, 29)),
    RDSEngineLifecycle("postgres", "17", date(2030, 2, 28), date(2033, 2, 28)),
)


def lambda_runtime_cypher_map() -> str:
    """The Lambda table as a Cypher map literal of runtime to deprecation date."""
    entries = ", ".join(
        f"`{row.runtime}`: date('{row.deprecation_date.isoformat()}')"
        for row in LAMBDA_RUNTIME_LIFECYCLE
    )
    return "{" + entries + "}"


def rds_engine_cypher_list() -> str:
    """The RDS table as a Cypher list literal of maps."""
    entries = ", ".join(
        "{"
        f"engine: '{row.engine}', major: '{row.major_version}', "
        f"standard_end: date('{row.end_of_standard_support.isoformat()}'), "
        f"extended_end: date('{row.end_of_extended_support.isoformat()}')"
        "}"
        for row in RDS_ENGINE_LIFECYCLE
    )
    return "[" + entries + "]"
