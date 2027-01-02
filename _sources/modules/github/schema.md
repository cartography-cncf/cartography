<!-- Generated from the data model. Do not edit manually. -->

## Github Schema

```mermaid
graph LR
    GitHubCodeOwnerRule -- CODEOWNER --> GitHubTeam
    GitHubCodeOwnerRule -- CODEOWNER --> GitHubUser
    GitHubContainerImage -- BUILT_FROM --> GitHubContainerImage
    GitHubContainerImage -- CONTAINS_IMAGE --> GitHubContainerImage
    GitHubContainerImage -- HAS_LAYER --> GitHubContainerImageLayer
    GitHubContainerImage -- HEAD --> GitHubContainerImageLayer
    GitHubContainerImage -- TAIL --> GitHubContainerImageLayer
    GitHubContainerImageAttestation -- ATTESTS --> GitHubContainerImage
    GitHubContainerImageLayer -- NEXT --> GitHubContainerImageLayer
    GitHubContainerImageTag -- IMAGE --> GitHubContainerImage
    GitHubDependabotAlert -- ASSIGNED_TO --> GitHubUser
    GitHubDependabotAlert -- DISMISSED_BY --> GitHubUser
    GitHubDependabotAlert -- FOUND_IN --> GitHubRepository
    GitHubDependabotAlert -- HAS_VULNERABILITY --> GitHubSecurityAdvisory
    GitHubDependencyGraphManifest -- HAS_DEP --> GitHubDependency
    GitHubDependencyGraphManifest -- MATCHES_CODEOWNER_RULE --> GitHubCodeOwnerRule
    GitHubEnvironment -- HAS_SECRET --> GitHubActionsSecret
    GitHubEnvironment -- HAS_VARIABLE --> GitHubActionsVariable
    GitHubOrganization -- AUTHORIZED_CREDENTIAL --> GitHubPersonalAccessToken
    GitHubOrganization -- HAS_WEBHOOK --> GitHubWebhook
    GitHubOrganization -- RESOURCE --> GitHubAction
    GitHubOrganization -- RESOURCE --> GitHubActionsSecret
    GitHubOrganization -- RESOURCE --> GitHubActionsVariable
    GitHubOrganization -- RESOURCE --> GitHubAppInstallation
    GitHubOrganization -- RESOURCE --> GitHubBranch
    GitHubOrganization -- RESOURCE --> GitHubBranchProtectionRule
    GitHubOrganization -- RESOURCE --> GitHubCodeOwnerRule
    GitHubOrganization -- RESOURCE --> GitHubContainerImage
    GitHubOrganization -- RESOURCE --> GitHubContainerImageAttestation
    GitHubOrganization -- RESOURCE --> GitHubContainerImageLayer
    GitHubOrganization -- RESOURCE --> GitHubContainerImageTag
    GitHubOrganization -- RESOURCE --> GitHubDependabotAlert
    GitHubOrganization -- RESOURCE --> GitHubDependencyGraphManifest
    GitHubOrganization -- RESOURCE --> GitHubEnvironment
    GitHubOrganization -- RESOURCE --> GitHubExternalIdentity
    GitHubOrganization -- RESOURCE --> GitHubOrganizationDomain
    GitHubOrganization -- RESOURCE --> GitHubPackage
    GitHubOrganization -- RESOURCE --> GitHubPersonalAccessToken
    GitHubOrganization -- RESOURCE --> GitHubRuleset
    GitHubOrganization -- RESOURCE --> GitHubRulesetRule
    GitHubOrganization -- RESOURCE --> GitHubSecurityAdvisory
    GitHubOrganization -- RESOURCE --> GitHubTeam
    GitHubOrganization -- RESOURCE --> GitHubWebhook
    GitHubOrganization -- RESOURCE --> GitHubWorkflow
    GitHubPackage -- HAS_IMAGE --> GitHubContainerImage
    GitHubPackage -- REPO_IMAGE --> GitHubContainerImageTag
    GitHubPersonalAccessToken -- CAN_ACCESS --> GitHubRepository
    GitHubPersonalAccessToken -- OWNED_BY --> GitHubUser
    GitHubRepository -- BRANCH --> GitHubBranch
    GitHubRepository -- HAS_CODEOWNER_RULE --> GitHubCodeOwnerRule
    GitHubRepository -- HAS_ENVIRONMENT --> GitHubEnvironment
    GitHubRepository -- HAS_MANIFEST --> GitHubDependencyGraphManifest
    GitHubRepository -- HAS_PACKAGE --> GitHubPackage
    GitHubRepository -- HAS_RULE --> GitHubBranchProtectionRule
    GitHubRepository -- HAS_RULESET --> GitHubRuleset
    GitHubRepository -- HAS_SECRET --> GitHubActionsSecret
    GitHubRepository -- HAS_VARIABLE --> GitHubActionsVariable
    GitHubRepository -- HAS_WEBHOOK --> GitHubWebhook
    GitHubRepository -- HAS_WORKFLOW --> GitHubWorkflow
    GitHubRepository -- LANGUAGE --> ProgrammingLanguage
    GitHubRepository -- OWNER --> GitHubOrganization
    GitHubRepository -- OWNER --> GitHubUser
    GitHubRepository -- REQUIRES --> GitHubDependency
    GitHubRepository -- REQUIRES --> PythonLibrary
    GitHubRuleset -- CONTAINS_RULE --> GitHubRulesetRule
    GitHubTeam -- ADMIN --> GitHubRepository
    GitHubTeam -- MAINTAIN --> GitHubRepository
    GitHubTeam -- MEMBER_OF --> GitHubTeam
    GitHubTeam -- MEMBER_OF_TEAM --> GitHubTeam
    GitHubTeam -- READ --> GitHubRepository
    GitHubTeam -- TRIAGE --> GitHubRepository
    GitHubTeam -- WRITE --> GitHubRepository
    GitHubUser -- ADMIN_OF --> GitHubOrganization
    GitHubUser -- COMMITTED_TO --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_ADMIN --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_MAINTAIN --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_MODERATE --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_READ --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_TRIAGE --> GitHubRepository
    GitHubUser -- DIRECT_COLLAB_WRITE --> GitHubRepository
    GitHubUser -- HAS_IDENTITY --> GitHubExternalIdentity
    GitHubUser -- MAINTAINER --> GitHubTeam
    GitHubUser -- MEMBER --> GitHubTeam
    GitHubUser -- MEMBER_OF --> GitHubOrganization
    GitHubUser -- MEMBER_OF --> GitHubTeam
    GitHubUser -- OUTSIDE_COLLAB_ADMIN --> GitHubRepository
    GitHubUser -- OUTSIDE_COLLAB_MAINTAIN --> GitHubRepository
    GitHubUser -- OUTSIDE_COLLAB_MODERATE --> GitHubRepository
    GitHubUser -- OUTSIDE_COLLAB_READ --> GitHubRepository
    GitHubUser -- OUTSIDE_COLLAB_TRIAGE --> GitHubRepository
    GitHubUser -- OUTSIDE_COLLAB_WRITE --> GitHubRepository
    GitHubUser -- OWNS --> GitHubPersonalAccessToken
    GitHubUser -- UNAFFILIATED --> GitHubOrganization
    GitHubWorkflow -- REFERENCES_SECRET --> GitHubActionsSecret
    GitHubWorkflow -- USES_ACTION --> GitHubAction
```

### GitHubAction

Schema for GitHub Actions used in workflows.

Uses GitHubOrganization as the sub-resource for cleanup scoping.
The relationship to GitHubWorkflow is in other_relationships.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Organization-scoped identifier derived from the raw `uses` reference. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| full_name |  | Action repository name in `owner/name` form. |
| is_local | Yes | Whether the workflow references a repository-local action. |
| is_pinned | Yes | Whether the action is pinned to a full commit SHA. |
| name | Yes | Action name or local action path. |
| owner | Yes | Owner of the referenced action repository, when applicable. |
| version |  | Tag, branch, or commit reference used by the workflow. |

#### Relationships

- `(:ZizmorFinding)-[:AFFECTS]->(:GitHubAction)`: Links a zizmor finding to the action it concerns.

Only findings whose location is a `uses` key resolve to an action, so this
relationship is absent for findings reported against a `run` block, a job's
permissions, or a workflow trigger.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubAction)`: Sub-resource relationship from action to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

- `(:GitHubWorkflow)-[:USES_ACTION]->(:GitHubAction)`: Relationship from action to the workflow that uses it.

### GitHubActionsSecret

A GitHub Actions secret at organization, repository, or environment scope.

GitHub exposes metadata but never the secret value.

> **Ontology Mapping**: This node uses the ontology label [`Secret`](#ontology-secret).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Scope-qualified GitHub Actions secret identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the secret metadata was created. |
| level |  | Secret scope: `organization`, `repository`, or `environment`. |
| name | Yes | Secret name. |
| updated_at |  | Timestamp when the secret metadata was last updated. |
| visibility |  | Organization secret visibility: `all`, `private`, or `selected`. |
| *_ont_created_at* | Yes | Normalized field sourced from `created_at`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_updated_at* | Yes | Normalized field sourced from `updated_at`. |

#### Relationships

- `(:GitHubEnvironment)-[:HAS_SECRET]->(:GitHubActionsSecret)`: Relationship from environment-level secret to its environment.

- `(:GitHubRepository)-[:HAS_SECRET]->(:GitHubActionsSecret)`: Links a GitHub repository to an Actions secret.

- `(:GitHubWorkflow)-[:REFERENCES_SECRET]->(:GitHubActionsSecret)`: Links a GitHub workflow to the secrets it references.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubActionsSecret)`: Scopes a GitHub resource to its organization.

### GitHubActionsVariable

A plaintext GitHub Actions variable at organization, repository, or environment scope.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Scope-qualified GitHub Actions variable identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the variable was created. |
| level |  | Variable scope: `organization`, `repository`, or `environment`. |
| name | Yes | Variable name. |
| updated_at |  | Timestamp when the variable was last updated. |
| value |  | Plaintext variable value returned by GitHub. |
| visibility |  | Organization variable visibility: `all`, `private`, or `selected`. |

#### Relationships

- `(:GitHubEnvironment)-[:HAS_VARIABLE]->(:GitHubActionsVariable)`: Relationship from environment-level variable to its environment.

- `(:GitHubRepository)-[:HAS_VARIABLE]->(:GitHubActionsVariable)`: Links a GitHub repository to an Actions variable.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubActionsVariable)`: Scopes a GitHub resource to its organization.

### GitHubAppInstallation

A GitHub App installed on an organization, with the permissions it was granted.

> **Ontology Mapping**: This node has the extra label `ThirdPartyApp` to enable
> cross-platform queries for third-party applications across providers.

> **Ontology Mapping**: This node uses the ontology label [`ThirdPartyApp`](#ontology-thirdpartyapp).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable identifier derived from the organization and installation ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| app_id | Yes | GitHub App ID. |
| app_slug | Yes | GitHub App slug. |
| client_id |  | GitHub App OAuth client ID. |
| created_at |  | Timestamp when the App was installed. |
| enabled |  | Whether the installation is active (not suspended). |
| events |  | Webhook events the App subscribes to. |
| html_url |  | Installation settings page URL. |
| installation_id | Yes | GitHub installation ID. |
| permissions |  | Granted permissions and access levels encoded as JSON. |
| repository_selection |  | Repositories the installation can access: `all` or `selected`. |
| suspended_at |  | Timestamp when the installation was suspended. |
| suspended_by |  | Login of the user who suspended the installation. |
| target_type |  | Account type the App is installed on, such as `Organization`. |
| updated_at |  | Timestamp when the installation was last updated. |
| write_permissions |  | Permissions granted with `write` or `admin` access. |
| *_ont_client_id* | Yes | Normalized field sourced from `client_id`. |
| *_ont_enabled* | Yes | Normalized field sourced from `enabled`. |
| *_ont_name* | Yes | Normalized field sourced from `app_slug`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:User)-[:AUTHORIZED]->(:GitHubAppInstallation)`: generated by analysis job `Ontology - User AUTHORIZED ThirdPartyApp linking`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | scopes | Property generated by analysis job: `Ontology - User AUTHORIZED ThirdPartyApp linking`. |

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubAppInstallation)`: Scopes a GitHub resource to its organization.

### GitHubBranch

A branch in a GitHub repository.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Repository-qualified GitHub branch identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name |  | Branch name. |

#### Relationships

- `(:GitHubRepository)-[:BRANCH]->(:GitHubBranch)`: Links a GitHub repository to one of its branches.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubBranch)`: Scopes a GitHub resource to its organization.

### GitHubBranchProtectionRule

A branch protection rule configured for a GitHub repository.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub branch protection rule ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| allows_deletions |  | Whether matching branches can be deleted. |
| allows_force_pushes |  | Whether matching branches allow force pushes. |
| dismisses_stale_reviews |  | Whether new commits dismiss stale pull request reviews. |
| is_admin_enforced |  | Whether repository administrators must follow the rule. |
| pattern |  | Branch name pattern protected by the rule. |
| protects_default_branch |  | Whether GitHub applies this rule to the repository's default branch. GitHub applies one rule per branch, so at most one rule per repository is true. |
| required_approving_review_count |  | Number of approving reviews required. |
| requires_approving_reviews |  | Whether pull requests require approving reviews. |
| requires_code_owner_reviews |  | Whether pull requests require a code owner review. |
| requires_commit_signatures |  | Whether matching branches require signed commits. |
| requires_linear_history |  | Whether matching branches require linear history. |
| requires_status_checks |  | Whether required status checks must pass. |
| requires_strict_status_checks |  | Whether branches must be current before status checks pass. |
| restricts_pushes |  | Whether pushes are restricted to selected actors. |
| restricts_review_dismissals |  | Whether review dismissal is restricted to selected actors. |

#### Relationships

- `(:GitHubRepository)-[:HAS_RULE]->(:GitHubBranchProtectionRule)`: Relationship: (GitHubRepository)-[:HAS_RULE]->(GitHubBranchProtectionRule)
A repository can have multiple protection rules (for different branch patterns).

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubBranchProtectionRule)`: Sub-resource relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubBranchProtectionRule).
Branch protection rules are scoped to the organization for cleanup purposes so
that a single GraphJob run cleans up rules from every repo in the org.

### GitHubCodeOwnerRule

A supported rule parsed from the effective CODEOWNERS file on a repository default branch.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable identifier derived from repository, source path, line, pattern, and owners. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| default_branch |  | Default branch used to locate CODEOWNERS. |
| line_number |  | Line number in the CODEOWNERS file. |
| owner_emails |  | Email addresses parsed from owner tokens. |
| owner_logins |  | GitHub user logins parsed from `@user` owners. |
| owner_team_slugs |  | GitHub team slugs parsed from `@organization/team` owners. |
| owners |  | Raw owner tokens parsed from the CODEOWNERS rule. |
| pattern |  | Path pattern parsed from the CODEOWNERS rule. |
| repo_name |  | Name of the containing repository. |
| repo_url | Yes | URL of the containing repository. |
| source_path |  | Path of the effective CODEOWNERS file. |
| unresolved_owners |  | Owner tokens that could not be classified as users, teams, or emails. |

#### Relationships

- `(:GitHubCodeOwnerRule)-[:CODEOWNER]->(:GitHubTeam)`: Links a CODEOWNERS rule to a resolved GitHub team.

- `(:GitHubCodeOwnerRule)-[:CODEOWNER]->(:GitHubUser)`: Links a CODEOWNERS rule to a resolved GitHub user.

- `(:GitHubRepository)-[:HAS_CODEOWNER_RULE]->(:GitHubCodeOwnerRule)`: Defines the `HAS_CODEOWNER_RULE` relationship between GitHub resources.

- `(:GitHubDependencyGraphManifest)-[:MATCHES_CODEOWNER_RULE]->(:GitHubCodeOwnerRule)`: Links a dependency manifest path to its effective CODEOWNERS rule.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_pattern | CODEOWNERS pattern that matched the path. |
    | matched_path | Repository-relative path matched by the CODEOWNERS rule. |

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubCodeOwnerRule)`: Scopes a GitHub resource to its organization.

### GitHubContainerImage

This node label is loaded by more than one sync path:

- A digest-addressed container image or manifest list stored in GitHub Container Registry.
- Build provenance attached to an image already present in the graph.

> **Conditional Labels**:
>
> - [`Image`](#ontology-image) (ontology label) when `type` equals `image`. A concrete single-platform container image.
> - [`ImageManifestList`](#ontology-imagemanifestlist) (ontology label) when `type` equals `manifest_list`. A cross-provider ImageManifestList resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Container image digest used as the stable identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| architecture |  | CPU architecture for a single-platform image. |
| child_image_digests |  | Platform image digests referenced by a manifest list. |
| digest | Yes | Container image manifest digest. |
| head_layer_diff_id |  | Uncompressed digest of the base layer. |
| label_provenance_version |  | Version of the image-config label provenance extraction last applied to this image. Images below the current version have their config re-read once. |
| layer_diff_ids |  | Ordered uncompressed layer digests for the image. |
| media_type |  | OCI or Docker manifest media type. |
| os |  | Operating system for a single-platform image. |
| parent_image_digest |  | Parent image digest resolved from provenance or image history. |
| parent_image_uri |  | Parent image URI derived from provenance or image history. |
| schema_version |  | Container manifest schema version. |
| source_file |  | Source definition file extracted from provenance. |
| source_path_uri |  | URL of the branch, folder or file inside the source repository that the image's `org.opencontainers.image.source` label names, e.g. `https://github.com/owner/repo/tree/main/services/api`. Set only when the label is not the repository URL itself. Cleared when an attestation supplies the source, because the label may name another repository. |
| source_revision |  | Source commit revision extracted from provenance. |
| source_uri | Yes | Normalized source repository URI extracted from provenance. |
| tail_layer_diff_id |  | Uncompressed digest of the topmost layer. |
| type | Yes | Image kind: `image` or `manifest_list`. |
| uri | Yes | Digest-qualified pullable URI in one package that holds the image. An image is keyed by its digest, so when several packages hold it, this is the one synced last; its HAS_IMAGE relationships from GitHubPackage record each package. |
| variant |  | Architecture variant for a single-platform image. |
| *_ont_architecture* | Yes | Normalized field sourced from `architecture`. |
| *_ont_digest* | Yes | Normalized field sourced from `digest`. |
| *_ont_os* | Yes | Normalized field sourced from `os`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_source_revision* | Yes | Normalized field sourced from `source_revision`. |
| *_ont_source_uri* | Yes | Normalized field sourced from `source_uri`. |
| *_ont_uri* | Yes | Normalized field sourced from `uri`. |
| *_ont_variant* | Yes | Normalized field sourced from `variant`. |

#### Relationships

- `(:GitHubContainerImageAttestation)-[:ATTESTS]->(:GitHubContainerImage)`: Links an attestation to the image digest it attests.

- `(:GitHubContainerImage)-[:BUILT_FROM]->(:GitHubContainerImage)`: Relationship from a GitHubContainerImage to its parent/base image.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | confidence | Parent image match confidence from 0.0 (lowest) to 1.0 (highest). |
    | from_attestation | Whether the parent image match was derived from an attestation. |
    | parent_image_uri | Parent image URI. |

- `(:GitHubContainerImage)-[:CONTAINS_IMAGE]->(:GitHubContainerImage)`: Relationship from a manifest list to its platform-specific child images.
Only applies to images with type="manifest_list".

- `(:PackageVersion)-[:DEPLOYED]->(:GitHubContainerImage)`: A canonical package version is deployed on a container image.

- `(:AWSECSContainer)-[:HAS_IMAGE]->(:GitHubContainerImage)`: Matches containers to GitHub Container Registry images by runtime digest (imageDigest).

- `(:AWSLambda)-[:HAS_IMAGE]->(:GitHubContainerImage)`

- `(:AzureContainerAppContainer)-[:HAS_IMAGE]->(:GitHubContainerImage)`: A container app container uses a GitHub container image with the same digest.

- `(:AzureContainerInstance)-[:HAS_IMAGE]->(:GitHubContainerImage)`: An Azure container uses a GitHub container image with the same digest.

- `(:AzureFunctionApp)-[:HAS_IMAGE]->(:GitHubContainerImage)`: An Azure Function App uses a GitHub container image with the same digest.

- `(:GCPCloudRunJobContainer)-[:HAS_IMAGE]->(:GitHubContainerImage)`

- `(:GCPCloudRunServiceContainer)-[:HAS_IMAGE]->(:GitHubContainerImage)`

- `(:GitHubPackage)-[:HAS_IMAGE]->(:GitHubContainerImage)`: Links a container image to the package (registry repository) that hosts it.

- `(:KubernetesContainer)-[:HAS_IMAGE]->(:GitHubContainerImage)`: Links a container to the image it runs, hosted in GitHub Container Registry.

- `(:RailwayDeployment)-[:HAS_IMAGE]->(:GitHubContainerImage)`: Links a Railway deployment to a GitHub registry image by immutable digest.

- `(:GitHubContainerImage)-[:HAS_LAYER]->(:GitHubContainerImageLayer)`: Relationship from an image to its constituent layers.
Only applies to single-image manifests (type="image").

- `(:ComputeService)-[:HAS_RUNTIME_IMAGE]->(:GitHubContainerImage)`: generated by analysis job `Workload HAS_RUNTIME_IMAGE inventory analysis`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | exposed_internet | Property generated by analysis job: `Workload HAS_RUNTIME_IMAGE inventory analysis`. |

- `(:GitHubContainerImage)-[:HEAD]->(:GitHubContainerImageLayer)`: Links a container image to its base layer.

- `(:GitHubContainerImageTag)-[:IMAGE]->(:GitHubContainerImage)`: Links a GitHub container image tag to the image it identifies.

- `(:GitHubContainerImage)-[:PACKAGED_BY]->(:GitHubWorkflow)`: Links an image to the GitHub workflow that packaged it.

- `(:GitHubContainerImage)-[:PACKAGED_FROM]->(:GitHubRepository)`: Links an image to the GitHub repository that produced it. MatchLink for CircleCI fallback matching: (Image)-[:PACKAGED_FROM]->(GitHubRepository).

Matches Image.digest to the specific image identified by the matcher, and
GitHubRepository.id to the (normalized) repo URL from the CircleCI run's vcs block.
Keyed on GitHubRepository.id (the canonical HTTPS URL) to stay consistent with the
existing GitHub provenance matcher.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | command_similarity | Similarity score between image build commands and Dockerfile commands. |
    | confidence | Confidence score for the image-to-repository match. |
    | dockerfile_path | Path of the Dockerfile associated with the image. |
    | match_method | Method used to link the image to the repository. |
    | matched_commands | Number of image build commands matched to Dockerfile commands. |
    | source_revision | Property generated by analysis job: `Image PACKAGED_FROM repository via AWS CodeBuild`. |
    | total_commands | Command count used to normalize the Dockerfile comparison. |

- `(:Container)-[:RESOLVED_IMAGE]->(:GitHubContainerImage)`: generated by analysis job `Container RESOLVED_IMAGE analysis`.

- `(:Function)-[:RESOLVED_IMAGE]->(:GitHubContainerImage)`: generated by analysis job `Function RESOLVED_IMAGE analysis`.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImage)`: Sub-resource relationship from GitHubContainerImage to GitHubOrganization.
Images are scoped to organizations for cleanup and to allow cross-package
deduplication.

- `(:GitHubContainerImage)-[:TAIL]->(:GitHubContainerImageLayer)`: Links a container image to its topmost layer.

### GitHubContainerImageAttestation

A SLSA provenance attestation for a GitHub Container Registry image.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Attestation ID returned by the GitHub Attestations API. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| attests_digest | Yes | Container image digest attested by the statement. |
| bundle_id |  | Attestation bundle identifier. |
| predicate_type | Yes | In-toto predicate type URI. |
| source_file |  | Source definition file extracted from the predicate. |
| source_revision |  | Source commit revision extracted from the predicate. |
| source_uri |  | Normalized source repository URI extracted from the predicate. |

#### Relationships

- `(:GitHubContainerImageAttestation)-[:ATTESTS]->(:GitHubContainerImage)`: Links an attestation to the image digest it attests.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageAttestation)`: Scopes a GitHub resource to its organization.

### GitHubContainerImageLayer

An uncompressed container image layer identified by its diff ID.

> **Ontology Mapping**: Some schema variants may also use the ontology label [`ImageLayer`](#ontology-imagelayer).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Uncompressed layer diff ID used as the stable identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| diff_id | Yes | Uncompressed layer content digest used for deduplication. |
| digest | Yes | Compressed layer digest from the image manifest. |
| history |  | Image configuration history entry for the layer. |
| is_empty |  | Whether the layer makes no filesystem changes. |
| media_type |  | OCI or Docker media type of the compressed layer. |
| size |  | Compressed layer size in bytes. |

#### Relationships

- `(:GitHubContainerImage)-[:HAS_LAYER]->(:GitHubContainerImageLayer)`: Relationship from an image to its constituent layers.
Only applies to single-image manifests (type="image").

- `(:GitHubContainerImage)-[:HEAD]->(:GitHubContainerImageLayer)`: Links a container image to its base layer.

- `(:GitHubContainerImageLayer)-[:NEXT]->(:GitHubContainerImageLayer)`: Linked-list ordering: each layer points to the next layer(s) it appears
immediately before in some image stack.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageLayer)`: Sub-resource relationship from GitHubContainerImageLayer to GitHubOrganization.

- `(:GitHubContainerImage)-[:TAIL]->(:GitHubContainerImageLayer)`: Links a container image to its topmost layer.

### GitHubContainerImageTag

A mutable GitHub Container Registry tag that resolves to an image digest.

> **Ontology Mapping**: This node uses the ontology label [`ImageTag`](#ontology-imagetag).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Fully qualified container image tag URI. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| digest | Yes | Image digest currently referenced by the tag. |
| image_pushed_at |  | Timestamp when GitHub reports the image was pushed. |
| name | Yes | Container image tag name. |
| package_id |  | Identifier of the containing GitHub package. |
| uri | Yes | Fully qualified pullable tag URI. |

#### Relationships

- `(:GitHubContainerImageTag)-[:IMAGE]->(:GitHubContainerImage)`: Links a GitHub container image tag to the image it identifies.

- `(:GitHubPackage)-[:REPO_IMAGE]->(:GitHubContainerImageTag)`: Generic cross-registry edge from ContainerRegistry to ImageTag.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageTag)`: Scopes a GitHub resource to its organization.

### GitHubDependabotAlert

A GitHub Dependabot vulnerability alert for a repository dependency.

An alert is not labeled [`CVE`](#ontology-cve). The `GitHubSecurityAdvisory` it
links to through `HAS_VULNERABILITY` carries that label, so each CVE is one node
in each organization rather than one node per alert. The alert still writes its
advisory-level fields, which are deprecated and will be removed in v1.0.0.

> **Ontology Mapping**: This node uses the ontology label [`SecurityIssue`](#ontology-securityissue).

> **Additional Labels**: This node also uses `Risk`.

> **Additional Label Definitions**:
>
> - `Risk`: A node participating in the shared Risk graph interface.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Dependabot alert web URL used as the stable identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| advisory_cve_id | Yes | Deprecated duplicate of `cve_id`. Read `cve_id` on the alert or on its `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_description |  | Deprecated. Read `advisory_description` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_ghsa_id | Yes | Deprecated. Read `advisory_ghsa_id` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_published_at |  | Deprecated. Read `advisory_published_at` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_summary |  | Deprecated. Read `advisory_summary` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_updated_at |  | Deprecated. Read `advisory_updated_at` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| advisory_withdrawn_at |  | Deprecated. Read `advisory_withdrawn_at` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| created_at |  | Timestamp when the alert was created. |
| cve_id | Yes | CVE identifier of the alert's advisory, when available. |
| cvss_score |  | Deprecated. Read `cvss_score` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cvss_v3_score |  | Deprecated. Read `cvss_v3_score` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cvss_v3_vector_string |  | Deprecated. Read `cvss_v3_vector_string` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cvss_v4_score |  | Deprecated. Read `cvss_v4_score` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cvss_v4_vector_string |  | Deprecated. Read `cvss_v4_vector_string` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cvss_vector_string |  | Deprecated. Read `cvss_vector_string` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| cwe_ids |  | Deprecated. Read `cwe_ids` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| dependency_manifest_path | Yes | Manifest path where GitHub found the dependency. |
| dependency_package_ecosystem | Yes | Package ecosystem of the vulnerable dependency. |
| dependency_package_name | Yes | Name of the vulnerable package. |
| dependency_scope |  | Dependency scope reported by GitHub. |
| dismissed_at |  | Timestamp when the alert was dismissed. |
| dismissed_comment |  | GitHub dismissal comment, when applicable. |
| dismissed_reason |  | GitHub dismissal reason, when applicable. |
| epss_percentage |  | Deprecated. Read `epss_percentage` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| epss_percentile |  | Deprecated. Read `epss_percentile` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| first_patched_version |  | First patched package version, when known. |
| fixed_at |  | Timestamp when the alert was fixed. |
| has_cve |  | Deprecated. Read `has_cve` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| html_url |  | GitHub web URL for the alert. |
| identifiers |  | Deprecated. Read `identifiers` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| number | Yes | Repository-local Dependabot alert number. |
| references |  | Deprecated. Read `references` on the alert's `GitHubSecurityAdvisory`. Will be removed in v1.0.0. |
| repository_full_name |  | Affected repository name in `owner/name` form. |
| repository_name |  | Name of the affected repository. |
| repository_url | Yes | URL of the affected repository. |
| severity | Yes | Severity of the vulnerable version range that the alert matched, or the advisory's severity when GitHub omits it. |
| state | Yes | Alert state: `open`, `fixed`, `dismissed`, or `auto_dismissed`. |
| updated_at |  | Timestamp when the alert was last updated. |
| url |  | GitHub REST API URL for the alert. |
| vulnerable_version_range |  | Affected package version range. |

#### Relationships

- `(:GitHubDependabotAlert)-[:ASSIGNED_TO]->(:GitHubUser)`: Links a Dependabot alert to an assigned GitHub user.

- `(:GitHubDependabotAlert)-[:DISMISSED_BY]->(:GitHubUser)`: Links a Dependabot alert to the GitHub user who dismissed it.

- `(:GitHubDependabotAlert)-[:FOUND_IN]->(:GitHubRepository)`: Links a Dependabot alert to its GitHub repository.

- `(:GitHubDependabotAlert)-[:HAS_VULNERABILITY]->(:GitHubSecurityAdvisory)`: Links a Dependabot alert to the security advisory it reports.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubDependabotAlert)`: Scopes a GitHub resource to its organization.

### GitHubDependency

A GitHub dependency is a globally shared package node: the same canonical
`name|requirements` is referenced by many repositories across many orgs, so
we cannot scope its node-level cleanup to a single tenant without risking
cross-tenant deletes (see PythonLibrary for the same pattern). Cleanup is
therefore unscoped and runs once per sync cycle from
`cleanup_global_resources`. The links to repositories (REQUIRES) and to
manifests (HAS_DEP) are modeled as `other_relationships`.

The primary label is `GitHubDependency` so that this module's unscoped
cleanup only ever reaps nodes it ingested itself. `Dependency` is the shared
ontology label carried by every dependency producer (Semgrep, SocketDev,
...); it must stay a secondary label here, otherwise github's cleanup would
delete other modules' `Dependency` nodes (see issue #3035).

> **Additional Labels**: This node also uses `Dependency`.

> **Additional Label Definitions**:
>
> - `Dependency`: A node participating in the shared Dependency graph interface.

> **Ontology Projection**: `GitHubDependency` contributes data to canonical [`PackageVersion`](#ontology-packageversion) nodes.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Canonical dependency name, optionally combined with its requirement string. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| ecosystem |  | Normalized package ecosystem. |
| manifest_file |  | Name of the manifest that declares the dependency. |
| name |  | Ecosystem-normalized dependency name. |
| normalized_id | Yes | Normalized package identifier used for ontology matching. |
| original_name |  | Package name as reported by the GitHub dependency graph. |
| package_manager |  | Package manager reported by the GitHub dependency graph. |
| purl |  | Package URL returned by GitHub when available. |
| requirements |  | Original dependency requirement string. |
| source |  | Version source: `dependency_graph` for GitHub data or `lockfile` for lockfile fallback. |
| type |  | Package URL type when an exact version is known. |
| version |  | Exact package version when one can be resolved. |
| version_confidence |  | Derived version certainty: `exact`, `range`, or `unknown`. |

#### Relationships

- `(:PackageVersion)-[:DETECTED_AS]->(:GitHubDependency)`: A canonical package version was detected as a GitHub dependency.

- `(:GitHubDependencyGraphManifest)-[:HAS_DEP]->(:GitHubDependency)`: Links a dependency manifest to a dependency it declares.

- `(:GitHubRepository)-[:REQUIRES]->(:GitHubDependency)`: Links a GitHub repository to a software dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | manifest_path | Path to the dependency manifest. |
    | requirements | Original dependency requirement string. |

### GitHubDependencyGraphManifest

A dependency manifest reported by the GitHub dependency graph.

> **Additional Labels**: This node also uses `DependencyGraphManifest`.

> **Additional Label Definitions**:
>
> - `DependencyGraphManifest`: Compatibility label for the deprecated `DependencyGraphManifest` github node label. Use `GitHubDependencyGraphManifest` instead. Scheduled for removal in v1.0.0.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Identifier composed from repository URL and manifest path. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| blob_path |  | Manifest path returned by the GitHub dependency graph. |
| dependencies_count |  | Number of dependencies reported for the manifest. |
| filename |  | Manifest file name. |
| repo_relative_path | Yes | Normalized repository-relative manifest path. |
| repo_url |  | URL of the containing repository. |

#### Relationships

- `(:GitHubDependencyGraphManifest)-[:HAS_DEP]->(:GitHubDependency)`: Links a dependency manifest to a dependency it declares.

- `(:GitHubRepository)-[:HAS_MANIFEST]->(:GitHubDependencyGraphManifest)`: Defines the `HAS_MANIFEST` relationship between GitHub resources.

- `(:GitHubDependencyGraphManifest)-[:MATCHES_CODEOWNER_RULE]->(:GitHubCodeOwnerRule)`: Links a dependency manifest path to its effective CODEOWNERS rule.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | match_pattern | CODEOWNERS pattern that matched the path. |
    | matched_path | Repository-relative path matched by the CODEOWNERS rule. |

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubDependencyGraphManifest)`: Sub-resource relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubDependencyGraphManifest).
Manifests are scoped to the organization for cleanup purposes so that a single
GraphJob run cleans up manifests from every repo in the org.

### GitHubEnvironment

Schema for GitHub deployment environments.

Uses GitHubOrganization as the sub-resource for cleanup scoping.
The relationship to GitHubRepository is in other_relationships.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub deployment environment ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the environment was created. |
| html_url |  | Web URL for the environment settings. |
| name | Yes | Deployment environment name. |
| updated_at |  | Timestamp when the environment was last updated. |

#### Relationships

- `(:GitHubRepository)-[:HAS_ENVIRONMENT]->(:GitHubEnvironment)`: Relationship from environment to its repository.

- `(:GitHubEnvironment)-[:HAS_SECRET]->(:GitHubActionsSecret)`: Relationship from environment-level secret to its environment.

- `(:GitHubEnvironment)-[:HAS_VARIABLE]->(:GitHubActionsVariable)`: Relationship from environment-level variable to its environment.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubEnvironment)`: Sub-resource relationship from environment to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

### GitHubExternalIdentity

An organization's federated identity, optionally linked to a GitHub account.

SAML NameIDs retain their provider meaning independently of GitHub public
and verified-domain emails. Email-shaped NameIDs can link organization
members to an existing canonical User when the match is unambiguous.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Organization URL and GitHub external identity node ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| saml_name_id |  | SAML NameID supplied by the organization's identity provider; not necessarily an email address. |
| saml_name_id_normalized |  | Trimmed, lowercase SAML NameID for canonical email matching; the original value remains in saml_name_id. |

#### Relationships

- `(:GitHubUser)-[:HAS_IDENTITY]->(:GitHubExternalIdentity)`: Links a GitHub account to its organization-specific external identity.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubExternalIdentity)`: Scopes an external identity to the organization that federates it.

### GitHubOrganization

An organization in GitHub.

> **Ontology Mapping**: This node uses the ontology label [`Tenant`](#ontology-tenant).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub organization URL. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| actions_allowed_actions |  | Actions and reusable workflows that may run: `all`, `local_only` or `selected`. |
| actions_can_approve_pull_request_reviews |  | Whether workflows can create or approve pull requests. |
| actions_default_workflow_permissions |  | Default `GITHUB_TOKEN` permissions for workflows: `read` or `write`. |
| actions_enabled_repositories |  | Repositories where GitHub Actions may run: `all`, `none` or `selected`. |
| actions_github_owned_allowed |  | Whether GitHub-owned actions are allowed when `actions_allowed_actions` is `selected`. |
| actions_patterns_allowed |  | Action and reusable workflow patterns allowed when `actions_allowed_actions` is `selected`. |
| actions_sha_pinning_required |  | Whether workflows must pin actions to a full-length commit SHA. |
| actions_verified_allowed |  | Whether Marketplace actions from verified creators are allowed when `actions_allowed_actions` is `selected`. |
| advanced_security_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether GitHub Advanced Security is enabled on new repositories. |
| copilot_cli |  | Copilot in the CLI policy: `enabled`, `disabled` or `unconfigured`. |
| copilot_ide_chat |  | Copilot Chat in the IDE policy: `enabled`, `disabled` or `unconfigured`. |
| copilot_plan_type |  | Copilot plan for the organization, such as `business` or `enterprise`. |
| copilot_platform_chat |  | Copilot Chat on GitHub.com policy: `enabled`, `disabled` or `unconfigured`. |
| copilot_public_code_suggestions |  | Whether Copilot may suggest code matching public code: `allow`, `block` or `unconfigured`. |
| copilot_seat_count |  | Total number of assigned Copilot seats. |
| copilot_seat_management_setting |  | Copilot seat assignment mode: `assign_all`, `assign_selected`, `disabled` or `unconfigured`. |
| default_repository_permission |  | Base permission members get on every repository: `read`, `write`, `admin` or `none`. |
| dependabot_alerts_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether Dependabot alerts are enabled on new repositories. |
| dependabot_security_updates_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether Dependabot security updates are enabled on new repositories. |
| dependency_graph_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether the dependency graph is enabled on new repositories. |
| deploy_keys_enabled_for_repositories |  | Whether repositories can use deploy keys. |
| ip_allow_list_enabled |  | Whether the organization IP allow list is enabled. |
| is_verified |  | Whether GitHub shows the organization as verified through a verified domain. |
| members_can_create_internal_repositories |  | Whether members can create internal repositories. GitHub Enterprise only. |
| members_can_create_private_repositories |  | Whether members can create private repositories. |
| members_can_create_public_pages |  | Whether members can publish public GitHub Pages sites. |
| members_can_create_public_repositories |  | Whether members can create public repositories. |
| members_can_create_repositories |  | Whether members can create repositories of any visibility. |
| members_can_fork_private_repositories |  | Whether members can fork private and internal repositories. |
| name |  | Organization display name. |
| notification_delivery_restricted |  | Whether email notifications may only be delivered to verified or approved domains. |
| secret_scanning_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether secret scanning is enabled on new repositories. |
| secret_scanning_push_protection_custom_link_enabled |  | Whether push protection blocks show a custom organization link. |
| secret_scanning_push_protection_enabled_for_new_repositories |  | Deprecated by GitHub in favor of code security configurations. Whether secret scanning push protection is enabled on new repositories. |
| two_factor_requirement_enabled |  | Whether members, outside collaborators and billing managers must use two-factor authentication. Visible to organization owners only. |
| username | Yes | GitHub organization login. |
| verified_domain_count |  | Number of verified domains on the organization. Null when the domain list was unavailable. |
| web_commit_signoff_required |  | Whether commits made in the web interface require a sign-off. |
| *_ont_name* | Yes | Normalized field sourced from `username`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:GitHubUser)-[:ADMIN_OF]->(:GitHubOrganization)`: Identifies a user as an administrator of a GitHub organization.

- `(:CircleCIOrganization)-[:ASSOCIATED_WITH]->(:GitHubOrganization)`: The CircleCI organization is associated with a matching GitHub organization.

- `(:GitHubOrganization)-[:AUTHORIZED_CREDENTIAL]->(:GitHubPersonalAccessToken)`: An organization that accepts a classic personal access token: its SAML SSO
authorization on GitHub Enterprise Cloud, or the owner's membership on GitHub
Enterprise Server.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | credential_accessed_at | Timestamp of the latest access event for this authorization. |
    | credential_authorized_at | Timestamp when the token was authorized for this organization. |
    | credential_id | ID of this organization's SAML SSO authorization of the token. Revoke the token's access to the organization with `DELETE /orgs/{org}/credential-authorizations/{credential_id}`. Unset on GitHub Enterprise Server. |

- `(:OktaApplication)-[:FEDERATES_TO]->(:GitHubOrganization)`: Links an Okta GitHub Cloud app to the GitHub organization it signs users into.
Cartography considers `OktaApplication` nodes with `name` `githubcloud` and
links `settings_app_github_org` to `GitHubOrganization.username`, only when
exactly one organization matches. Matching is case-insensitive, and
`matched_on` is `settings.app.githubOrg`.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | matched_on | Okta app setting that names the tenant, such as settings.app.domain. |
    | sign_on_mode | Okta sign-on mode of the app, such as SAML_2_0 or BROWSER_PLUGIN. |

- `(:GitHubOrganization)-[:HAS_WEBHOOK]->(:GitHubWebhook)`: Links an organization to a webhook configured at the organization level.

- `(:GitHubUser)-[:MEMBER_OF]->(:GitHubOrganization)`: Links a GitHub user to an organization where the user is a member.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

- `(:GitHubRepository)-[:OWNER]->(:GitHubOrganization)`: Links a GitHub repository to its owner.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubAction)`: Sub-resource relationship from action to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubActionsSecret)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubActionsVariable)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubAppInstallation)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubBranch)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubBranchProtectionRule)`: Sub-resource relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubBranchProtectionRule).
Branch protection rules are scoped to the organization for cleanup purposes so
that a single GraphJob run cleans up rules from every repo in the org.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubCodeOwnerRule)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImage)`: Sub-resource relationship from GitHubContainerImage to GitHubOrganization.
Images are scoped to organizations for cleanup and to allow cross-package
deduplication.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageAttestation)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageLayer)`: Sub-resource relationship from GitHubContainerImageLayer to GitHubOrganization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubContainerImageTag)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubDependabotAlert)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubDependencyGraphManifest)`: Sub-resource relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubDependencyGraphManifest).
Manifests are scoped to the organization for cleanup purposes so that a single
GraphJob run cleans up manifests from every repo in the org.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubEnvironment)`: Sub-resource relationship from environment to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubExternalIdentity)`: Scopes an external identity to the organization that federates it.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubOrganizationDomain)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubPackage)`: Sub-resource relationship from GitHubPackage to GitHubOrganization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubPersonalAccessToken)`: Scopes a fine-grained GitHub personal access token to the organization it was granted access to.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubRuleset)`: Relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubRuleset)
Used for cleanup - rulesets belong to an organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubRulesetRule)`: Relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubRulesetRule)
Used for cleanup - ruleset rules belong to an organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubSecurityAdvisory)`: Scopes a security advisory to the organization whose alerts report it.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubTeam)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubWebhook)`: Scopes a GitHub resource to its organization.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubWorkflow)`: Sub-resource relationship from workflow to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

- `(:GitHubUser)-[:UNAFFILIATED]->(:GitHubOrganization)`: Links an enterprise owner to an organization where the user is not a member.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

### GitHubOrganizationDomain

A verified or approved domain configured on a GitHub organization.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub GraphQL node ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the domain was added. |
| domain | Yes | Domain name. |
| is_approved |  | Whether an organization owner approved the domain without verifying ownership. |
| is_required_for_policy_enforcement |  | Whether the domain is needed to enforce the organization notification restriction policy. |
| is_verified |  | Whether the organization proved ownership of the domain with a DNS record. |
| updated_at |  | Timestamp when the domain was last updated. |

#### Relationships

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubOrganizationDomain)`: Scopes a GitHub resource to its organization.

### GitHubPackage

A container package hosted in GitHub Container Registry.

> **Ontology Mapping**: This node uses the ontology label [`ContainerRegistry`](#ontology-containerregistry).

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub package web URL. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the package was created. |
| html_url | Yes | GitHub web URL for the package. |
| name | Yes | GitHub package name. |
| package_type | Yes | Package type, normally `container` for GHCR. |
| updated_at |  | Timestamp when the package was last updated. |
| uri | Yes | Pullable package URI without a tag or digest. |
| visibility |  | Package visibility: `public` or `private`. |

#### Relationships

- `(:GitHubPackage)-[:HAS_IMAGE]->(:GitHubContainerImage)`: Links a container image to the package (registry repository) that hosts it.

- `(:GitHubRepository)-[:HAS_PACKAGE]->(:GitHubPackage)`: Links a package to the repository that owns it. Best-effort — not every
package payload has a `repository` field.

- `(:GitHubPackage)-[:REPO_IMAGE]->(:GitHubContainerImageTag)`: Generic cross-registry edge from ContainerRegistry to ImageTag.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubPackage)`: Sub-resource relationship from GitHubPackage to GitHubOrganization.

### GitHubPersonalAccessToken

This node label is loaded by more than one sync path:

- A classic GitHub personal access token that one or more organizations accept.

On GitHub Enterprise Cloud, an organization accepts a token through its SAML SSO
credential authorization. On GitHub Enterprise Server, which has no credential
authorizations, an organization accepts the token of each member, and the
tokens come from a collector snapshot of `GET /admin/tokens`.

The node carries no sub-resource relationship: one token can be accepted by
several organizations that are synced separately, and an organization-scoped
cleanup would delete a token another organization still accepts. Each
organization's acceptance is an `AUTHORIZED_CREDENTIAL` MatchLink cleaned up
per organization, and the node is deleted once no acceptance remains.
- A fine-grained GitHub personal access token granted access to an organization. Classic tokens use GitHubClassicPersonalAccessTokenSchema.

> **Ontology Mapping**: This node uses the ontology label [`APIKey`](#ontology-apikey).

> **Additional Labels**: Some schema variants may also use `GitHubClassicPersonalAccessToken`.

> **Additional Label Definitions**:
>
> - `GitHubClassicPersonalAccessToken`: A github node participating in the shared GitHubClassicPersonalAccessToken graph interface.

> **Conditional Labels**:
>
> - `GitHubClassicPersonalAccessToken` when `token_kind` equals `classic`. A github node participating in the shared GitHubClassicPersonalAccessToken graph interface.
> - `GitHubFineGrainedPersonalAccessToken` when `token_kind` equals `fine_grained`. A github node participating in the shared GitHubFineGrainedPersonalAccessToken graph interface.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Stable identifier. Fine-grained PATs are keyed by the organization's access grant, since a fine-grained PAT has a single resource owner. Classic PATs are keyed `{server_url}/classic-personal-access-tokens/{token_id}`, so one token accepted by several organizations is one node. The token ID is GitHub's `authorized_credential_id` on GitHub Enterprise Cloud and the `GET /admin/tokens` ID on GitHub Enterprise Server. When GitHub omits `authorized_credential_id`, the ID falls back to the organization's `credential-authorizations/{credential_id}`. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| access_granted_at |  | Timestamp when fine-grained PAT access to the organization was granted. |
| created_at |  | Timestamp when a classic PAT from a GitHub Enterprise Server snapshot was created. |
| credential_accessed_at |  | Timestamp of the latest classic PAT SAML authorization access event, as reported by the most recently synced organization. Each organization's own value is on its `AUTHORIZED_CREDENTIAL` edge. |
| credential_authorized_at |  | Timestamp when a classic PAT was authorized for SAML SSO, as reported by the most recently synced organization. Each organization's own value is on its `AUTHORIZED_CREDENTIAL` edge. |
| expires_at |  | Token or credential authorization expiration timestamp. |
| last_used_at |  | Timestamp when a fine-grained PAT last called the GitHub API. |
| owner_login | Yes | Login of the GitHub user who owns the token. |
| permissions |  | Fine-grained PAT permission details encoded as JSON. |
| repository_selection |  | Fine-grained PAT repository selection, such as `all` or `selected`. |
| scopes |  | OAuth scopes of a classic PAT. |
| token_id | Yes | Token ID: the fine-grained PAT ID, or the classic PAT ID from a GitHub Enterprise Server snapshot. |
| token_kind | Yes | Token kind: `fine_grained` or `classic`. |
| token_name | Yes | Token name: the fine-grained PAT name, the note of a classic PAT from a GitHub Enterprise Server snapshot, or `<owner> (classic PAT)`. |
| *_ont_created_at* | Yes | Normalized field sourced from `access_granted_at`. |
| *_ont_expires_at* | Yes | Normalized field sourced from `expires_at`. |
| *_ont_last_used_at* | Yes | Normalized field sourced from `last_used_at`. |
| *_ont_name* | Yes | Normalized field sourced from `token_name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_type* | Yes | Normalized field sourced from `token_kind`. |

#### Relationships

- `(:GitHubOrganization)-[:AUTHORIZED_CREDENTIAL]->(:GitHubPersonalAccessToken)`: An organization that accepts a classic personal access token: its SAML SSO
authorization on GitHub Enterprise Cloud, or the owner's membership on GitHub
Enterprise Server.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | credential_accessed_at | Timestamp of the latest access event for this authorization. |
    | credential_authorized_at | Timestamp when the token was authorized for this organization. |
    | credential_id | ID of this organization's SAML SSO authorization of the token. Revoke the token's access to the organization with `DELETE /orgs/{org}/credential-authorizations/{credential_id}`. Unset on GitHub Enterprise Server. |

- `(:GitHubPersonalAccessToken)-[:CAN_ACCESS]->(:GitHubRepository)`: Links a personal access token to a repository it can access.

- `(:GitHubPersonalAccessToken)-[:OWNED_BY]->(:GitHubUser)`: Links a GitHub personal access token to its owning user.

- `(:GitHubUser)-[:OWNS]->(:GitHubPersonalAccessToken)`: Deprecated compatibility edge from a GitHub user to a personal access token.

- `(:User)-[:OWNS]->(:GitHubPersonalAccessToken)`: generated by analysis job `Ontology - User OWNS APIKey linking`.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubPersonalAccessToken)`: Scopes a fine-grained GitHub personal access token to the organization it was granted access to.

### GitHubRepository

This node label is loaded by more than one sync path:

- A source code repository hosted in GitHub.
- Records on an existing GitHubRepository whether its CODEOWNERS file could be read. The repository sync owns the node and its cleanup.

> **Ontology Mapping**: Some schema variants may also use the ontology label [`CodeRepository`](#ontology-coderepository).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub repository URL. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| advanced_security_enabled |  | Whether GitHub Advanced Security is enabled. |
| archived |  | Whether the repository is archived. |
| branch_protection_rules_visible |  | Whether the sync could read the repository's branch protection rules. When false, a missing rule means unknown, not unprotected. |
| code_security_enabled |  | Whether GitHub Code Security is enabled. |
| codeowners_readable |  | Whether the CODEOWNERS sync could read every CODEOWNERS location on the default branch. When false, a missing CODEOWNERS rule means unknown, not absent. |
| createdat |  | Timestamp when the repository was created. |
| defaultbranch |  | Default branch name. |
| defaultbranchid |  | GitHub node ID of the default branch. |
| dependabot_security_updates_enabled |  | Whether Dependabot security updates are enabled. |
| description |  | Repository description. |
| disabled |  | Whether the repository is disabled. |
| fork |  | Whether the repository is a fork. |
| fullname |  | Repository name in `owner/name` form. |
| giturl | Yes | Repository `git://` clone URL. |
| homepage |  | Repository homepage URL. |
| locked |  | Whether the repository is locked. |
| name | Yes | Repository name. |
| parent |  | Web URL of the repository this repository was forked from. |
| primarylanguage |  | Primary programming language reported by GitHub. |
| private |  | Whether the repository is private. |
| pushedat |  | Timestamp when the repository was last pushed to. Null when GitHub doesn't report one. |
| rulesets_visible |  | Whether the sync could read the repository's rulesets. When false, a missing ruleset means unknown, not unprotected. |
| secret_scanning_enabled |  | Whether secret scanning is enabled. |
| secret_scanning_non_provider_patterns_enabled |  | Whether secret scanning also detects generic, non-provider secret patterns. |
| secret_scanning_push_protection_enabled |  | Whether secret scanning push protection blocks pushes that contain secrets. |
| secret_scanning_validity_checks_enabled |  | Whether secret scanning checks detected secrets for validity. |
| sshurl | Yes | Repository SSH clone URL. |
| updatedat |  | Timestamp when the repository was last updated. |
| url | Yes | Repository web URL. |
| visibility |  | Repository visibility: `public`, `private` or `internal`. |
| *_ont_archived* | Yes | Normalized field sourced from `archived`. |
| *_ont_default_branch* | Yes | Normalized field sourced from `defaultbranch`. |
| *_ont_description* |  | Normalized field sourced from `description`. |
| *_ont_fork* | Yes | Normalized field sourced from `fork`. |
| *_ont_fullname* | Yes | Normalized field sourced from `fullname`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_public* | Yes | Normalized field sourced from `private`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_url* | Yes | Normalized field sourced from `url`. |

#### Relationships

- `(:GitHubTeam)-[:ADMIN]->(:GitHubRepository)`: Grants a GitHub team administrative access to a repository.

- `(:GitHubRepository)-[:ASSUMED_ROLE_WITH_WEB_IDENTITY]->(:AWSRole)`: MatchLink schema for ASSUMED_ROLE_WITH_WEB_IDENTITY relationships from GitHub Actions to AWS roles.
Creates relationships like: (GitHubRepository)-[:ASSUMED_ROLE_WITH_WEB_IDENTITY]->(AWSRole)

This MatchLink provides granular visibility into which specific GitHub repositories are assuming
AWS roles via GitHub Actions OIDC, rather than just showing provider-level relationships.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | first_seen_in_time_window | Timestamp when this relationship was first observed in the current time window. |
    | last_event_id | ID of the CloudTrail event at `last_used`. |
    | last_used | Timestamp when this relationship was last observed in use. |
    | times_used | Number of times this relationship was observed in use. |

- `(:GitHubRepository)-[:BRANCH]->(:GitHubBranch)`: Links a GitHub repository to one of its branches.

- `(:CircleCIProject)-[:BUILDS]->(:GitHubRepository)`: The CircleCI project builds a matching GitHub repository.

- `(:GitHubPersonalAccessToken)-[:CAN_ACCESS]->(:GitHubRepository)`: Links a personal access token to a repository it can access.

- `(:GitHubUser)-[:COMMITTED_TO]->(:GitHubRepository)`: MatchLink schema for connecting GitHubUser nodes to GitHubRepository nodes
based on commits in the last 30 days.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | commit_count | Number of commits observed in the last 30 days. |
    | first_commit_date | Timestamp of the earliest commit observed in the last 30 days. |
    | last_commit_date | Timestamp of the most recent commit observed in the last 30 days. |

- `(:NetlifySite)-[:DEPLOYED_FROM]->(:GitHubRepository)`: The GitHub repository the site builds from, joined on the repository's full name.
Best effort: the edge only exists if that repository has also been ingested.

- `(:RailwayServiceInstance)-[:DEPLOYED_FROM]->(:GitHubRepository)`: Identifies the GitHub repository used to deploy a Railway service instance.

- `(:AIBOMComponent)-[:DETECTED_IN]->(:GitHubRepository)`: Links a component occurrence to its scanned GitHub repository.

- `(:GitHubUser)-[:DIRECT_COLLAB_ADMIN]->(:GitHubRepository)`: Grants `ADMIN` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_MAINTAIN]->(:GitHubRepository)`: Grants `MAINTAIN` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_MODERATE]->(:GitHubRepository)`: Grants `MODERATE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_READ]->(:GitHubRepository)`: Grants `READ` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_TRIAGE]->(:GitHubRepository)`: Grants `TRIAGE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_WRITE]->(:GitHubRepository)`: Grants `WRITE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubDependabotAlert)-[:FOUND_IN]->(:GitHubRepository)`: Links a Dependabot alert to its GitHub repository.

- `(:SemgrepAISASTFinding)-[:FOUND_IN]->(:GitHubRepository)`: Links an AI SAST finding to the GitHub repository containing the affected code.

- `(:SemgrepSASTFinding)-[:FOUND_IN]->(:GitHubRepository)`: Links a SAST finding to the GitHub repository containing the affected code.

- `(:SemgrepSCAFinding)-[:FOUND_IN]->(:GitHubRepository)`: Links an SCA finding to the GitHub repository containing the dependency.

- `(:SemgrepSecretsFinding)-[:FOUND_IN]->(:GitHubRepository)`: Links a secret finding to the GitHub repository containing the secret.

- `(:ZizmorFinding)-[:FOUND_IN]->(:GitHubRepository)`: Links a zizmor finding to the GitHub repository containing the audited file.

- `(:GitHubRepository)-[:HAS_CODEOWNER_RULE]->(:GitHubCodeOwnerRule)`: Defines the `HAS_CODEOWNER_RULE` relationship between GitHub resources.

- `(:GitHubRepository)-[:HAS_ENVIRONMENT]->(:GitHubEnvironment)`: Relationship from environment to its repository.

- `(:GitHubRepository)-[:HAS_MANIFEST]->(:GitHubDependencyGraphManifest)`: Defines the `HAS_MANIFEST` relationship between GitHub resources.

- `(:GitHubRepository)-[:HAS_PACKAGE]->(:GitHubPackage)`: Links a package to the repository that owns it. Best-effort — not every
package payload has a `repository` field.

- `(:GitHubRepository)-[:HAS_RULE]->(:GitHubBranchProtectionRule)`: Relationship: (GitHubRepository)-[:HAS_RULE]->(GitHubBranchProtectionRule)
A repository can have multiple protection rules (for different branch patterns).

- `(:GitHubRepository)-[:HAS_RULESET]->(:GitHubRuleset)`: Relationship: (GitHubRepository)-[:HAS_RULESET]->(GitHubRuleset)
A repository can have multiple rulesets.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | applies_to_default_branch | Whether GitHub reports this active ruleset as applying to the repository's default branch. |

- `(:GitHubRepository)-[:HAS_SECRET]->(:GitHubActionsSecret)`: Links a GitHub repository to an Actions secret.

- `(:GitHubRepository)-[:HAS_VARIABLE]->(:GitHubActionsVariable)`: Links a GitHub repository to an Actions variable.

- `(:GitHubRepository)-[:HAS_WEBHOOK]->(:GitHubWebhook)`: Links a repository to a webhook configured on it.

- `(:GitHubRepository)-[:HAS_WORKFLOW]->(:GitHubWorkflow)`: Relationship from workflow to its repository.

- `(:GitHubRepository)-[:LANGUAGE]->(:ProgrammingLanguage)`: Links a GitHub repository to a programming language it uses.

- `(:GitHubTeam)-[:MAINTAIN]->(:GitHubRepository)`: Grants a GitHub team maintain access to a repository.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_ADMIN]->(:GitHubRepository)`: Grants `ADMIN` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_MAINTAIN]->(:GitHubRepository)`: Grants `MAINTAIN` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_MODERATE]->(:GitHubRepository)`: Grants `MODERATE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_READ]->(:GitHubRepository)`: Grants `READ` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_TRIAGE]->(:GitHubRepository)`: Grants `TRIAGE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_WRITE]->(:GitHubRepository)`: Grants `WRITE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubRepository)-[:OWNER]->(:GitHubOrganization)`: Links a GitHub repository to its owner.

- `(:GitHubRepository)-[:OWNER]->(:GitHubUser)`: Links a GitHub repository to its owner.

- `(:Image)-[:PACKAGED_FROM]->(:GitHubRepository)`: Links an image to the GitHub repository that produced it. MatchLink for CircleCI fallback matching: (Image)-[:PACKAGED_FROM]->(GitHubRepository).

Matches Image.digest to the specific image identified by the matcher, and
GitHubRepository.id to the (normalized) repo URL from the CircleCI run's vcs block.
Keyed on GitHubRepository.id (the canonical HTTPS URL) to stay consistent with the
existing GitHub provenance matcher.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | command_similarity | Similarity score between image build commands and Dockerfile commands. |
    | confidence | Confidence score for the image-to-repository match. |
    | dockerfile_path | Path of the Dockerfile associated with the image. |
    | match_method | Method used to link the image to the repository. |
    | matched_commands | Number of image build commands matched to Dockerfile commands. |
    | source_revision | Property generated by analysis job: `Image PACKAGED_FROM repository via AWS CodeBuild`. |
    | total_commands | Command count used to normalize the Dockerfile comparison. |

- `(:GitHubTeam)-[:READ]->(:GitHubRepository)`: Grants a GitHub team read access to a repository.

- `(:GitHubRepository)-[:REQUIRES]->(:GitHubDependency)`: Links a GitHub repository to a software dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | manifest_path | Path to the dependency manifest. |
    | requirements | Original dependency requirement string. |

- `(:GitHubRepository)-[:REQUIRES]->(:PythonLibrary)`: Links a GitHub repository to a software dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | specifier | Python version specifier from the requirements file. |

- `(:GitHubRepository)-[:REQUIRES]->(:SemgrepGoLibrary)`: Links a GitHub repository to a dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | specifier | Version specifier required by the repository. |
    | transitivity | Whether the dependency is direct or transitive. |
    | url | URL of the manifest location declaring the dependency. |

- `(:GitHubRepository)-[:REQUIRES]->(:SemgrepMavenLibrary)`: Links a GitHub repository to a dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | specifier | Version specifier required by the repository. |
    | transitivity | Whether the dependency is direct or transitive. |
    | url | URL of the manifest location declaring the dependency. |

- `(:GitHubRepository)-[:REQUIRES]->(:SemgrepNpmLibrary)`: Links a GitHub repository to a dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | specifier | Version specifier required by the repository. |
    | transitivity | Whether the dependency is direct or transitive. |
    | url | URL of the manifest location declaring the dependency. |

- `(:AIBOMSource)-[:SCANNED_REPOSITORY]->(:GitHubRepository)`: Links an AIBOM source to the GitHub repository it scanned.

- `(:RailwayFilesystemSnapshot)-[:SNAPSHOT_OF]->(:GitHubRepository)`: Identifies the repository revision represented by a source snapshot.

- `(:DatabricksRepo)-[:SOURCED_FROM]->(:GitHubRepository)`: A Databricks repo is sourced from a GitHub repository.

- `(:RailwayDeploymentTrigger)-[:TRACKS]->(:GitHubRepository)`: Identifies the GitHub repository and branch watched by a deployment trigger.

- `(:GitHubTeam)-[:TRIAGE]->(:GitHubRepository)`: Grants a GitHub team triage access to a repository.

- `(:GitHubTeam)-[:WRITE]->(:GitHubRepository)`: Grants a GitHub team write access to a repository.

### GitHubRuleset

A repository ruleset configured in GitHub.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub ruleset node ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| conditions_organization_property_exclude |  | Organization property exclude conditions encoded as JSON. |
| conditions_organization_property_include |  | Organization property include conditions encoded as JSON. |
| conditions_ref_name_exclude |  | Ref name patterns excluded by the ruleset. |
| conditions_ref_name_include |  | Ref name patterns included by the ruleset. |
| conditions_repository_ids |  | Repository database IDs selected by the ruleset. |
| conditions_repository_name_exclude |  | Repository name patterns excluded by the ruleset. |
| conditions_repository_name_include |  | Repository name patterns included by the ruleset. |
| conditions_repository_name_protected |  | Whether repository-name conditions select protected repositories. |
| conditions_repository_property_exclude |  | Repository property exclude conditions encoded as JSON. |
| conditions_repository_property_include |  | Repository property include conditions encoded as JSON. |
| created_at |  | Timestamp when the ruleset was created. |
| database_id |  | GitHub numeric database ID for the ruleset. |
| enforcement |  | Ruleset enforcement mode. |
| name |  | Ruleset name. |
| target |  | Ruleset target, such as `BRANCH` or `TAG`. |
| updated_at |  | Timestamp when the ruleset was last updated. |

#### Relationships

- `(:GitHubRuleset)-[:CONTAINS_RULE]->(:GitHubRulesetRule)`: Relationship: (GitHubRuleset)-[:CONTAINS_RULE]->(GitHubRulesetRule)
A ruleset can have multiple rules.

- `(:GitHubRepository)-[:HAS_RULESET]->(:GitHubRuleset)`: Relationship: (GitHubRepository)-[:HAS_RULESET]->(GitHubRuleset)
A repository can have multiple rulesets.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | applies_to_default_branch | Whether GitHub reports this active ruleset as applying to the repository's default branch. |

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubRuleset)`: Relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubRuleset)
Used for cleanup - rulesets belong to an organization.

### GitHubRulesetRule

A rule contained in a GitHub repository ruleset.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Deterministic identifier derived from the ruleset and rule. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| parameters |  | Complete rule parameters encoded as JSON. |
| parameters_dismiss_stale_reviews_on_push |  | Whether pull request rules dismiss stale reviews after new pushes. |
| parameters_require_code_owner_review |  | Whether pull request rules require a code owner review. |
| parameters_required_approving_review_count |  | Required approval count extracted from pull request rule parameters. |
| parameters_required_status_checks |  | Required status check contexts extracted from the JSON-encoded rule parameters. |
| type |  | GitHub ruleset rule type. |

#### Relationships

- `(:GitHubRuleset)-[:CONTAINS_RULE]->(:GitHubRulesetRule)`: Relationship: (GitHubRuleset)-[:CONTAINS_RULE]->(GitHubRulesetRule)
A ruleset can have multiple rules.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubRulesetRule)`: Relationship: (GitHubOrganization)-[:RESOURCE]->(GitHubRulesetRule)
Used for cleanup - ruleset rules belong to an organization.

### GitHubSecurityAdvisory

A [GitHub security advisory](https://docs.github.com/en/rest/dependabot/alerts) that Dependabot alerts report.

Holds the advisory data that is the same for every alert of the advisory, so each
`GitHubDependabotAlert` adds only what is specific to one repository dependency.
There is one node per GHSA identifier in each organization, so an organization's
cleanup never deletes an advisory that another organization's alerts link to.
Labeled [`CVE`](#ontology-cve) when the advisory has a CVE identifier, so
`CVEMetadata` enriches one node per CVE in each organization rather than one per
alert.

> **Conditional Labels**:
>
> - [`CVE`](#ontology-cve) (ontology label) when `has_cve` equals `true`. A cross-provider CVE resource in Cartography's ontology.

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | `GHSA\|<organization URL>\|<GHSA identifier>`: the advisory as reported to one organization. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| advisory_description |  | Full description of the advisory. |
| advisory_ghsa_id | Yes | GitHub Security Advisory (GHSA) identifier. |
| advisory_published_at |  | Timestamp when the advisory was published. |
| advisory_summary |  | Short summary of the advisory. |
| advisory_updated_at |  | Timestamp when the advisory was last updated. |
| advisory_withdrawn_at |  | Timestamp when the advisory was withdrawn, when applicable. |
| cve_id | Yes | CVE identifier of the advisory. Unset when the advisory has no CVE. |
| cvss_score |  | Primary CVSS score of the advisory. |
| cvss_v3_score |  | CVSS v3 score, when available. |
| cvss_v3_vector_string |  | CVSS v3 vector, when available. |
| cvss_v4_score |  | CVSS v4 score, when available. |
| cvss_v4_vector_string |  | CVSS v4 vector, when available. |
| cvss_vector_string |  | Primary CVSS vector of the advisory. |
| cwe_ids |  | CWE identifiers of the advisory. |
| epss_percentage |  | Exploit Prediction Scoring System (EPSS) probability reported by GitHub. |
| epss_percentile |  | EPSS percentile reported by GitHub. |
| has_cve |  | `true` when the advisory has a CVE identifier, so the node is labeled `:CVE`. |
| identifiers |  | Identifiers of the advisory, including its GHSA and CVE values. |
| references |  | Reference URLs of the advisory. |
| severity | Yes | Severity of the advisory: `low`, `medium`, `high`, or `critical`. |
| *_ont_base_score* | Yes | Normalized field sourced from `cvss_score`. |
| *_ont_base_severity* | Yes | Normalized field sourced from `severity`. |
| *_ont_cve_id* | Yes | Normalized field sourced from `cve_id`. |
| *_ont_description* |  | Normalized field sourced from `advisory_description`. |
| *_ont_last_modified_date* | Yes | Normalized field sourced from `advisory_updated_at`. |
| *_ont_problem_types* |  | Normalized field sourced from `cwe_ids`. |
| *_ont_published_date* | Yes | Normalized field sourced from `advisory_published_at`. |
| *_ont_references* |  | Normalized field sourced from `references`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_vector_string* | Yes | Normalized field sourced from `cvss_vector_string`. |

#### Relationships

- `(:GitHubDependabotAlert)-[:HAS_VULNERABILITY]->(:GitHubSecurityAdvisory)`: Links a Dependabot alert to the security advisory it reports.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubSecurityAdvisory)`: Scopes a security advisory to the organization whose alerts report it.

### GitHubTeam

A team in a GitHub organization.

> **Ontology Mapping**: This node uses the ontology label [`UserGroup`](#ontology-usergroup).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub team URL. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| description |  | GitHub team description. |
| name | Yes | GitHub team slug. |
| url |  | GitHub team URL. |
| *_ont_description* |  | Normalized field sourced from `description`. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |

#### Relationships

- `(:GitHubTeam)-[:ADMIN]->(:GitHubRepository)`: Grants a GitHub team administrative access to a repository.

- `(:GitHubCodeOwnerRule)-[:CODEOWNER]->(:GitHubTeam)`: Links a CODEOWNERS rule to a resolved GitHub team.

- `(:GitHubTeam)-[:MAINTAIN]->(:GitHubRepository)`: Grants a GitHub team maintain access to a repository.

- `(:GitHubUser)-[:MAINTAINER]->(:GitHubTeam)`: Identifies a GitHub user as a team maintainer.

- `(:GitHubUser)-[:MEMBER]->(:GitHubTeam)`: Defines the `MEMBER` relationship between GitHub resources.

- `(:GitHubTeam)-[:MEMBER_OF]->(:GitHubTeam)`: Links a GitHub user or child team to its parent organization or team.

- `(:GitHubUser)-[:MEMBER_OF]->(:GitHubTeam)`: Links a GitHub user or child team to its parent organization or team.

- `(:GitHubTeam)-[:MEMBER_OF_TEAM]->(:GitHubTeam)`: Defines the `MEMBER_OF_TEAM` relationship between GitHub resources.

- `(:GitHubTeam)-[:READ]->(:GitHubRepository)`: Grants a GitHub team read access to a repository.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubTeam)`: Scopes a GitHub resource to its organization.

- `(:GitHubTeam)-[:TRIAGE]->(:GitHubRepository)`: Grants a GitHub team triage access to a repository.

- `(:GitHubTeam)-[:WRITE]->(:GitHubRepository)`: Grants a GitHub team write access to a repository.

### GitHubUser

A user account in GitHub.

> **Ontology Mapping**: This node uses the ontology label [`UserAccount`](#ontology-useraccount).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub user profile URL. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| _ont_has_mfa |  | Property generated by analysis job: `GitHub user organization facts for one organization`, `GitHub user organization facts`. |
| company |  | Public profile company. |
| email |  | Publicly visible profile email. |
| fullname |  | GitHub user display name. |
| has_2fa_enabled |  | Whether the user has two-factor authentication enabled. True when any of the user's organizations reports it, false when none does and one reports it disabled, and unset when no organization exposes it. |
| is_enterprise_owner |  | Whether the user is an enterprise owner in any of their organizations. |
| is_site_admin |  | Whether the user is a GitHub site administrator. |
| normalized_emails |  | Distinct nonempty public and organization verified-domain emails across the user's organizations, normalized with the canonical user email policy for SAML conflict checks. |
| organization_facts_lastupdated |  | Property generated by analysis job: `GitHub user organization facts for one organization`, `GitHub user organization facts`. |
| organization_verified_domain_emails |  | Distinct email addresses verified against the domains of any of the user's organizations. |
| type |  | GitHub account type. |
| username | Yes | GitHub user login. |
| *_ont_email* | Yes | Normalized field sourced from `email`. |
| *_ont_fullname* | Yes | Normalized field sourced from `fullname`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_username* | Yes | Normalized field sourced from `username`. |

#### Relationships

- `(:GitHubUser)-[:ADMIN_OF]->(:GitHubOrganization)`: Identifies a user as an administrator of a GitHub organization.

- `(:GitHubDependabotAlert)-[:ASSIGNED_TO]->(:GitHubUser)`: Links a Dependabot alert to an assigned GitHub user.

- `(:GitHubCodeOwnerRule)-[:CODEOWNER]->(:GitHubUser)`: Links a CODEOWNERS rule to a resolved GitHub user.

- `(:GitHubUser)-[:COMMITTED_TO]->(:GitHubRepository)`: MatchLink schema for connecting GitHubUser nodes to GitHubRepository nodes
based on commits in the last 30 days.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | commit_count | Number of commits observed in the last 30 days. |
    | first_commit_date | Timestamp of the earliest commit observed in the last 30 days. |
    | last_commit_date | Timestamp of the most recent commit observed in the last 30 days. |

- `(:GitHubUser)-[:DIRECT_COLLAB_ADMIN]->(:GitHubRepository)`: Grants `ADMIN` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_MAINTAIN]->(:GitHubRepository)`: Grants `MAINTAIN` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_MODERATE]->(:GitHubRepository)`: Grants `MODERATE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_READ]->(:GitHubRepository)`: Grants `READ` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_TRIAGE]->(:GitHubRepository)`: Grants `TRIAGE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubUser)-[:DIRECT_COLLAB_WRITE]->(:GitHubRepository)`: Grants `WRITE` permission on the repository to a collaborator with `DIRECT` affiliation.

- `(:GitHubDependabotAlert)-[:DISMISSED_BY]->(:GitHubUser)`: Links a Dependabot alert to the GitHub user who dismissed it.

- `(:User)-[:HAS_ACCOUNT]->(:GitHubUser)`: generated by analysis job `Ontology - GitHubUser HAS_ACCOUNT User linking`.

- `(:GitHubUser)-[:HAS_IDENTITY]->(:GitHubExternalIdentity)`: Links a GitHub account to its organization-specific external identity.

- `(:GitHubUser)-[:MAINTAINER]->(:GitHubTeam)`: Identifies a GitHub user as a team maintainer.

- `(:GitHubUser)-[:MEMBER]->(:GitHubTeam)`: Defines the `MEMBER` relationship between GitHub resources.

- `(:GitHubUser)-[:MEMBER_OF]->(:GitHubOrganization)`: Links a GitHub user to an organization where the user is a member.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

- `(:GitHubUser)-[:MEMBER_OF]->(:GitHubTeam)`: Links a GitHub user or child team to its parent organization or team.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_ADMIN]->(:GitHubRepository)`: Grants `ADMIN` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_MAINTAIN]->(:GitHubRepository)`: Grants `MAINTAIN` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_MODERATE]->(:GitHubRepository)`: Grants `MODERATE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_READ]->(:GitHubRepository)`: Grants `READ` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_TRIAGE]->(:GitHubRepository)`: Grants `TRIAGE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubUser)-[:OUTSIDE_COLLAB_WRITE]->(:GitHubRepository)`: Grants `WRITE` permission on the repository to a collaborator with `OUTSIDE` affiliation.

- `(:GitHubPersonalAccessToken)-[:OWNED_BY]->(:GitHubUser)`: Links a GitHub personal access token to its owning user.

- `(:GitHubRepository)-[:OWNER]->(:GitHubUser)`: Links a GitHub repository to its owner.

- `(:GitHubUser)-[:OWNS]->(:GitHubPersonalAccessToken)`: Deprecated compatibility edge from a GitHub user to a personal access token.

- `(:GitHubUser)-[:PUSHED]->(:SpaceliftGitCommit)`: A GitHub user pushed a Spacelift Git commit with a matching author login.

- `(:GitHubUser)-[:UNAFFILIATED]->(:GitHubOrganization)`: Links an enterprise owner to an organization where the user is not a member.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | has_2fa_enabled | Whether this organization reports two-factor authentication as enabled for the user. Unset when the organization does not expose it. |
    | is_enterprise_owner | Whether the user is an owner of this organization's enterprise. |
    | normalized_emails | Distinct nonempty public and verified-domain emails for this organization, normalized with the canonical user email policy. |
    | organization_verified_domain_emails | Email addresses verified against this organization's domains. |

### GitHubWebhook

An HTTP webhook configured on a GitHub organization or repository.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub REST API URL of the webhook. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| active |  | Whether GitHub delivers events to the webhook. |
| content_type |  | Payload format: `json` or `form`. |
| created_at |  | Timestamp when the webhook was created. |
| events |  | Events that trigger the webhook. `*` means all events. |
| has_secret |  | Whether a secret is configured to sign payloads. GitHub never returns the secret value. |
| hook_id |  | GitHub webhook ID. |
| insecure_ssl |  | Whether TLS certificate verification is disabled for deliveries. |
| last_response_code |  | HTTP status of the latest delivery. Repository webhooks only. |
| last_response_status |  | Status of the latest delivery, such as `active`. Repository webhooks only. |
| name |  | Webhook type name. Always `web` for HTTP webhooks. |
| scope | Yes | Where the webhook is configured: `organization` or `repository`. |
| target_host | Yes | Host of the delivery target. The path and query are not stored because they often contain credentials. |
| target_scheme |  | URL scheme of the delivery target, such as `https`. |
| updated_at |  | Timestamp when the webhook was last updated. |

#### Relationships

- `(:GitHubOrganization)-[:HAS_WEBHOOK]->(:GitHubWebhook)`: Links an organization to a webhook configured at the organization level.

- `(:GitHubRepository)-[:HAS_WEBHOOK]->(:GitHubWebhook)`: Links a repository to a webhook configured on it.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubWebhook)`: Scopes a GitHub resource to its organization.

### GitHubWorkflow

Schema for GitHub Actions workflows.

Uses GitHubOrganization as the sub-resource for cleanup scoping.
The relationship to GitHubRepository is in other_relationships.

> **Ontology Mapping**: This node uses the ontology label [`CICDPipeline`](#ontology-cicdpipeline).

#### Properties

Ontology-generated fields are shown in *italics*.

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | GitHub workflow ID. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| created_at |  | Timestamp when the resource was created. |
| env_vars |  | Top-level environment variable names parsed from workflow YAML. |
| has_reusable_workflow_calls |  | Whether parsed workflow YAML calls a reusable workflow. |
| job_count |  | Number of jobs parsed from workflow YAML. |
| name | Yes | Workflow name. |
| path | Yes | Repository-relative workflow file path. |
| permissions_actions |  | Actions permission level parsed from workflow YAML. |
| permissions_checks |  | Checks permission level parsed from workflow YAML. |
| permissions_contents |  | Contents permission level parsed from workflow YAML. |
| permissions_deployments |  | Deployments permission level parsed from workflow YAML. |
| permissions_id_token |  | ID token permission level parsed from workflow YAML. |
| permissions_issues |  | Issues permission level parsed from workflow YAML. |
| permissions_packages |  | Packages permission level parsed from workflow YAML. |
| permissions_pull_requests |  | Pull requests permission level parsed from workflow YAML. |
| permissions_security_events |  | Security events permission level parsed from workflow YAML. |
| permissions_statuses |  | Statuses permission level parsed from workflow YAML. |
| repo_url | Yes | URL of the containing repository. |
| state |  | Workflow state, such as `active`, `disabled_manually`, or `disabled_inactivity`. |
| trigger_events |  | Trigger event names parsed from workflow YAML. |
| updated_at |  | Timestamp when the resource was last updated. |
| *_ont_name* | Yes | Normalized field sourced from `name`. |
| *_ont_source* |  | Module that populated this node's ontology fields. |
| *_ont_status* | Yes | Normalized field sourced from `state`. |
| *_ont_type* | Yes | Property generated by the ontology mapping. |

#### Relationships

- `(:ZizmorFinding)-[:AFFECTS]->(:GitHubWorkflow)`: Links a zizmor finding to the GitHub Actions workflow it was found in.

- `(:GitHubRepository)-[:HAS_WORKFLOW]->(:GitHubWorkflow)`: Relationship from workflow to its repository.

- `(:Image)-[:PACKAGED_BY]->(:GitHubWorkflow)`: Links an image to the GitHub workflow that packaged it.

- `(:GitHubWorkflow)-[:REFERENCES_SECRET]->(:GitHubActionsSecret)`: Links a GitHub workflow to the secrets it references.

- `(:GitHubOrganization)-[:RESOURCE]->(:GitHubWorkflow)`: Sub-resource relationship from workflow to organization.

This uses org as the sub-resource so that cleanup is scoped to the organization.

- `(:GitHubWorkflow)-[:USES_ACTION]->(:GitHubAction)`: Relationship from action to the workflow that uses it.

### ProgrammingLanguage

A programming language used by a GitHub repository.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Programming language name used as the identifier. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name | Yes | Programming language name. |

#### Relationships

- `(:GitHubRepository)-[:LANGUAGE]->(:ProgrammingLanguage)`: Links a GitHub repository to a programming language it uses.

### PythonLibrary

A globally shared Python library required by a GitHub repository.

> **Additional Labels**: This node also uses `Dependency`.

> **Additional Label Definitions**:
>
> - `Dependency`: A node participating in the shared Dependency graph interface.

#### Properties

| Field | Index | Description |
|-------|-------|-------------|
| id | Yes | Canonical package name, optionally combined with an exact version. |
| firstseen |  | Timestamp when a sync job first created this node. |
| lastupdated | Yes | Timestamp of the last sync that observed this node. |
| name | Yes | Canonical Python package name. |
| specifier |  | Version specifier parsed from the requirements file. |
| version |  | Exact Python package version when pinned. |

#### Relationships

- `(:GitHubRepository)-[:REQUIRES]->(:PythonLibrary)`: Links a GitHub repository to a software dependency it requires.
  - Properties:

    | Field | Description |
    |-------|-------------|
    | specifier | Python version specifier from the requirements file. |
