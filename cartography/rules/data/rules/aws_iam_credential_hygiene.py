"""
AWS IAM credential hygiene: keys that have never been used, keys used outside the
control plane, unused console passwords, and expired IAM server certificates.

No collector change is required: every property and relationship used here is
synced by the existing IAM module. All rules are EXPERIMENTAL until validated
against a live graph.

These four are distinct from upstream's credential rules. aws_access_keys_not_rotated
is purely age-based and aws_unused_credentials only counts a never-used key once it is
also older than 45 days, so a freshly created never-used key is invisible there.
aws_expired_ssl_tls_certificates covers the ACM store, not IAM server certificates.
mfa_missing reads passwordlastused_dt only to label console versus programmatic users,
not to test password staleness.
"""

from cartography.rules.data.frameworks.iso27001 import iso27001_annex_a
from cartography.rules.data.frameworks.soc2 import soc2_tsc
from cartography.rules.spec.model import Fact
from cartography.rules.spec.model import Finding
from cartography.rules.spec.model import Maturity
from cartography.rules.spec.model import Module
from cartography.rules.spec.model import Rule


class AwsIamUserNeverUsedAccessKeyOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    access_key_id: str | None = None
    status: str | None = None
    created_at: str | None = None
    user_arn: str | None = None


_aws_iam_user_never_used_access_key_fact = Fact(
    id="aws_iam_user_never_used_access_key_fact",
    name="Active access keys that have never been used",
    description="Active IAM access keys whose lastuseddate_dt is null (key never used). LIMITATION: the source check additionally scopes to users with a console password, but password_enabled is not stored, so the rule applies to all users. The built-in aws_unused_credentials rule only catches never-used keys once they are 45+ days old (createdate fallback); this rule flags them at any age.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(k:AWSAccountAccessKey)
    WHERE k.status = 'Active'
      AND k.lastuseddate_dt IS NULL
    OPTIONAL MATCH (u:AWSUser)-[:AWS_ACCESS_KEY]->(k)
    RETURN
        a.id AS account_id,
        a.name AS account,
        k.accesskeyid AS access_key_id,
        k.status AS status,
        toString(k.createdate_dt) AS created_at,
        u.arn AS user_arn
    ORDER BY account, access_key_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(k:AWSAccountAccessKey)
    WHERE k.status = 'Active'
      AND k.lastuseddate_dt IS NULL
    OPTIONAL MATCH (u:AWSUser)-[:AWS_ACCESS_KEY]->(k)
    RETURN
        a.id AS account_id,
        a.name AS account,
        k.accesskeyid AS access_key_id,
        k.status AS status,
        toString(k.createdate_dt) AS created_at,
        u.arn AS user_arn
    ORDER BY account, access_key_id

    """,
    cypher_count_query="""
        MATCH (k:AWSAccountAccessKey)
        RETURN COUNT(k) AS count

    """,
    asset_label="AWSAccountAccessKey",
    asset_id_field="access_key_id",
    identity_fields=("account_id", "access_key_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_user_never_used_access_key = Rule(
    id="aws_iam_user_never_used_access_key",
    name="AWS IAM access keys that have never been used",
    description="IAM access key is Active but has no recorded last-used date, so it has never authenticated. A key that has never been used is a standing credential with no operational purpose and should be deleted. Note lastuseddate only starts being tracked by AWS for keys after first use, so a legitimately new key appears here too - compare createdate_dt, returned as created_at.",
    output_model=AwsIamUserNeverUsedAccessKeyOutput,
    facts=(_aws_iam_user_never_used_access_key_fact,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamUserLongLivedKeyServiceUseOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    access_key_id: str | None = None
    status: str | None = None
    last_used_service: str | None = None
    last_used_region: str | None = None
    user_arn: str | None = None


_aws_iam_user_long_lived_key_service_use_fact = Fact(
    id="aws_iam_user_long_lived_key_service_use_fact",
    name="Active long-lived access keys used against non-STS services",
    description="Active IAM access keys whose most-recently used service is something other than iam/sts, indicating long-lived credentials are being used for workloads that should use temporary credentials. lastusedservice is the single most-recent service per key (an API limitation); 'N/A'/empty (never used) is excluded to avoid false positives. Field population is not independently verified locally.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(k:AWSAccountAccessKey)
    WHERE k.status = 'Active'
      AND k.lastusedservice IS NOT NULL
      AND NOT toLower(k.lastusedservice) IN ['iam', 'sts', 'n/a', '']
    OPTIONAL MATCH (u:AWSUser)-[:AWS_ACCESS_KEY]->(k)
    RETURN
        a.id AS account_id,
        a.name AS account,
        k.accesskeyid AS access_key_id,
        k.status AS status,
        k.lastusedservice AS last_used_service,
        k.lastusedregion AS last_used_region,
        u.arn AS user_arn
    ORDER BY account, access_key_id

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(k:AWSAccountAccessKey)
    WHERE k.status = 'Active'
      AND k.lastusedservice IS NOT NULL
      AND NOT toLower(k.lastusedservice) IN ['iam', 'sts', 'n/a', '']
    OPTIONAL MATCH (u:AWSUser)-[:AWS_ACCESS_KEY]->(k)
    RETURN
        a.id AS account_id,
        a.name AS account,
        k.accesskeyid AS access_key_id,
        k.status AS status,
        k.lastusedservice AS last_used_service,
        k.lastusedregion AS last_used_region,
        u.arn AS user_arn
    ORDER BY account, access_key_id

    """,
    cypher_count_query="""
        MATCH (k:AWSAccountAccessKey)
        RETURN COUNT(k) AS count

    """,
    asset_label="AWSAccountAccessKey",
    asset_id_field="access_key_id",
    identity_fields=("account_id", "access_key_id"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_user_long_lived_key_service_use = Rule(
    id="aws_iam_user_long_lived_key_service_use",
    name="AWS IAM access keys used outside the control plane",
    description="IAM access key is Active and its most recent use was against a service other than IAM or STS, meaning it is being used for workload access rather than control-plane administration and has therefore escaped key-rotation discipline. Rotating or scoping these keys limits the blast radius of a leak. Limitation: a key exercised by a long-running workload records its last service at creation time and can look stale.",
    output_model=AwsIamUserLongLivedKeyServiceUseOutput,
    facts=(_aws_iam_user_long_lived_key_service_use_fact,),
    tags=("iam", "security", "cspm", "high"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.17"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamUserConsoleAccessUnusedOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    user_arn: str | None = None
    user_name: str | None = None
    password_last_used: str | None = None


_aws_iam_user_console_access_unused_fact = Fact(
    id="aws_iam_user_console_access_unused_fact",
    name="IAM users with stale console access",
    description="IAM users whose passwordlastused_dt is non-null and older than 45 days (configurable inactivity window), indicating stale console access. LIMITATION: password_enabled is not stored by cartography (upstream TODO CIS 2.9), so users without a console password cannot be cleanly excluded and enabled-but-never-used passwords are missed; passwordlastused_dt non-null is only a proxy for console access.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser)
    WHERE u.passwordlastused_dt IS NOT NULL
      AND u.passwordlastused_dt < datetime() - duration({days: 45})
    RETURN
        a.id AS account_id,
        a.name AS account,
        u.arn AS user_arn,
        u.name AS user_name,
        toString(u.passwordlastused_dt) AS password_last_used
    ORDER BY account, user_name

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser)
    WHERE u.passwordlastused_dt IS NOT NULL
      AND u.passwordlastused_dt < datetime() - duration({days: 45})
    RETURN
        a.id AS account_id,
        a.name AS account,
        u.arn AS user_arn,
        u.name AS user_name,
        toString(u.passwordlastused_dt) AS password_last_used
    ORDER BY account, user_name

    """,
    cypher_count_query="""
        MATCH (u:AWSUser)
        RETURN COUNT(u) AS count

    """,
    asset_label="AWSUser",
    asset_id_field="user_arn",
    identity_fields=("account_id", "user_arn"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_user_console_access_unused = Rule(
    id="aws_iam_user_console_access_unused",
    name="AWS IAM users with an unused console password",
    description="IAM user has a console password whose last use is more than 45 days ago. Console access that nobody uses is a phishing and credential-stuffing target with no owner actively watching it; the equivalent programmatic check is on access keys. Users who have never signed in are excluded because passwordlastused_dt is NULL for them - see aws_iam_user_console_access_never_used if that is needed separately.",
    output_model=AwsIamUserConsoleAccessUnusedOutput,
    facts=(_aws_iam_user_console_access_unused_fact,),
    tags=("iam", "security", "cspm", "medium"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.18"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamServerCertificateExpiredOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    certificate_arn: str | None = None
    certificate_name: str | None = None
    expiration: str | None = None


_aws_iam_server_certificate_expired_fact = Fact(
    id="aws_iam_server_certificate_expired_fact",
    name="Expired IAM server certificates",
    description="IAM server certificates whose expiration timestamp is in the past. Expired certificates stored in IAM indicate stale TLS material that should be removed or rotated. expiration is stored as an ISO8601 string and compared with datetime(); non-ISO formats would need Python parsing.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(c:AWSServerCertificate)
    WHERE c.expiration IS NOT NULL
      AND datetime(replace(toString(c.expiration), ' ', 'T')) < datetime()
    RETURN
        a.id AS account_id,
        a.name AS account,
        c.arn AS certificate_arn,
        c.server_certificate_name AS certificate_name,
        toString(c.expiration) AS expiration
    ORDER BY account, certificate_name

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(c:AWSServerCertificate)
    WHERE c.expiration IS NOT NULL
      AND datetime(replace(toString(c.expiration), ' ', 'T')) < datetime()
    RETURN
        a.id AS account_id,
        a.name AS account,
        c.arn AS certificate_arn,
        c.server_certificate_name AS certificate_name,
        toString(c.expiration) AS expiration
    ORDER BY account, certificate_name

    """,
    cypher_count_query="""
        MATCH (c:AWSServerCertificate)
        RETURN COUNT(c) AS count

    """,
    asset_label="AWSServerCertificate",
    asset_id_field="certificate_arn",
    identity_fields=("account_id", "certificate_arn"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_server_certificate_expired = Rule(
    id="aws_iam_server_certificate_expired",
    name="AWS IAM server certificates that have expired",
    description="IAM server certificate is past its expiration date and will be rejected by any service still presenting it. Distinct from aws_expired_ssl_tls_certificates, which covers the ACM store: IAM server certificates are the legacy store and are not visible to that rule.",
    output_model=AwsIamServerCertificateExpiredOutput,
    facts=(_aws_iam_server_certificate_expired_fact,),
    tags=("iam", "security", "cspm", "high"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.24"),
        soc2_tsc("CC6.7"),
    ),
)
