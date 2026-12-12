"""
Output formatting utilities for Cartography rules.
"""

import json
import re
from dataclasses import asdict
from dataclasses import is_dataclass
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
from enum import Enum
from urllib.parse import quote

from pydantic import BaseModel

from cartography.rules.data.rules import RULES
from cartography.rules.spec.result import RuleResult


def _generate_neo4j_browser_url(neo4j_uri: str, cypher_query: str) -> str:
    """
    Generate a clickable Neo4j Browser URL with pre-populated query.

    This function converts a Neo4j connection URI into a browser URL that can be
    clicked to open the Neo4j Browser with the query pre-populated.

    Args:
        neo4j_uri (str): The Neo4j connection URI (e.g., "bolt://localhost:7687",
            "neo4j+s://tenant.databases.neo4j.io:7687").
        cypher_query (str): The Cypher query to pre-populate in the browser.

    Returns:
        str: A URL that opens Neo4j Browser with the query ready to execute.

    Examples:
        >>> url = _generate_neo4j_browser_url("bolt://localhost:7687", "MATCH (n) RETURN n")
        >>> print(url)
        http://localhost:7474/browser/?cmd=edit&arg=MATCH%20%28n%29%20RETURN%20n
    """
    # Handle different Neo4j URI protocols
    if neo4j_uri.startswith("bolt://"):
        browser_uri = neo4j_uri.replace("bolt://", "http://", 1)
    elif neo4j_uri.startswith("bolt+s://"):
        browser_uri = neo4j_uri.replace("bolt+s://", "https://", 1)
    elif neo4j_uri.startswith("bolt+ssc://"):
        browser_uri = neo4j_uri.replace("bolt+ssc://", "https://", 1)
    elif neo4j_uri.startswith("neo4j://"):
        browser_uri = neo4j_uri.replace("neo4j://", "http://", 1)
    elif neo4j_uri.startswith("neo4j+s://"):
        browser_uri = neo4j_uri.replace("neo4j+s://", "https://", 1)
    elif neo4j_uri.startswith("neo4j+ssc://"):
        browser_uri = neo4j_uri.replace("neo4j+ssc://", "https://", 1)
    else:
        browser_uri = neo4j_uri

    # Handle port mapping for local instances
    if ":7687" in browser_uri and (
        "localhost" in browser_uri or "127.0.0.1" in browser_uri
    ):
        browser_uri = browser_uri.replace(":7687", ":7474")

    # For Neo4j Aura (cloud), remove the port as it uses standard HTTPS port
    if ".databases.neo4j.io" in browser_uri:
        # Remove any port number for Aura URLs
        browser_uri = re.sub(r":\d+", "", browser_uri)

    # Ensure the URL ends properly
    if not browser_uri.endswith("/"):
        browser_uri += "/"

    # URL encode the cypher query
    encoded_query = quote(cypher_query.strip())

    # Construct the Neo4j Browser URL with pre-populated query
    return f"{browser_uri}browser/?cmd=edit&arg={encoded_query}"


def to_serializable(obj):
    """
    Convert complex objects to JSON-serializable formats.

    This function recursively converts Pydantic models, Enums, dataclasses,
    and nested structures to basic Python types that can be serialized to JSON.

    Args:
        obj: Any Python object to convert. Supports Pydantic BaseModel, Enum,
            dataclass, dict, list, tuple, set, datetime/date/time (converted to
            ISO 8601 strings), timedelta (converted to seconds), and primitive types.

    Returns:
        A JSON-serializable representation of the input object.

    Examples:
        >>> from pydantic import BaseModel
        >>> class User(BaseModel):
        ...     name: str
        ...     age: int
        >>> to_serializable(User(name="Alice", age=30))
        {'name': 'Alice', 'age': 30}
    """
    # Pydantic model (v2)
    if isinstance(obj, BaseModel):
        return to_serializable(obj.model_dump())

    # Enum
    if isinstance(obj, Enum):
        return obj.value

    # Dataclass
    if is_dataclass(obj):
        return to_serializable(asdict(obj))

    # Dict
    if isinstance(obj, dict):
        return {k: to_serializable(v) for k, v in obj.items()}

    # List / Tuple / Set
    if isinstance(obj, (list, tuple, set)):
        return [to_serializable(v) for v in obj]

    # Neo4j temporal values expose their Python equivalent through to_native()
    if hasattr(obj, "to_native"):
        return to_serializable(obj.to_native())

    # Dates and durations: findings carry Neo4j datetimes, and json.dumps rejects them
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()

    if isinstance(obj, timedelta):
        return obj.total_seconds()

    # Primitive
    return obj


def _format_and_output_results(
    all_results: list[RuleResult],
    rule_names: list[str],
    output_format: str,
    total_facts: int,
    total_findings: int,
    total_assets: int = 0,
    total_passing: int = 0,
    total_failing: int = 0,
):
    """
    Format and output the results of framework execution.

    This function handles the final output of rule execution results,
    supporting both text (human-readable) and JSON formats.

    Args:
        all_results (list[RuleResult]): List of results from all executed rules.
        rule_names (list[str]): Names of the rules that were executed.
        output_format (str): Output format, either "text" or "json".
        total_facts (int): Total number of facts executed across all rules.
        total_findings (int): Total number of findings across all rules.
        total_assets (int): Total number of assets evaluated (for compliance metrics).
        total_passing (int): Total number of passing assets (for compliance metrics).
        total_failing (int): Total number of failing assets (for compliance metrics).
    """
    if output_format == "json":
        combined_output = [asdict(result) for result in all_results]
        print(json.dumps(to_serializable(combined_output), indent=2))
    else:
        # Text summary
        print("\n" + "=" * 60)
        if len(rule_names) == 1:
            print(f"EXECUTION SUMMARY - {RULES[rule_names[0]].name}")
        else:
            print("OVERALL SUMMARY")
        print("=" * 60)

        if len(rule_names) > 1:
            print(f"Rules executed: {len(rule_names)}")
        print(f"Total facts: {total_facts}")

        # Display compliance metrics if available
        if total_assets > 0:
            print(f"Total assets: {total_assets}")
            print(f"\033[32mPassing: {total_passing}\033[0m")
            print(f"\033[31mFailing: {total_failing}\033[0m")
            # Calculate compliance percentage
            compliance_pct = (
                (total_passing / total_assets * 100) if total_assets > 0 else 0
            )
            print(f"Compliance: {compliance_pct:.1f}%")
        else:
            print(f"Total findings: {total_findings}")

        if total_failing > 0 or total_findings > 0:
            findings_count = total_failing if total_assets > 0 else total_findings
            print(
                f"\n\033[36mRule execution completed with {findings_count} total findings\033[0m"
            )
        else:
            print("\n\033[90mRule execution completed with no findings\033[0m")
