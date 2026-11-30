"""
AWS IAM role and user Bedrock grants that outlived their use, and service-principal
trusts that are not source-scoped.

These are about a HOLDER that has a capability, not about an administrator. That
distinction is what decides every rule in this batch: a rule whose identity is
(account, principal_arn, policy_arn) is a policy-attachment report and duplicates the
existing CIS 2.15 rule, so those were not contributed.

Nothing here filters on `inscope`. It cannot be assumed the property exists on every
AWSAccount, and filtering on a nullable flag silently drops every account the sync has
not marked.

No collector change is required. All rules are EXPERIMENTAL until validated against a
live graph.
"""

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule


class AwsIamRoleBedrockAccessStaleOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    role_id: str | None = None
    role_name: str | None = None
    last_authenticated_at: str | None = None
    last_accessed_service_namespace: str | None = None
    last_accessed_service_name: str | None = None


_aws_iam_role_bedrock_access_stale = Fact(
    id="aws_iam_role_bedrock_access_stale",
    name="Role with stale Bedrock access",
    description="Bedrock-permitted roles never accessed, or whose most recent service access is older than 60 days.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(r:AWSRole)
        WHERE (EXISTS { (r)-[:POLICY]->(:AWSManagedPolicy)-[:STATEMENT]->(s:AWSPolicyStatement)
               WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') }
        OR EXISTS { (r)-[:POLICY]->(:AWSInlinePolicy)-[:STATEMENT]->(s:AWSPolicyStatement)
               WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') })
          AND (r.last_authenticated IS NULL
           OR datetime(replace(toString(r.last_authenticated), ' ', 'T'))
           < datetime() - duration('P60D'))
        RETURN a.id AS account_id, a.name AS account, r.id AS role_id,
               r.name AS role_name, r.last_authenticated AS last_authenticated_at,
               r.last_accessed_service_namespace AS last_accessed_service_namespace,
               r.last_accessed_service_name AS last_accessed_service_name

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(r:AWSRole)
        WHERE (EXISTS { (r)-[:POLICY]->(:AWSManagedPolicy)-[:STATEMENT]->(s:AWSPolicyStatement)
               WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') }
        OR EXISTS { (r)-[:POLICY]->(:AWSInlinePolicy)-[:STATEMENT]->(s:AWSPolicyStatement)
               WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') })
          AND (r.last_authenticated IS NULL
           OR datetime(replace(toString(r.last_authenticated), ' ', 'T'))
           < datetime() - duration('P60D'))
        RETURN a.id AS account_id, a.name AS account, r.id AS role_id,
               r.name AS role_name, r.last_authenticated AS last_authenticated_at,
               r.last_accessed_service_namespace AS last_accessed_service_namespace,
               r.last_accessed_service_name AS last_accessed_service_name

    """,
    cypher_count_query="""
        MATCH (r:AWSRole)
        RETURN COUNT(r) AS count

    """,
    asset_label="AWSRole",
    asset_id_field="role_id",
    identity_fields=("account_id", "account", "role_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_role_bedrock_access_stale = Rule(
    id="aws_iam_role_bedrock_access_stale",
    name="AWS IAM roles with unused Bedrock access",
    description="IAM role is granted Bedrock actions by an Allow statement but has no recorded authentication for more than 60 days, or none at all. The grant is a standing path to a model endpoint and stays valid whether or not anyone uses it, so an unused one is pure attack surface. Scoped to the role that holds the grant, not to the policies describing it. LIMITATION: the collector writes last_authenticated only for principals that have at least one accessed service (transform_service_last_accessed_details skips the rest), so null normally means never authenticated. It is indistinguishable from a run where IAM Access Advisor details were not collected at all, and the graph carries no completeness marker, so on a partially enriched graph this rule over-reports.",
    output_model=AwsIamRoleBedrockAccessStaleOutput,
    facts=(_aws_iam_role_bedrock_access_stale,),
    tags=("security", "iam", "bedrock", "access-advisor", "cspm"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamUserBedrockAccessStaleOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    user_id: str | None = None
    user_name: str | None = None
    last_authenticated_at: str | None = None
    last_accessed_service_namespace: str | None = None
    last_accessed_service_name: str | None = None


_aws_iam_user_bedrock_access_stale = Fact(
    id="aws_iam_user_bedrock_access_stale",
    name="User with stale Bedrock access",
    description="Bedrock-permitted users never accessed, or whose most recent service access is older than 60 days.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser) WHERE (EXISTS { MATCH (u)-[:MEMBER_AWS_GROUP*0..1]->(:AWSPrincipal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(s:AWSPolicyStatement) WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') }) AND (u.last_authenticated IS NULL OR datetime(replace(toString(u.last_authenticated), ' ', 'T')) < datetime() - duration('P60D')) RETURN a.id AS account_id, a.name AS account, u.id AS user_id, u.name AS user_name, u.last_authenticated AS last_authenticated_at, u.last_accessed_service_namespace AS last_accessed_service_namespace, u.last_accessed_service_name AS last_accessed_service_name
    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser) WHERE (EXISTS { MATCH (u)-[:MEMBER_AWS_GROUP*0..1]->(:AWSPrincipal)-[:POLICY]->(:AWSPolicy)-[:STATEMENT]->(s:AWSPolicyStatement) WHERE s.effect = 'Allow' AND ANY(act IN coalesce(s.action, []) WHERE toLower(act) STARTS WITH 'bedrock:' OR act = '*' OR act = '*:*') }) AND (u.last_authenticated IS NULL OR datetime(replace(toString(u.last_authenticated), ' ', 'T')) < datetime() - duration('P60D')) RETURN a.id AS account_id, a.name AS account, u.id AS user_id, u.name AS user_name, u.last_authenticated AS last_authenticated_at, u.last_accessed_service_namespace AS last_accessed_service_namespace, u.last_accessed_service_name AS last_accessed_service_name
    """,
    cypher_count_query="""
        MATCH (u:AWSUser)
        RETURN COUNT(u) AS count

    """,
    asset_label="AWSUser",
    asset_id_field="user_id",
    identity_fields=("account_id", "account", "user_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_user_bedrock_access_stale = Rule(
    id="aws_iam_user_bedrock_access_stale",
    name="AWS IAM users with unused Bedrock access",
    description="IAM user is granted Bedrock actions by an Allow statement - directly or through an IAM group - but has no recorded authentication for more than 60 days, or none at all. Same reasoning as the role rule: the grant outlives its use. Reported per user, keyed on account and user. LIMITATION: the null-means-never-authenticated reading depends on IAM Access Advisor details having been collected; the graph carries no completeness marker, so a partially enriched run over-reports.",
    output_model=AwsIamUserBedrockAccessStaleOutput,
    facts=(_aws_iam_user_bedrock_access_stale,),
    tags=("security", "iam", "bedrock", "access-advisor", "cspm"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamRoleServiceTrustSourceAccountOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    role_arn: str | None = None
    role_name: str | None = None
    service_principal: str | None = None
    has_condition: bool | None = None
    condition_keys: list[str] | None = None
    conditions: str | None = None


_aws_iam_role_service_trust_source_account = Fact(
    id="aws_iam_role_service_trust_source_account",
    name="Service role trusts without a source-account binding",
    description="Roles whose trust policy grants access to an AWS service principal (TRUSTS_AWS_PRINCIPAL to AWSServicePrincipal) without a condition that binds a specific source account: no aws:SourceAccount, aws:SourceArn, aws:SourceOrgID or aws:SourceOrgPaths key, or skipped/negated operators (*IfExists, StringNotEquals, ArnNotEquals), or a wildcarded account segment in a SourceArn value. LIMITATION: IAM Condition operator semantics and ARN account-field parsing are not expressible in Cypher; this is a key-presence + substring heuristic (a binding condition coexisting with an unrelated IfExists condition is still flagged; ':*:' is a crude wildcard-account test). The raw conditions JSON and condition keys are returned for downstream refinement.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(role:AWSRole)-[t:TRUSTS_AWS_PRINCIPAL]->(sp:AWSServicePrincipal)
    WHERE coalesce(t.has_condition, false) = false
       OR (
         NOT 'aws:SourceAccount' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceArn' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceOrgID' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceOrgPaths' IN coalesce(t.condition_keys, [])
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceAccount'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceArn'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceOrgID'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceOrgPaths'
       )
       OR toString(t.conditions) CONTAINS 'IfExists'
       OR toString(t.conditions) CONTAINS 'StringNotEquals'
       OR toString(t.conditions) CONTAINS 'ArnNotEquals'
       OR (toString(t.conditions) CONTAINS 'aws:SourceArn'
           AND toString(t.conditions) CONTAINS ':*:')
    RETURN
        a.id AS account_id,
        a.name AS account,
        role.arn AS role_arn,
        role.name AS role_name,
        sp.arn AS service_principal,
        t.has_condition AS has_condition,
        coalesce(t.condition_keys, []) AS condition_keys,
        t.conditions AS conditions
    ORDER BY account, role_name, service_principal

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(role:AWSRole)-[t:TRUSTS_AWS_PRINCIPAL]->(sp:AWSServicePrincipal)
    WHERE coalesce(t.has_condition, false) = false
       OR (
         NOT 'aws:SourceAccount' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceArn' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceOrgID' IN coalesce(t.condition_keys, [])
         AND NOT 'aws:SourceOrgPaths' IN coalesce(t.condition_keys, [])
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceAccount'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceArn'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceOrgID'
         AND NOT toString(t.conditions) CONTAINS 'aws:SourceOrgPaths'
       )
       OR toString(t.conditions) CONTAINS 'IfExists'
       OR toString(t.conditions) CONTAINS 'StringNotEquals'
       OR toString(t.conditions) CONTAINS 'ArnNotEquals'
       OR (toString(t.conditions) CONTAINS 'aws:SourceArn'
           AND toString(t.conditions) CONTAINS ':*:')
    RETURN
        a.id AS account_id,
        a.name AS account,
        role.arn AS role_arn,
        role.name AS role_name,
        sp.arn AS service_principal,
        t.has_condition AS has_condition,
        coalesce(t.condition_keys, []) AS condition_keys,
        t.conditions AS conditions
    ORDER BY account, role_name, service_principal

    """,
    cypher_count_query="""
        MATCH (r:AWSRole)
        RETURN COUNT(r) AS count

    """,
    asset_label="AWSRole",
    asset_id_field="role_arn",
    identity_fields=("account_id", "role_arn", "service_principal"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_role_service_trust_source_account = Rule(
    id="aws_iam_role_service_trust_source_account",
    name="AWS IAM roles trusting a service principal without source scoping",
    description="IAM role trusts a service principal with no aws:SourceAccount, aws:SourceArn, aws:SourceOrgID or aws:SourceOrgPaths condition, or with a condition that is present but not equalities - IfExists, StringNotEquals and ArnNotEquals are reported because they permit other principals, and an aws:SourceArn naming a bare account rather than a specific resource is reported because it permits every resource in that account. This is the confused-deputy pattern: another service can be induced to act on this role's permissions. Read-only about what the trust allows.",
    output_model=AwsIamRoleServiceTrustSourceAccountOutput,
    facts=(_aws_iam_role_service_trust_source_account,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.3"),
        soc2_tsc("CC6.6"),
    ),
)
