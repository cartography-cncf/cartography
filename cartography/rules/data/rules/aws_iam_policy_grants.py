"""
AWS IAM policy grants: full CloudTrail access, full KMS access, wildcard AWS
Marketplace subscription, role assumption and role passing, and administrative
policies attached to nothing.

Covers BOTH managed and inline policies. :AWSPolicy is an extra label carried by
AWSManagedPolicy and AWSInlinePolicy alike, so a single match covers the pair the
source pack shipped as two rules - a principal cannot hold the same statement under
both, so the split reported nothing extra.

Filters on policy ARNs are written null-safe. Inline policies have no ARN
(intel/aws/iam.py: "AWS inline policies don't have arns"), and a bare
`NOT policy.arn STARTS WITH ...` evaluates to NULL for them, which WHERE discards -
so the managed-only variants silently excluded every inline policy from their own
results.

No collector change is required. All rules are EXPERIMENTAL until validated against
a live graph.
"""

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule


class AwsIamPolicyCloudtrailFullAccessOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    policy_id: str | None = None
    policy_name: str | None = None
    statement_id: str | None = None
    actions: list[str] | None = None
    resources: list[str] | None = None
    condition: str | None = None
    attached_deny_statement_ids: list[str] | None = None


_aws_iam_policy_cloudtrail_full_access = Fact(
    id="aws_iam_policy_cloudtrail_full_access",
    name="Customer-managed policies with full CloudTrail access",
    description="Customer-managed policy Allow statements whose action list contains 'cloudtrail:*' (or '*' / '*:*'), which lets a principal disable or tamper with auditing. AWS-managed policies are excluded. The spec predicate imposes no resource constraint; the statement's resources are returned so downstream analysis can refine scope.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['cloudtrail:*', '*', '*:*']))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['cloudtrail:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['cloudtrail:*', '*', '*:*']))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['cloudtrail:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_count_query="""
        MATCH (s:AWSPolicyStatement)
        RETURN COUNT(s) AS count

    """,
    asset_label="AWSPolicyStatement",
    asset_id_field="statement_id",
    identity_fields=("account_id", "policy_id", "statement_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_policy_cloudtrail_full_access = Rule(
    id="aws_iam_policy_cloudtrail_full_access",
    name="AWS IAM policies granting full CloudTrail access",
    description="A customer-managed policy grants all CloudTrail actions within the statement's resource and condition scope. Covers both managed and inline policies: :AWSPolicy is a shared label, and AWS-managed policies are excluded because their grants are not the customer's to change.",
    output_model=AwsIamPolicyCloudtrailFullAccessOutput,
    facts=(_aws_iam_policy_cloudtrail_full_access,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.15"),
        soc2_tsc("CC7.2"),
    ),
)


class AwsIamPolicyKmsFullAccessOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    policy_id: str | None = None
    policy_name: str | None = None
    statement_id: str | None = None
    actions: list[str] | None = None
    resources: list[str] | None = None
    condition: str | None = None
    attached_deny_statement_ids: list[str] | None = None


_aws_iam_policy_kms_full_access = Fact(
    id="aws_iam_policy_kms_full_access",
    name="Customer-managed policies with full KMS access",
    description="Customer-managed policy Allow statements whose action list contains 'kms:*' (or '*' / '*:*'), granting full control over KMS keys. AWS-managed policies are excluded. The spec predicate imposes no resource constraint; the statement's resources are returned so downstream analysis can refine scope.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['kms:*', '*', '*:*']))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['kms:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['kms:*', '*', '*:*']))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['kms:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_count_query="""
        MATCH (s:AWSPolicyStatement)
        RETURN COUNT(s) AS count

    """,
    asset_label="AWSPolicyStatement",
    asset_id_field="statement_id",
    identity_fields=("account_id", "policy_id", "statement_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_policy_kms_full_access = Rule(
    id="aws_iam_policy_kms_full_access",
    name="AWS IAM policies granting full KMS access",
    description="A customer-managed policy grants all KMS actions within the statement's resource and condition scope, including key deletion where the resource permits it. Covers both managed and inline policies and excludes AWS-managed ones.",
    output_model=AwsIamPolicyKmsFullAccessOutput,
    facts=(_aws_iam_policy_kms_full_access,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.24"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamPolicyMarketplaceSubscribeWildcardOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    policy_id: str | None = None
    policy_name: str | None = None
    statement_id: str | None = None
    actions: list[str] | None = None
    resources: list[str] | None = None
    condition: str | None = None
    attached_deny_statement_ids: list[str] | None = None


_aws_iam_policy_marketplace_subscribe_wildcard = Fact(
    id="aws_iam_policy_marketplace_subscribe_wildcard",
    name="Customer-managed policies with wildcard Marketplace Subscribe",
    description="Customer-managed policy Allow statements granting 'aws-marketplace:subscribe' (or the granting wildcards 'aws-marketplace:*' / '*' / '*:*') on resource '*'. AWS-managed policies are excluded.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['aws-marketplace:subscribe', 'aws-marketplace:*', '*', '*:*']) AND '*' IN coalesce(stmt.resource, []))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['aws-marketplace:subscribe', 'aws-marketplace:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND (ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['aws-marketplace:subscribe', 'aws-marketplace:*', '*', '*:*']) AND '*' IN coalesce(stmt.resource, []))
          AND NOT EXISTS {
              MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
              WHERE d.effect = 'Deny'
                AND d.condition IS NULL
                AND ('*' IN coalesce(d.resource, []) OR
                     (size(coalesce(stmt.resource, [])) > 0 AND
                      all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                AND ANY(x IN coalesce(d.action, []) WHERE toLower(x) IN ['aws-marketplace:subscribe', 'aws-marketplace:*', '*', '*:*'])
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_count_query="""
        MATCH (s:AWSPolicyStatement)
        RETURN COUNT(s) AS count

    """,
    asset_label="AWSPolicyStatement",
    asset_id_field="statement_id",
    identity_fields=("account_id", "policy_id", "statement_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_policy_marketplace_subscribe_wildcard = Rule(
    id="aws_iam_policy_marketplace_subscribe_wildcard",
    name="AWS IAM policies granting wildcard AWS Marketplace access",
    description="Customer-managed IAM policy allows 'aws-marketplace:subscribe' or 'aws-marketplace:*' on every resource. A wildcard Marketplace subscription grant lets a principal commit the account to paid software and SaaS terms without review, producing unbudgeted spend. Covers both managed and inline policies and excludes AWS-managed ones.",
    output_model=AwsIamPolicyMarketplaceSubscribeWildcardOutput,
    facts=(_aws_iam_policy_marketplace_subscribe_wildcard,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.3"),
    ),
)


class AwsIamPolicyRoleAssumptionPrivilegeEscalationOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    policy_id: str | None = None
    policy_name: str | None = None
    statement_id: str | None = None
    actions: list[str] | None = None
    resources: list[str] | None = None
    condition: str | None = None
    attached_deny_statement_ids: list[str] | None = None


_aws_iam_policy_role_assumption_privilege_escalation = Fact(
    id="aws_iam_policy_role_assumption_privilege_escalation",
    name="Customer-managed policies allowing privilege escalation",
    description="Customer-managed policy Allow statement grants role-assumption or role-passing actions - iam:PassRole, iam:SetDefaultPolicyVersion, sts:AssumeRole, sts:AssumeRoleWithSAML, sts:AssumeRoleWithWebIdentity - on any resource. Scoped to these five: identity_administration_privileges already covers every iam:Create/Attach/Put/Update/Add action, so listing them here would double-report. LIMITATION: cross-statement combination reasoning and Condition operator semantics are not expressible in Cypher, so a grant that is bounded by a Condition is still reported.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND EXISTS {
              UNWIND coalesce(stmt.action, []) AS action
              WITH toLower(action) AS granted
              WHERE granted IN ['iam:passrole', 'sts:assumerole', 'sts:assumerolewithsaml',
                                'sts:assumerolewithwebidentity', 'iam:setdefaultpolicyversion']
                AND NOT EXISTS {
                    MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
                    WHERE d.effect = 'Deny'
                      AND d.condition IS NULL
                      AND ('*' IN coalesce(d.resource, []) OR
                           (size(coalesce(stmt.resource, [])) > 0 AND
                            all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                      AND any(x IN coalesce(d.action, []) WHERE toLower(x) IN
                              [granted, split(granted, ':')[0] + ':*', '*', '*:*'])
                }
              RETURN granted
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(principal:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE stmt.effect = 'Allow'
          AND (policy.arn IS NULL OR NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*')
          AND EXISTS {
              UNWIND coalesce(stmt.action, []) AS action
              WITH toLower(action) AS granted
              WHERE granted IN ['iam:passrole', 'sts:assumerole', 'sts:assumerolewithsaml',
                                'sts:assumerolewithwebidentity', 'iam:setdefaultpolicyversion']
                AND NOT EXISTS {
                    MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(d:AWSPolicyStatement)
                    WHERE d.effect = 'Deny'
                      AND d.condition IS NULL
                      AND ('*' IN coalesce(d.resource, []) OR
                           (size(coalesce(stmt.resource, [])) > 0 AND
                            all(resource IN stmt.resource WHERE resource IN coalesce(d.resource, []))))
                      AND any(x IN coalesce(d.action, []) WHERE toLower(x) IN
                              [granted, split(granted, ':')[0] + ':*', '*', '*:*'])
                }
              RETURN granted
          }
        OPTIONAL MATCH (principal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(attached_deny:AWSPolicyStatement)
        WHERE attached_deny.effect = 'Deny'
        WITH a, policy, stmt, collect(DISTINCT attached_deny.id) AS attached_deny_statement_ids
        RETURN
        a.id AS account_id,
        a.name AS account,
        policy.id AS policy_id,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources,
        stmt.condition AS condition, attached_deny_statement_ids
    ORDER BY account, policy_name, statement_id

    """,
    cypher_count_query="""
        MATCH (s:AWSPolicyStatement)
        RETURN COUNT(s) AS count

    """,
    asset_label="AWSPolicyStatement",
    asset_id_field="statement_id",
    identity_fields=("account_id", "policy_id", "statement_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_policy_role_assumption_privilege_escalation = Rule(
    id="aws_iam_policy_role_assumption_privilege_escalation",
    name="AWS IAM policies permitting role assumption or role passing",
    description="Customer-managed IAM policy allows iam:PassRole, iam:SetDefaultPolicyVersion or an sts:AssumeRole variant within the reported resource and condition scope. These are the primitives that cross a trust boundary: PassRole hands a workload a role's credentials without that role being assumable by the principal directly, and SetDefaultPolicyVersion can roll a hardened policy back to a permissive version. Both managed and inline policies are covered, AWS-managed ones excluded. Scoped to these five actions because identity_administration_privileges already covers every iam:Create/Attach/Put/Update/Add action.",
    output_model=AwsIamPolicyRoleAssumptionPrivilegeEscalationOutput,
    facts=(_aws_iam_policy_role_assumption_privilege_escalation,),
    tags=("iam", "security", "cspm", "high"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.2"),
        soc2_tsc("CC6.3"),
    ),
)


class AwsIamUnattachedAdminPolicyOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    policy_arn: str | None = None
    policy_name: str | None = None
    statement_id: str | None = None
    actions: list[str] | None = None
    resources: list[str] | None = None


_aws_iam_unattached_admin_policy = Fact(
    id="aws_iam_unattached_admin_policy",
    name="Unattached customer-managed policies with administrative privileges",
    description="Customer-managed policies with an Allow statement granting '*'/'*:*' on resource '*' that no AWSPrincipal has a POLICY edge to (unattached). LIMITATION (data gap): cartography 0.144.0 syncs managed policies only via principal attachment (attached_policies.all(); no Scope=Local enumeration), so unattached customer policies are normally absent from the graph and this rule returns empty until the sync covers them. Managed policies carry no account RESOURCE edge, so the account is derived from the customer policy ARN's account segment (and resolved to a name when that account was synced).",
    cypher_query="""
    MATCH (policy:AWSManagedPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*'
      AND stmt.effect = 'Allow'
      AND ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['*', '*:*'])
      AND '*' IN coalesce(stmt.resource, [])
      AND NOT (:AWSPrincipal)-[:POLICY]->(policy)
    OPTIONAL MATCH (a:AWSAccount {id: split(policy.arn, ':')[4]})
    RETURN DISTINCT
        coalesce(a.id, split(policy.arn, ':')[4]) AS account_id,
        a.name AS account,
        policy.arn AS policy_arn,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources
    ORDER BY account_id, policy_name, statement_id

    """,
    cypher_visual_query="""
    MATCH (policy:AWSManagedPolicy)-[:STATEMENT]->(stmt:AWSPolicyStatement)
    WHERE NOT policy.arn =~ 'arn:[^:]*:iam::aws:policy/.*'
      AND stmt.effect = 'Allow'
      AND ANY(action IN coalesce(stmt.action, []) WHERE toLower(action) IN ['*', '*:*'])
      AND '*' IN coalesce(stmt.resource, [])
      AND NOT (:AWSPrincipal)-[:POLICY]->(policy)
    OPTIONAL MATCH (a:AWSAccount {id: split(policy.arn, ':')[4]})
    RETURN DISTINCT
        coalesce(a.id, split(policy.arn, ':')[4]) AS account_id,
        a.name AS account,
        policy.arn AS policy_arn,
        policy.name AS policy_name,
        stmt.id AS statement_id,
        coalesce(stmt.action, []) AS actions,
        coalesce(stmt.resource, []) AS resources
    ORDER BY account_id, policy_name, statement_id

    """,
    cypher_count_query="""
        MATCH (p:AWSManagedPolicy)
        RETURN COUNT(p) AS count

    """,
    asset_label="AWSManagedPolicy",
    asset_id_field="policy_arn",
    identity_fields=("account_id", "policy_arn", "statement_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_unattached_admin_policy = Rule(
    id="aws_iam_unattached_admin_policy",
    name="AWS IAM administrative policies attached to nothing",
    description="A customer-managed policy grants full '*:*' administrative privileges but is attached to no principal. An unused admin policy is one edit away from being attached, and it is invisible to any rule that walks a principal's attachments - including aws_policies_with_full_administrative_privileges, which starts at a principal. The account id is recovered from the policy ARN because unattached policies have no RESOURCE edge.",
    output_model=AwsIamUnattachedAdminPolicyOutput,
    facts=(_aws_iam_unattached_admin_policy,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.2"),
        soc2_tsc("CC6.3"),
    ),
)
