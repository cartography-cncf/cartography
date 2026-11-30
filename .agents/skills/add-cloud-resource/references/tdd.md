# TDD: `add-cloud-resource` skill

Short design for the agent skill that wires one resource into an existing cloud module.

## Problem

Most Cartography work is not “new provider” and not “schema only.”

| Skill today | What it covers | Gap |
| ----------- | -------------- | --- |
| `create-module` | New top-level stage, CLI, credentials, tenant | Overkill for App Runner inside AWS |
| `add-node-type` | `CartographyNodeSchema` + cleanup flag | Never registers the sync or orders it |
| *(missing)* | Registry, selective sync, tenant loop, scoped cleanup | Agents stop after the dataclass |

## Goal

When a user says “add App Runner” or “sync Lambda function URLs,” the agent:

1. Chooses **child** (extend parent sync) vs **sibling** (new selective-sync key).
2. Declares the schema via `add-node-type` / `add-relationship`.
3. Wires registry + call order for AWS / GCP / Azure / Microsoft / Kubernetes.
4. Loops the right tenant unit and cleans up only that tenant’s stale nodes.
5. Adds an integration test that calls the sync the module exposes.

## Non-goals

- New top-level providers (`create-module`).
- Ontology promotion, rules, or analysis jobs (other skills).
- Changing how `load()` / `GraphJob` work.

## Architecture (what the skill teaches)

```mermaid
flowchart TB
  subgraph decide [Step 0 — Decide shape]
    Q{Independently selectable<br/>or costly / match-heavy?}
    Q -->|no| Child[Child of existing sync]
    Q -->|yes| Sibling[Sibling with registry key]
  end

  subgraph shared [Shared for both]
    Schema[add-node-type + add-relationship<br/>tenant RESOURCE, scoped_cleanup]
    Sync[get → transform → load]
    Test[Integration test calls sync]
  end

  Child --> Schema
  Sibling --> Schema
  Schema --> Sync
  Sync --> Test

  subgraph wire [Sibling-only wiring]
    Reg[Register selective-sync name]
    Ord[Place call after dependencies]
    Dep[Dependency warning map if matching]
  end

  Sibling --> Reg --> Ord --> Dep
```

## Tenant loops and cleanup scope

```mermaid
flowchart LR
  subgraph aws [AWS]
    A1[Account] --> A2[for region in regions]
    A2 --> A3[load nodes]
    A3 --> A4[cleanup once<br/>AWS_ID]
  end

  subgraph gcp [GCP]
    G1[Project] --> G2[enabled APIs ∩ requested]
    G2 --> G3[load nodes]
    G3 --> G4[cleanup once<br/>PROJECT_ID]
  end

  subgraph azure [Azure]
    Z1[Subscription] --> Z2[is_requested]
    Z2 --> Z3[load nodes]
    Z3 --> Z4[cleanup once<br/>AZURE_SUBSCRIPTION_ID]
  end

  subgraph k8s [Kubernetes]
    K1[Cluster client] --> K2[fixed call order]
    K2 --> K3[load nodes]
    K3 --> K4[cleanup once<br/>CLUSTER_ID]
  end
```

## Child vs sibling (examples)

```mermaid
flowchart TB
  subgraph child [Child — no new registry key]
    L[lambda_function.sync] --> U[function URLs]
    L --> Al[aliases]
    L --> La[layers]
  end

  subgraph sibling [Sibling — own selective-sync name]
    R[resources.py OrderedDict / name list]
    R --> AP[apprunner]
    R --> W[wafv2]
    R --> IL[ecr:image_layers]
  end
```

## Provider wiring map

| Provider | Registry | Dispatch | Selective sync | Cleanup key |
| -------- | -------- | -------- | -------------- | ----------- |
| AWS | `OrderedDict` callables | Iterate dict order in `_sync_one_account` | `--aws-requested-syncs` | `AWS_ID` |
| GCP | string list | Handwritten `if` in `_sync_project_resources` | `--gcp-requested-syncs` ∩ Service Usage | `PROJECT_ID` |
| Azure | string list | `is_requested` in `_sync_one_subscription` | `--azure-requested-syncs` | `AZURE_SUBSCRIPTION_ID` |
| Microsoft | Entra / Defender lists | Entry-point calls | `--microsoft-requested-syncs` | tenant-scoped params |
| Kubernetes | none | Fixed sequence in `start_k8s_ingestion` | none | `CLUSTER_ID` |

## Failure modes the skill must prevent

| Failure | Guard in the skill |
| ------- | ------------------ |
| Sync before dependency nodes exist | Ordered registry / call site + dependency warnings |
| Flag accepted, nothing runs | GCP/Azure: name **and** `if` branch |
| One region fails → cleanup deletes all regions | `*_cleanup_safe` / skip cleanup on ambiguous read |
| Account A sync deletes Account B nodes | Tenant matcher + `scoped_cleanup=True` |

## Deliverables in the skill package

| File | Role |
| ---- | ---- |
| `SKILL.md` | Procedure agents auto-load |
| `references/provider-wiring.md` | File paths and per-cloud details |
| `references/tdd.md` | This short design (diagrams + scope) |

## Success criteria

- Agent faced with “add X to AWS/GCP/Azure/K8s” opens this skill instead of `create-module`.
- Resulting PR has schema **and** registry/order/cleanup wiring.
- Selective sync either inherits the parent name (child) or documents the new key (sibling).
