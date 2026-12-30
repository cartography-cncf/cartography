"""Sentry security detection rules."""

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule

# ---------------------------------------------------------------------------
# Projects that store event data without server-side scrubbing
# ---------------------------------------------------------------------------
# A project scrubs when either it or its organization turns the setting on: the
# organization setting overrides the project's. Sentry SDKs send request data,
# headers, and stack frame variables, so a project without scrubbing stores any
# credential those carry. A project synced before Cartography read these
# settings has none, so it is left out rather than reported as failing.
_data_scrubbing_disabled = Fact(
    id="sentry_project_data_scrubbing_disabled",
    name="Sentry Projects Without Server-Side Data Scrubbing",
    description=(
        "Sentry projects where neither the project nor its organization turns "
        "on server-side data scrubbing or the default scrubbers, so passwords, "
        "tokens, and other credentials in events are stored as sent."
    ),
    cypher_query="""
    MATCH (o:SentryOrganization)-[:RESOURCE]->(p:SentryProject)
    WHERE p.data_scrubber IS NOT NULL
    WITH o, p,
         p.data_scrubber OR coalesce(o.data_scrubber, false) AS data_scrubber,
         coalesce(p.data_scrubber_defaults, false)
             OR coalesce(o.data_scrubber_defaults, false) AS data_scrubber_defaults
    WHERE NOT data_scrubber OR NOT data_scrubber_defaults
    RETURN
        p.id AS id,
        p.name AS name,
        o.slug AS organization,
        data_scrubber,
        data_scrubber_defaults
    """,
    cypher_visual_query="""
    MATCH path=(o:SentryOrganization)-[:RESOURCE]->(p:SentryProject)
    WHERE p.data_scrubber IS NOT NULL
      AND (
          NOT (p.data_scrubber OR coalesce(o.data_scrubber, false))
          OR NOT (
              coalesce(p.data_scrubber_defaults, false)
              OR coalesce(o.data_scrubber_defaults, false)
          )
      )
    RETURN *
    """,
    cypher_count_query="""
    MATCH (p:SentryProject)
    WHERE p.data_scrubber IS NOT NULL
    RETURN COUNT(p) AS count
    """,
    asset_label="SentryProject",
    asset_id_field="id",
    identity_fields=("id",),
    module=Module.SENTRY,
    maturity=Maturity.EXPERIMENTAL,
)


class SentryDataScrubbingDisabledOutput(Finding):
    id: str | None = None
    name: str | None = None
    organization: str | None = None
    data_scrubber: bool | None = None
    data_scrubber_defaults: bool | None = None


sentry_data_scrubbing_disabled = Rule(
    id="sentry_data_scrubbing_disabled",
    name="Sentry Projects Without Server-Side Data Scrubbing",
    description=(
        "Detects Sentry projects that store event data without server-side "
        "scrubbing or the default scrubbers, so credentials captured in errors "
        "are kept in plain text."
    ),
    output_model=SentryDataScrubbingDisabledOutput,
    facts=(_data_scrubbing_disabled,),
    tags=("data_exposure", "credentials", "stride:information_disclosure"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.12"),
        soc2_tsc("CC6.7"),
    ),
)
