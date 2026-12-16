from datetime import date

from cartography.rules.data.rules.eol_lifecycle import LAMBDA_RUNTIME_LIFECYCLE
from cartography.rules.data.rules.eol_lifecycle import RDS_ENGINE_LIFECYCLE
from cartography.rules.data.rules.eol_software import eol_software


def test_lambda_runtime_table_is_well_formed() -> None:
    identifiers = [row.runtime for row in LAMBDA_RUNTIME_LIFECYCLE]
    assert len(identifiers) == len(set(identifiers))
    for row in LAMBDA_RUNTIME_LIFECYCLE:
        assert isinstance(row.deprecation_date, date)
        assert row.runtime == row.runtime.strip().lower()


def test_lambda_runtime_table_matches_published_dates() -> None:
    dates = {row.runtime: row.deprecation_date for row in LAMBDA_RUNTIME_LIFECYCLE}
    # Spot checks against the AWS Lambda runtime deprecation tables.
    assert dates["python3.8"] == date(2024, 10, 14)
    assert dates["nodejs18.x"] == date(2025, 9, 1)
    assert dates["python3.9"] == date(2025, 12, 15)
    assert dates["python3.11"] == date(2027, 6, 30)


# Every runtime identifier in the AWS supported runtimes table, as of November
# 2026: https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtimes.html
AWS_SUPPORTED_LAMBDA_RUNTIMES = {
    "nodejs22.x",
    "nodejs24.x",
    "nodejs26.x",
    "python3.11",
    "python3.12",
    "python3.13",
    "python3.14",
    "python3.15",
    "java8.al2",
    "java11",
    "java17",
    "java8.al2023",
    "java11.al2023",
    "java17.al2023",
    "java21",
    "java25",
    "dotnet10",
    "ruby3.3",
    "ruby3.4",
    "ruby4.0",
    "provided.al2023",
}


def test_lambda_runtime_table_covers_supported_runtimes() -> None:
    # Arrange
    runtimes = {row.runtime for row in LAMBDA_RUNTIME_LIFECYCLE}

    # Act
    missing = AWS_SUPPORTED_LAMBDA_RUNTIMES - runtimes

    # Assert: a missing runtime would never be flagged.
    assert missing == set()


def test_lambda_runtime_table_matches_forecast_dates() -> None:
    dates = {row.runtime: row.deprecation_date for row in LAMBDA_RUNTIME_LIFECYCLE}
    assert dates["java21"] == date(2029, 6, 30)
    assert dates["provided.al2023"] == date(2029, 6, 30)
    assert dates["dotnet10"] == date(2028, 11, 14)
    assert dates["ruby3.4"] == date(2028, 3, 31)


def test_rds_engine_table_is_well_formed() -> None:
    keys = [(row.engine, row.major_version) for row in RDS_ENGINE_LIFECYCLE]
    assert len(keys) == len(set(keys))
    for row in RDS_ENGINE_LIFECYCLE:
        assert row.engine in {"mysql", "postgres"}
        assert row.end_of_standard_support < row.end_of_extended_support


def test_rds_engine_table_matches_published_dates() -> None:
    rows = {(row.engine, row.major_version): row for row in RDS_ENGINE_LIFECYCLE}
    assert rows[("mysql", "8.0")].end_of_standard_support == date(2026, 7, 31)
    assert rows[("mysql", "8.0")].end_of_extended_support == date(2029, 7, 31)
    assert rows[("postgres", "13")].end_of_standard_support == date(2026, 2, 28)
    assert rows[("postgres", "11")].end_of_extended_support == date(2027, 3, 31)


def test_eol_software_includes_lambda_and_rds_facts() -> None:
    fact_ids = {fact.id for fact in eol_software.facts}
    assert "lambda_function_runtime_eol" in fact_ids
    assert "rds_instance_engine_version_eol" in fact_ids
