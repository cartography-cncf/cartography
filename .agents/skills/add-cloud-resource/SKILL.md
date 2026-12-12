---
name: add-cloud-resource
description: Add one resource to an existing AWS, GCP, Azure, Microsoft, or Kubernetes module (registry key, sync order, selective-sync flag, region/project/subscription/cluster loop, scoped cleanup). Use when the user asks to add App Runner, sync Lambda function URLs, ingest a new AWS/GCP/Azure service inside the existing module, or extend Kubernetes beyond a new node schema.
---

# add-cloud-resource

Add one API resource to a cloud module that already exists. Do **not** create a new top-level module (`create-module`) and do **not** stop at the schema (`add-node-type`). The hard part is wiring: registry, sync order, selective sync, the tenant loop, and scoped cleanup.

## Critical rules

1. **Decide child vs sibling first.** A child lives inside an existing sync (Lambda aliases inside `lambda_function.sync`). A sibling gets its own selective-sync name and its own call site.
2. **Registry order is execution order.** On AWS the `OrderedDict` in `cartography/intel/aws/resources.py` is the schedule, including when the user requests a subset. Place a sibling after every sync whose nodes it matches.
3. **Selective sync is a filter, not a force.** Missing dependency nodes means empty relationship edges, then cleanup deletes the edges from the previous run. Record dependencies in the module's warning map when the resource matches other syncs' nodes.
4. **Loop the tenant unit once, clean up once.** AWS regions, GCP projects, Azure subscriptions, Kubernetes clusters. Cleanup runs after every unit succeeds, scoped to that tenant via `common_job_parameters` (`AWS_ID`, `PROJECT_ID`, `AZURE_SUBSCRIPTION_ID`, `CLUSTER_ID`).
5. **Skip cleanup on an ambiguous read.** A transient failure in one region must not look like an empty account. Each module defines its own exception (`LambdaTransientRegionFailure`, `CloudTrailTransientRegionFailure`, …). Set a `*_cleanup_safe` flag and pass it into the cleanup helper, as `cleanup_lambda` does.
6. **Schemas use the data model.** Call `add-node-type` / `add-relationship` for the node and edges. Sub-resource relationships point at the tenant (`AWSAccount`, `GCPProject`, `AzureSubscription`, `KubernetesCluster`), direction `INWARD`, `scoped_cleanup` left `True`.
7. **Integration tests call the sync the module exposes**, with the API client mocked. Assert nodes and `RESOURCE` edges with `check_nodes` / `check_rels`. See `create-module` → `references/testing.md`.
8. **All commits use `git commit -s`** (DCO).

## Instructions

### Step 1 — Child or sibling

| Shape | When | Wiring |
| ----- | ---- | ------ |
| **Child** | Same API family, cannot be selected alone, fetched from a parent payload or a follow-up call per parent | Extend the parent sync + its cleanup. No new registry key. |
| **Sibling** | Independently selectable, expensive enough to skip, or matches nodes from several earlier syncs | New registry name + call site in dependency order + dependency warning when needed. |

Examples: function URLs → child of `lambda_function`. App Runner → sibling. `ecr:image_layers` / `artifact_registry_image_layers` → sibling because of cost. `wafv2` → sibling because it matches ALB, API Gateway, and CloudFront.

If the answer is unclear, stop and ask.

### Step 2 — Schema

Use `add-node-type` (and `add-relationship` when needed). Tenant matchers:

| Module | Tenant label | Cleanup param | Typical matcher kwarg |
| ------ | ------------ | ------------- | --------------------- |
| AWS | `AWSAccount` | `AWS_ID` | `PropertyRef("AWS_ID", set_in_kwargs=True)` |
| GCP | `GCPProject` | `PROJECT_ID` | `PropertyRef("PROJECT_ID", set_in_kwargs=True)` |
| Azure | `AzureSubscription` | `AZURE_SUBSCRIPTION_ID` | subscription id from kwargs |
| Kubernetes | `KubernetesCluster` | `CLUSTER_ID` | cluster id from kwargs |

### Step 3 — Sync function

Follow get → transform → load → cleanup. Stream pages that grow with the tenant (`create-module` → `references/sync-pattern.md`).

**AWS regional sibling** signature matches the other account syncs:

```python
@timeit
def sync(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: list[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: dict,
) -> None:
    functions_cleanup_safe = True
    for region in regions:
        try:
            raw = get(boto3_session, region)
        except YourServiceTransientRegionFailure as error:
            functions_cleanup_safe = False
            logger.warning("Skipping ... region %s: %s", region, error)
            continue
        load(..., transform(raw), ..., AWS_ID=current_aws_account_id)
    cleanup(
        neo4j_session,
        common_job_parameters,
        functions_cleanup_safe=functions_cleanup_safe,
    )
```

**AWS child**: add get/transform/load inside the parent's region loop; extend the parent's cleanup helper. Do not add a registry key.

**Global AWS services** (IAM, Route 53, CloudFront, S3 bucket listing): no region loop.

### Step 4 — Register and order

Provider-specific file touches are in [`references/provider-wiring.md`](references/provider-wiring.md). Summary:

- **AWS sibling**: import + entry in `RESOURCE_FUNCTIONS` `OrderedDict` at the dependency position; add `module_dependencies` in `_sync_one_account` when the resource matches other syncs; special-case only if it must run after the main loop (`permission_relationships`, tags). An aioboto3 sync also joins `AIOBOTO3_RESOURCE_FUNCTIONS` and gets its own branch in `_sync_one_account` (`ecr:image_layers`, `inspector`).
- **GCP sibling**: name in `cartography/intel/gcp/resources.py`; `if service_names.<name> in enabled_services:` (or requested-sync check) call in `_sync_project_resources` in dependency order. Selective sync intersects Service Usage. `PROJECT_ID` is already set per project.
- **Azure sibling**: name in `cartography/intel/azure/resources.py`; `if is_requested("<name>"):` call in `_sync_one_subscription`. Tenant / subscriptions always sync.
- **Microsoft**: name in `cartography/intel/microsoft/resources.py`. Intune and O365 are whole units gated in `cartography/intel/microsoft/__init__.py`. An Entra dataset goes in `ENTRA_RESOURCES` and is dispatched from `cartography/intel/microsoft/entra/__init__.py`. A Defender dataset goes in `DEFENDER_RESOURCES` and is dispatched from `cartography/intel/microsoft/defender/__init__.py`. The Entra tenant always syncs.
- **Kubernetes**: no registry. Insert the call in `start_k8s_ingestion` where its inputs already exist (workloads before pods, pods before services). Thread `CLUSTER_ID` through `common_job_parameters`.

### Step 5 — Docs and tests

- Model docstrings + `PropertyRef.description` (do not hand-edit generated `schema.md`).
- Module config docs only if you add a new CLI flag beyond the existing `--*-requested-syncs` list.
- Integration test: mock the API boundary, call the sync, assert nodes + tenant `RESOURCE` edge. Prefer a two-tenant or two-account case when IDs could collide across tenants (`AGENTS.md` tenancy rules).

### Step 6 — Pre-submission

```bash
make test_lint
# targeted tests for the resource:
pytest tests/integration/cartography/intel/<provider>/... -x
```

Sign every commit. Fill `.github/pull_request_template.md`, including connector evidence when the change touches an intel sync.

## Final checklist

- [ ] Child vs sibling decided and documented in the PR summary
- [ ] Schema uses tenant sub-resource + scoped cleanup
- [ ] Sibling registered under the correct selective-sync name
- [ ] Call site runs after dependency syncs
- [ ] Dependency warning map updated when the resource matches other nodes
- [ ] Loop covers every region/project/subscription/cluster; cleanup once afterward
- [ ] Cleanup skipped when a read was ambiguous
- [ ] Integration test calls sync and asserts nodes + rels
- [ ] `git commit -s` used

## Common failures

| Symptom | Likely cause |
| ------- | ------------ |
| CLI rejects the new sync name | Name missing from that provider's `RESOURCE_FUNCTIONS` list/dict |
| Flag accepted, nothing syncs | GCP: Service Usage name not mapped / `if` branch missing. Azure: `is_requested` branch missing |
| Nodes load, relationships empty | Sync runs before the targets exist, or selective sync omitted dependencies |
| Cleanup deletes another account's nodes | Wrong/missing tenant param in `common_job_parameters`, or `scoped_cleanup=False` |
| Cleanup wipes good data after a blip | Cleanup ran after a partial region/project failure |

See the `troubleshooting` skill for PropertyRef / GraphJob errors.

## References (load on demand)

- [`references/provider-wiring.md`](references/provider-wiring.md) — AWS / GCP / Azure / Microsoft / Kubernetes registry, order, and cleanup details with file paths.
