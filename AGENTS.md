# AGENTS.md: Cartography Intel Module Development Guide

> **For AI Coding Assistants**: This document provides comprehensive guidance for understanding and developing Cartography intel modules. It contains codebase-specific patterns, architectural decisions, and implementation details necessary for effective AI-assisted development within the Cartography project.

This guide teaches you how to write intel modules for Cartography using the modern data model approach. We'll walk through real examples from the codebase to show you the patterns and best practices.

## Table of Contents

1. [Procedure Skills](#procedure-skills) - Auto-loaded skills under `.agents/skills/`
2. [AI Assistant Quick Reference](#ai-assistant-quick-reference) - Key concepts and imports
3. [Tenancy and node identity](#tenancy-and-node-identity) - Node IDs and values when a graph holds several tenants of one module
4. [Git and Pull Request Guidelines](#git-and-pull-request-guidelines) - Commit signing and PR templates
5. [Documentation Guidelines](#documentation-guidelines) - Writing style and module page layout
6. [Quick Start](#quick-start-copy-an-existing-module) - Copy an existing module
7. [Quick Reference Cheat Sheet](#quick-reference-cheat-sheet) - Copy-paste templates

## Procedure Skills

Procedures for building and extending Cartography intel modules ship as Claude skills under `.agents/skills/`. Skill-aware agents auto-load each skill from its YAML frontmatter when a relevant task starts; you do not need to open the files manually. The available skills are:

- `create-module`
- `add-node-type`
- `add-relationship`
- `analysis-jobs`
- `create-rule`
- `enrich-ontology`
- `refactor-legacy`
- `troubleshooting`

## AI Assistant Quick Reference

**Key Cartography Concepts:**
- **Intel Module**: Component that fetches data from external APIs and loads into Neo4j
- **Sync Pattern**: `get()` -> `transform()` -> `load()` -> `cleanup()` -> `analysis` (optional)
- **Memory**: Stream any collection that grows with the tenant. A paginated `get()` yields pages, `transform()` runs on one page, and `load()` takes the generator and writes it in batches. Holding every record in a list runs large tenants out of memory. See the `create-module` skill's `references/sync-pattern.md`.
- **Data Model**: Declarative schema using `CartographyNodeSchema` and `CartographyRelSchema`
- **Update Tag**: Timestamp used for cleanup jobs to remove stale data
- **Analysis Jobs**: Post-ingestion queries that enrich the graph (e.g., internet exposure, permission inheritance). When a job manages relationships, put `MERGE` statements before the stale-edge `DELETE`; iterative deletion exposes a window where concurrent readers see those edges missing. See the `analysis-jobs` skill.

**Critical Files to Know:**
- `cartography/config.py` - Configuration object definitions
- `cartography/cli.py` - Typer-based CLI with organized help panels
- `cartography/client/core/tx.py` - Core `load()` function
- `cartography/graph/job.py` - Cleanup job utilities
- `cartography/models/core/` - Base data model classes

**Essential Imports:**
```python
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import (
    CartographyNodeProperties,
    CartographyNodeSchema,
    ExtraNodeLabels,
)
from cartography.models.core.relationships import (
    CartographyRelProperties, CartographyRelSchema, LinkDirection,
    make_target_node_matcher, TargetNodeMatcher, OtherRelationships,
    make_source_node_matcher, SourceNodeMatcher,
)
from cartography.client.core.tx import load, load_matchlinks, run_write_query
from cartography.graph.job import GraphJob
from cartography.util import timeit

# For analysis jobs (optional)
from cartography.util import run_analysis_job, run_scoped_analysis_job, run_analysis_and_ensure_deps

logger = logging.getLogger(__name__)
```

**PropertyRef Quick Reference:**
```python
PropertyRef("field_name")                          # Value from data dict
PropertyRef("KWARG_NAME", set_in_kwargs=True)      # Value from load() kwargs
PropertyRef("field", extra_index=True)             # Create database index
PropertyRef("field_list", one_to_many=True)        # One-to-many relationships
PropertyRef("exposed_internet", set_by_analysis=True)  # Owned by an analysis job; load() never writes it
```

**Debugging Tips:**
- Check existing patterns in `cartography/intel/` before creating new ones
- Ensure `__init__.py` files exist in all module directories
- Look at `tests/integration/cartography/intel/` for similar test patterns
- Review `cartography/models/` for existing relationship patterns
- For concrete node schema views (docs, autocomplete, agents), use
  `DataModel.relationships_for_node(label)`. It projects materialized ontology
  edges onto concretes that carry semantic labels (for example
  `AWSECSContainer` inherits `RESOLVED_IMAGE` → `Image`). Do **not** treat
  `ontology_relationship_constraints` as expected edges; those are
  validation-only name/direction rules and are not inherited onto concretes.

**Manual Write Queries:**
- Prefer `load()` / `load_matchlinks()` for normal ingestion and `GraphJob` for cleanup.
- If you must execute a handwritten write query, use `run_write_query()` instead of `neo4j_session.run()` so the write runs in a managed transaction with Cartography's retry handling.
- Reserve direct `neo4j_session.run()` for read queries or intentional low-level paths that cannot use the managed write helpers.
- Write a one-off migration of data that an older version left in the graph (a renamed label, a moved or reversed edge, a stale property) as a JSON analysis job, not as Cypher in an intel module. Name it `<module>_<change>_migration.json` under `cartography/data/jobs/analysis/`, run it with `run_analysis_job()` from the module's sync, keep it idempotent, and put the `DEPRECATED: ... Remove in v1.0.0.` note in each statement's `__comment__`. See `github_dependency_manifest_resource_edge_migration.json`.

**Deprecation Conventions:**
- For temporary compatibility shims, legacy aliases, and migration-only edges, add a code comment in the form `# DEPRECATED: ... will be removed in v1.0.0`.
- Prefer comment-only deprecation markers for internal compatibility code that should stay quiet during normal runs.
- Use runtime warnings or log warnings only when users are actively invoking a deprecated public module or API surface.

## Tenancy and node identity

Design every node and relationship for a graph that holds several tenants of the same module, whether you add a module or change an existing one. A tenant is the scope that one sync covers, such as an AWS account, an OpenAI organization, or a GitLab top-level group. Users often sync several tenants of one module into the same graph, such as two OpenAI organizations or every account in an AWS organization, and each tenant syncs on its own schedule with its own update tag.

Before you add or change a node type, answer these questions:

1. Can the same provider ID appear in more than one tenant of the module? Assume it can unless the provider documents the ID as globally unique. IDs repeat across tenants in these common ways:
   - Numeric or sequential IDs that each instance assigns on its own. GitLab, Jamf, BigFix and Snipe-IT servers all number from 1, and GitHub Enterprise Server numbers independently of github.com.
   - Names the customer chooses, which are unique only inside one tenant, such as Tailscale policy-file groups and tags, Azure management group names, and Spacelift space and stack IDs.
   - Names every instance ships with, such as the `master` realm on every Keycloak server.
   - IDs that an export, an import or a sandbox copy keeps, such as a Keycloak realm import or a Salesforce sandbox.
   - IDs that are global, but whose values depend on the tenant, such as an OpenAI user in several organizations.
2. Does a value depend on the tenant? A user's role, join date, or membership state belongs to one organization.
3. When one tenant stops returning an item, should the node disappear only from that tenant?

Then apply these rules:

- Key each node on an ID that is unique across every tenant the graph can hold. If the provider reuses an ID across tenants or instances, build the node ID from the tenant ID and the provider ID, such as `f"{org_id}/{user_id}"`, and store the provider ID in its own property with `extra_index=True`. See `org_scoped_user_id()` in `cartography/intel/openai/util.py`.
- Key the tenant node itself on an ID that is unique across the graph. For a self-hosted or multi-instance product, include the instance's base URL, such as `f"{base_url}/realms/{realm_uuid}"`. Build it from an ID the provider never changes, not from a name the user can rename: a renamed tenant would get a new node, and the old one and everything under it would never be cleaned up. Each node the tenant owns still needs its own unique ID: build it from the tenant node's ID, such as `f"{realm_id}/{client_id}"`, and it is unique too.
- Give each node exactly one tenant through `sub_resource_relationship`, and find the tenant by its `id` alone. Scoped cleanup deletes a node when its tenant's sync stops returning it, so a node that two tenants share disappears from both when either one drops it. A matcher on the tenant's name, or on its ID plus an instance URL, means the tenant ID is not unique: fix the ID instead. `test_sub_resource_relationship_finds_tenant_by_id` enforces this for every module except OCI, whose legacy tenancy loader writes `ocid` and not `id`.
- Give tenant-owned data a tenant node even when the provider's API has none. Build it from the configured instance and tenant name, as Workday builds it from the report URL's host and tenant, instead of cleaning the data up globally.
- Store tenant-specific values on the tenant-scoped node or on a relationship to the tenant. A node property that several tenants write holds the value of whichever tenant synced last.
- When a relationship targets a tenant-scoped node, build the target ID the same way the target's module does.
- Keep provider IDs in the properties you store on a node, and use separate scoped fields only for relationship matchers. For example, `VercelAccessGroup` stores `member_ids` and matches its members through `member_user_ids`.
- Treat a change to an existing node's ID format as a breaking change. List it under "Breaking changes" in the pull request, and explain how existing graphs migrate.
- If the provider reuses IDs across tenants or instances, add an integration test that syncs the same provider ID from two tenants with different update tags, removes it from one tenant, and checks that the other tenant keeps its node and values. See `test_each_organization_holds_its_own_user_node` in `tests/integration/cartography/intel/openai/test_users.py`.

Global data, such as CVE feeds and public IP ranges, has no tenant. Set `scoped_cleanup=False` for those nodes instead. A few modules model an entity as one shared node on purpose, such as `GitHubUser`, which links to organizations through `other_relationships`. Keep that design when you work in those modules, and read the schema docstring for the reasons.

## Git and Pull Request Guidelines

**Signing Commits**: All commits must be signed using the `-s` flag. This adds a `Signed-off-by` line to your commit message, certifying that you have the right to submit the code under the project's license.

```bash
# Sign a commit with a message
git commit -s -m "feat(module): add new feature"
```

**Pull Request Descriptions**: All pull requests must follow the template at `.github/pull_request_template.md`. Update the PR description to match the template sections if they are missing or incomplete.

## Documentation Guidelines

**Writing style**: Write documentation, schema docstrings, and `PropertyRef.description` values in the [Google developer documentation style](https://developers.google.com/style). For example, use sentence-case headings, active voice, present tense, second person, serial commas, and code font for labels, properties, and other code.

**Module index pages**: `docs/root/modules/<module>/index.md` contains only the page title and a toctree. Don't add prose to it.

````markdown
# <Module>

```{toctree}
config
schema
```
````

Put the content on the page where it belongs instead:

- Graph-model narratives, ingestion scope, and cleanup behavior go in schema docstrings and `PropertyRef.description`, which Sphinx renders into the generated `schema.md`.
- Setup, credentials, and run order go in `config.md`. Follow the canonical template in the `create-module` skill's `references/config-docs.md`.
- Cypher walkthroughs go in `queries.md` or `examples.md`, and post-ingestion analysis behavior goes in `analysis.md`.
- Any other topic goes on its own page, listed in the toctree.

The one exception is a deprecated module. Its `index.md` keeps the deprecation notice and the link to the replacement module above the toctree, as in `docs/root/modules/gsuite/index.md`.

Many existing pages predate these rules. Bring a page in line when you edit it.

## Quick Start: Copy an Existing Module

The fastest way to get started is to copy the structure from an existing module:

- **Simple module**: `cartography/intel/lastpass/` - Basic user sync with API calls
- **Complex module**: `cartography/intel/aws/ec2/instances.py` - Multiple relationships and data types
- **Reference documentation**: `docs/root/dev/writing-intel-modules.md`

For detailed step-by-step instructions, use the `create-module` skill.

---

## Quick Reference Cheat Sheet

### Standard Sync Function Template

```python
@timeit
def sync(neo4j_session: neo4j.Session, api_key: str, tenant_id: str,
         update_tag: int, common_job_parameters: dict[str, Any]) -> None:
    """
    Main sync entry point for the module.
    """
    logger.info("Starting MyResource sync")

    # 1-3. GET yields pages, TRANSFORM shapes one page at a time, and LOAD
    # writes the stream in batches, so memory does not grow with the tenant.
    load_entities(
        neo4j_session,
        (item for page in get(api_key, tenant_id) for item in transform(page)),
        tenant_id,
        update_tag,
    )

    # 4. CLEANUP - Remove stale data, only after every page loaded
    logger.debug("Running MyResource cleanup job")
    cleanup(neo4j_session, common_job_parameters)

    logger.info("Completed MyResource sync")
```

### Standard Load and Cleanup Patterns

```python
def load_entities(neo4j_session: neo4j.Session, data: Iterable[dict],
                 tenant_id: str, update_tag: int) -> None:
    load(neo4j_session, YourSchema(), data,
         lastupdated=update_tag, TENANT_ID=tenant_id)

def cleanup(neo4j_session: neo4j.Session, common_job_parameters: dict[str, Any]) -> None:
    logger.debug("Running cleanup job for MyResource")
    GraphJob.from_node_schema(YourSchema(), common_job_parameters).run(neo4j_session)
```

```python
def cleanup_custom_relationships(
    neo4j_session: neo4j.Session,
    common_job_parameters: dict[str, Any],
) -> None:
    run_write_query(
        neo4j_session,
        """
        MATCH (n:YourNode)
        WHERE n.lastupdated <> $UPDATE_TAG
        DETACH DELETE n
        """,
        UPDATE_TAG=common_job_parameters["UPDATE_TAG"],
    )
```

### Required Node Properties

```python
@dataclass(frozen=True)
class YourNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id")                                    # REQUIRED
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)  # REQUIRED
    # Your business properties here...
```

### Extra Node Labels

```python
from cartography.models.aws.extra_labels import AWS_PRINCIPAL

extra_node_labels = ExtraNodeLabels([AWS_PRINCIPAL])
```

`ExtraNodeLabel` is a single immutable value type. Define and export labels once
as uppercase constants, then reuse those constants in schemas. Its `description`
is metadata for introspection and generated documentation, not runtime behavior.
`LabelKind.STANDARD` is the default; use `LabelKind.ONTOLOGY` for cross-provider
semantic labels and `LabelKind.COMPATIBILITY` for temporary aliases. Only
compatibility labels may set `remove_in` and `replacement_label`.

Use reusable constants from `cartography.models.ontology.labels` for ontology
labels. Raw strings are not accepted. Compose a conditional label with
`CONSTANT.when(field="value")`; every condition key must be a declared node
property. Conditions are stored as immutable, sorted tuples, and
`ExtraNodeLabels` stores its labels as an immutable tuple.

### Relationship Direction

```python
# OUTWARD: (:Source)-[:REL]->(:Target)
direction: LinkDirection = LinkDirection.OUTWARD

# INWARD: (:Source)<-[:REL]-(:Target)
direction: LinkDirection = LinkDirection.INWARD
```

### One-to-Many Relationship Pattern

```python
# Transform: Create list field
{"entity_id": "123", "related_ids": ["a", "b", "c"]}

# Schema: Use one_to_many=True
target_node_matcher: TargetNodeMatcher = make_target_node_matcher({
    "id": PropertyRef("related_ids", one_to_many=True),
})
```

### MatchLink Pattern

```python
@dataclass(frozen=True)
class YourMatchLinkSchema(CartographyRelSchema):
    target_node_label: str = "TargetNode"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher({
        "id": PropertyRef("target_id"),
    })
    source_node_label: str = "SourceNode"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher({
        "id": PropertyRef("source_id"),
    })
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "CONNECTS_TO"
    properties: YourMatchLinkRelProperties = YourMatchLinkRelProperties()

# Required properties for MatchLinks
@dataclass(frozen=True)
class YourMatchLinkRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef("_sub_resource_label", set_in_kwargs=True)
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)

# Load and cleanup MatchLinks
load_matchlinks(neo4j_session, YourMatchLinkSchema(), mapping_data,
                lastupdated=update_tag, _sub_resource_label="AWSAccount", _sub_resource_id=account_id)

GraphJob.from_matchlink(YourMatchLinkSchema(), "AWSAccount", account_id, update_tag).run(neo4j_session)
```

### File Structure Template

```
cartography/intel/your_service/
├── __init__.py          # Main entry point
└── entities.py          # Domain sync modules

cartography/models/your_service/
├── entity.py            # Data model definitions
└── tenant.py            # Tenant model

tests/data/your_service/
└── entities.py          # Mock test data

tests/integration/cartography/intel/your_service/
└── test_entities.py     # Integration tests
```

### Tests

For test-specific guidance, including integration test boundaries, Cypher usage,
fixtures, and `check_nodes()` / `check_rels()` helpers, see `tests/AGENTS.md`.

---

Remember: Start simple, iterate, and use existing modules as references. The Cartography community is here to help!
