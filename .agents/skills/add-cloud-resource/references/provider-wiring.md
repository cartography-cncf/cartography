# Provider wiring for add-cloud-resource

Read this after choosing child vs sibling in the skill. Paths are from the repo root.

## AWS

**Files**

- Registry + order: `cartography/intel/aws/resources.py` (`RESOURCE_FUNCTIONS` `OrderedDict`)
- Account loop + dependency warnings: `cartography/intel/aws/__init__.py` → `_sync_one_account`
- Name validation: `cartography/intel/aws/util/common.py` → `parse_and_validate_aws_requested_syncs`
- CLI: `--aws-requested-syncs` in `cartography/cli.py`

**How dispatch works**

1. `_sync_one_account` builds shared kwargs (`neo4j_session`, `boto3_session`, `regions`, `current_aws_account_id`, `update_tag`, `common_job_parameters`).
2. It validates requested names against `RESOURCE_FUNCTIONS.keys()`.
3. It warns when a requested module is missing entries from `module_dependencies`.
4. It iterates **`RESOURCE_FUNCTIONS` in dict order**, skipping names not requested. It does not iterate the user's list (that list has no order).
5. `permission_relationships` and `resourcegroupstaggingapi` are skipped in the loop and run afterward when requested. Tags stay last.
6. Async syncs listed in `AIOBOTO3_RESOURCE_FUNCTIONS` take an `aioboto3_session` (fresh session per sync when a factory is used).

**Adding a sibling**

1. Implement `cartography/intel/aws/<service>.py` with the `sync(...)` signature in `SKILL.md` (boto3 session, `regions`, account id, update tag, `common_job_parameters`).
2. Import the module (or sync callable) in `resources.py`.
3. Insert `"key": sync_fn` in the `OrderedDict` **after** every dependency. Add an inline comment naming the dependency (match the existing comments for `kms`, `route53`, `wafv2`, `ecs`).
4. If the resource matches nodes from other syncs, add `"key": ["dep1", "dep2"]` to `module_dependencies` in `_sync_one_account`.
5. Prefer a colon key for sub-APIs (`ec2:instance`, `ecr:image_layers`) when the parent service already has other keys.
6. If the sync calls AWS through aioboto3, add the key to `AIOBOTO3_RESOURCE_FUNCTIONS` and a dispatch branch in `_sync_one_account`, as `ecr:image_layers` and `inspector` have. The generic `**sync_args` path passes a boto3 session and will call the sync with the wrong arguments.

**Adding a child**

Extend the parent file only (see `cartography/intel/aws/lambda_function.py`: aliases, event source mappings, layers). Load inside the parent's region loop; fold cleanup into the parent's cleanup helper with the same `*_cleanup_safe` gates.

**Regional vs global**

- Regional: loop `regions`, load per region, clean up once per account.
- Global (IAM, Route 53, CloudFront, many S3 account calls): call once per account. Do not invent a region loop.

**Cleanup params**

Account sync sets `common_job_parameters["AWS_ID"]` to the current account. `GraphJob.from_node_schema` requires every key used in the sub-resource matcher (typically `AWS_ID` and `UPDATE_TAG`).

## GCP

**Files**

- Selective-sync names: `cartography/intel/gcp/resources.py` (`RESOURCE_FUNCTIONS` **list of strings**)
- Project loop + call sites: `cartography/intel/gcp/__init__.py` → `_sync_project_resources`
- Validation: `cartography/intel/gcp/util.py` → `parse_and_validate_gcp_requested_syncs`
- CLI: `--gcp-requested-syncs`

**How dispatch works**

Unlike AWS, the list is not a callable map. Each project:

1. Discovers enabled APIs via Service Usage (`_services_enabled_on_project`).
2. Intersects with `--gcp-requested-syncs` when set (maps each requested name through `service_names`).
3. Runs handwritten `if service_names.<x> in enabled_services:` blocks in dependency order (IAM before compute attachments, and so on).

A name in `resources.py` with no matching `if` branch is a dead flag. A branch with no name cannot be selected.

**Adding a sibling**

1. Add the string to `RESOURCE_FUNCTIONS` in `resources.py`.
2. Ensure `service_names` exposes the API id used in the enabled-services set (follow neighboring services).
3. Add the `if` + `sync(...)` call in `_sync_project_resources`, after dependencies. `common_job_parameters["PROJECT_ID"]` is already set per project.
4. For expensive follow-ons (image layers), use a **separate** requested-sync name and gate the call on that name even when the parent service is enabled — see `artifact_registry` vs `artifact_registry_image_layers`.

**Cleanup params**

`PROJECT_ID` + `UPDATE_TAG`. Skip cleanup when the project sync failed or was not attempted.

## Azure

**Files**

- Selective-sync names: `cartography/intel/azure/resources.py`
- Subscription loop: `cartography/intel/azure/__init__.py` → `_sync_one_subscription` / `_sync_multiple_subscriptions`
- Validation: `cartography/intel/azure/util/common.py`
- CLI: `--azure-requested-syncs`

**How dispatch works**

- Tenant (and usually management groups) sync outside the subscription resource list.
- Each subscription sets `common_job_parameters["AZURE_SUBSCRIPTION_ID"]`, calls `_sync_one_subscription`, then the key is popped in a `finally`.
- `_sync_one_subscription` uses `is_requested("name")` → `requested_syncs is None or name in requested_syncs`.

**Adding a sibling**

1. Append the name to `RESOURCE_FUNCTIONS` in `resources.py`.
2. Add `if is_requested("<name>"): <module>.sync(...)` in `_sync_one_subscription` in dependency order.
3. Keep management-group or tenant-only resources outside that loop (see `management_groups`).

**Cleanup params**

`AZURE_SUBSCRIPTION_ID` + `UPDATE_TAG` for subscription-owned nodes. If management-group enumeration fails, skip management-group cleanup for that run (existing pattern in `start_azure_ingestion`).

## Microsoft (Entra / Intune / O365 / Defender)

**Files**

- Names: `cartography/intel/microsoft/resources.py` (`ENTRA_RESOURCES`, `DEFENDER_RESOURCES`, combined `RESOURCE_FUNCTIONS`)
- Validation: `cartography/intel/microsoft/util.py`
- CLI: `--microsoft-requested-syncs`

`cartography/intel/microsoft/__init__.py` only starts whole submodules (Entra, Intune, O365, Defender). It does not dispatch individual datasets.

- Entra tenant always syncs. Add a dataset name to `ENTRA_RESOURCES` and dispatch it from `cartography/intel/microsoft/entra/__init__.py` (`is_requested` inside `start_entra_ingestion`).
- Defender datasets are selectable one at a time and skipped when the tenant cannot provide them. Add the name to `DEFENDER_RESOURCES` and dispatch it from `cartography/intel/microsoft/defender/__init__.py`.
- Intune and O365 run as whole units. Gate those names in `cartography/intel/microsoft/__init__.py`.

## Kubernetes

**Files**

- Entry point + order: `cartography/intel/kubernetes/__init__.py` → `start_k8s_ingestion`
- Per-object sync modules under `cartography/intel/kubernetes/`

There is **no** `RESOURCE_FUNCTIONS` and **no** `--k8s-requested-syncs`. Every cluster client runs the full fixed sequence.

**Order that already exists (do not reorder lightly)**

1. Cluster node. `sync_kubernetes_cluster` returns the cluster info; `start_k8s_ingestion` stores `cluster_info["id"]` as `common_job_parameters["CLUSTER_ID"]`. The assignment is not inside `clusters.py`.
2. Namespaces, nodes, RBAC
3. Workloads (before pods — returns ReplicaSet→Deployment map)
4. Storage
5. Optional EKS enrichment when `--managed-kubernetes eks`
6. Pods (uses workload map / node arch map)
7. Secrets, services, network policies (services/policies take the pod list)
8. Gateway API, ingress, target group bindings
9. Analysis jobs

**Adding a resource**

1. Add `cartography/intel/kubernetes/<object>.py` with `sync_...(session, client, update_tag, common_job_parameters, ...)`.
2. Call it from `start_k8s_ingestion` **after** the syncs that produce its inputs and **before** consumers.
3. Pass through maps/lists instead of re-listing the API when a neighbor already fetched them (pods → services pattern).
4. Cleanup with `CLUSTER_ID` in `common_job_parameters`.

## Quick decision tree

```
Is the provider already a TOP_LEVEL_MODULES stage?
  no  → create-module
  yes → Does the user need to select this resource alone, or is it costly/match-heavy?
          no  → child of the existing sync
          yes → sibling:
                  AWS/GCP/Azure/Microsoft → registry name + ordered call site
                  Kubernetes → ordered call in start_k8s_ingestion only
```
