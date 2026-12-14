"""
AWS IAM MFA device type, and account-level posture: missing SecurityAudit role,
missing incident support role, and missing SAML federation.

The MFA rule is about device TYPE, not presence. mfa-missing already reports every
user with no MFA device at all, and it already distinguishes console-active from
programmatic-only users with a returned column; these rules deliberately do not repeat
that population.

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


class AwsIamUserHardwareMfaOutput(Finding):
    account_id: str | None = None
    account: str | None = None
    user_arn: str | None = None
    user_name: str | None = None
    mfa_serials: list[str] | None = None


_aws_iam_user_hardware_mfa = Fact(
    id="aws_iam_user_hardware_mfa",
    name="Users without a hardware MFA device",
    description="IAM user has at least one :AWSMfaDevice registered and none of them has a non-ARN serial number. AWS documents the serial number format directly: 'The serial number of the MFA device. For a virtual MFA device, this is an ARN.' A virtual device is also matched as a serial from a TOTP authenticator app, which is a shared secret that can be phished with a real-time code and cloned onto another phone. Users holding no MFA device at all are excluded; mfa-missing reports those.",
    cypher_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser)
    WHERE EXISTS {
        MATCH (u)-[:MFA_DEVICE]->(any_device:AWSMfaDevice)
    }
      AND NOT EXISTS {
        MATCH (u)-[:MFA_DEVICE]->(hw:AWSMfaDevice)
        WHERE NOT hw.serialnumber STARTS WITH 'arn:'
    }
    OPTIONAL MATCH (u)-[:MFA_DEVICE]->(mfa:AWSMfaDevice)
    RETURN
        a.id AS account_id,
        a.name AS account,
        u.arn AS user_arn,
        u.name AS user_name,
        collect(mfa.serialnumber) AS mfa_serials
    ORDER BY account, user_name

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount)-[:RESOURCE]->(u:AWSUser)
    WHERE EXISTS {
        MATCH (u)-[:MFA_DEVICE]->(any_device:AWSMfaDevice)
    }
      AND NOT EXISTS {
        MATCH (u)-[:MFA_DEVICE]->(hw:AWSMfaDevice)
        WHERE NOT hw.serialnumber STARTS WITH 'arn:'
    }
    OPTIONAL MATCH (u)-[:MFA_DEVICE]->(mfa:AWSMfaDevice)
    RETURN
        a.id AS account_id,
        a.name AS account,
        u.arn AS user_arn,
        u.name AS user_name,
        collect(mfa.serialnumber) AS mfa_serials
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


aws_iam_user_hardware_mfa = Rule(
    id="aws_iam_user_hardware_mfa",
    name="AWS IAM users without a hardware MFA device",
    description="IAM user has at least one MFA device registered but none of them is hardware. A virtual (software) MFA device is a shared secret in an authenticator app: it can be phished with a real-time code, cloned to another phone, and it dies with the device it was provisioned on. Hardware tokens are phishing-resistant. Users with no MFA device at all are excluded and reported separately by mfa-missing; this rule is about the type, not the presence.",
    output_model=AwsIamUserHardwareMfaOutput,
    facts=(_aws_iam_user_hardware_mfa,),
    tags=("iam", "security", "cspm", "high"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.5"),
        soc2_tsc("CC6.1"),
    ),
)


class AwsIamSecurityauditRoleExistsOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_iam_securityaudit_role_exists = Fact(
    id="aws_iam_securityaudit_role_exists",
    name="Account without SecurityAudit role",
    description="Accounts with no role attached to the SecurityAudit managed policy.",
    cypher_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSRole)-[:POLICY]->(p:AWSManagedPolicy)
            WHERE p.arn =~ 'arn:[^:]+:iam::aws:policy/SecurityAudit'
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSRole)-[:POLICY]->(p:AWSManagedPolicy)
            WHERE p.arn =~ 'arn:[^:]+:iam::aws:policy/SecurityAudit'
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_count_query="""
        MATCH (a:AWSAccount) WHERE a.inscope = true
        RETURN COUNT(a) AS count

    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_securityaudit_role_exists = Rule(
    id="aws_iam_securityaudit_role_exists",
    name="AWS account missing the SecurityAudit role",
    description="AWS account has no role carrying the SecurityAudit managed policy. Without it, cross-account security tooling has no scoped read-only identity to use and tends to be granted far broader access instead. Reported per account because the absence of a node cannot be reached from that node.",
    output_model=AwsIamSecurityauditRoleExistsOutput,
    facts=(_aws_iam_securityaudit_role_exists,),
    tags=("iam", "hygiene", "cspm", "low"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.16"),
        soc2_tsc("CC7.1"),
    ),
)


class AwsIamSupportRoleExistsOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_iam_support_role_exists = Fact(
    id="aws_iam_support_role_exists",
    name="Account without AWSSupportAccess role",
    description="Accounts with no role attached to the AWSSupportAccess managed policy.",
    cypher_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSRole)-[:POLICY]->(p:AWSManagedPolicy)
            WHERE p.arn =~ 'arn:[^:]+:iam::aws:policy/AWSSupportAccess'
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSRole)-[:POLICY]->(p:AWSManagedPolicy)
            WHERE p.arn =~ 'arn:[^:]+:iam::aws:policy/AWSSupportAccess'
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_count_query="""
        MATCH (a:AWSAccount) WHERE a.inscope = true
        RETURN COUNT(a) AS count

    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_support_role_exists = Rule(
    id="aws_iam_support_role_exists",
    name="AWS account missing an incident support role",
    description="AWS account has no role carrying the AWSSupportAccess managed policy, so no delegated principal can open or manage AWS Support incidents. Long-standing CIS AWS 2.16, which this repository lists as an open gap because the managed-policy attachment it needs was missing from the graph. Reported per account because the absence of a node cannot be reached from that node.",
    output_model=AwsIamSupportRoleExistsOutput,
    facts=(_aws_iam_support_role_exists,),
    tags=("iam", "hygiene", "cspm", "low"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("8.16"),
        soc2_tsc("CC7.1"),
    ),
)


class AwsIamSamlProviderExistsOutput(Finding):
    account_id: str | None = None
    account: str | None = None


_aws_iam_saml_provider_exists = Fact(
    id="aws_iam_saml_provider_exists",
    name="Account without SAML provider",
    description="Accounts with no AWSSAMLProvider resource.",
    cypher_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSSAMLProvider)
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_visual_query="""
    MATCH (a:AWSAccount) WHERE a.inscope = true
          AND NOT EXISTS {
            MATCH (a)-[:RESOURCE]->(:AWSSAMLProvider)
        }
        RETURN a.id AS account_id, a.name AS account

    """,
    cypher_count_query="""
        MATCH (a:AWSAccount) WHERE a.inscope = true
        RETURN COUNT(a) AS count

    """,
    asset_label="AWSAccount",
    asset_id_field="account_id",
    identity_fields=("account_id", "account"),
    module=Module.AWS,
    maturity=Maturity.EXPERIMENTAL,
)


aws_iam_saml_provider_exists = Rule(
    id="aws_iam_saml_provider_exists",
    name="AWS account without a SAML identity provider",
    description="AWS account has no SAML provider, so the console cannot federate to a central identity provider and every console user needs a standalone IAM password. Reported per account because the absence of a node cannot be reached from that node.",
    output_model=AwsIamSamlProviderExistsOutput,
    facts=(_aws_iam_saml_provider_exists,),
    tags=("iam", "hygiene", "cspm", "low"),
    version="0.1.0",
    frameworks=(
        iso27001_annex_a("5.17"),
        soc2_tsc("CC6.1"),
    ),
)
