from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class AWSBackupVaultNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("BackupVaultArn", description="The vault ARN.")
    arn: PropertyRef = PropertyRef(
        "BackupVaultArn",
        extra_index=True,
        description="The Amazon Resource Name (ARN) of the backup vault.",
    )
    name: PropertyRef = PropertyRef(
        "BackupVaultName",
        extra_index=True,
        description="The name of the backup vault. Names are unique per account and region.",
    )
    region: PropertyRef = PropertyRef(
        "Region", set_in_kwargs=True, description="The AWS region of the vault."
    )
    vault_type: PropertyRef = PropertyRef(
        "VaultType",
        description="The vault type, such as `BACKUP_VAULT` or `LOGICALLY_AIR_GAPPED_BACKUP_VAULT`.",
    )
    vault_state: PropertyRef = PropertyRef(
        "VaultState",
        description="The vault state, such as `CREATING`, `AVAILABLE`, or `FAILED`.",
    )
    creation_date: PropertyRef = PropertyRef(
        "CreationDate", description="When AWS Backup created the vault."
    )
    encryption_key_arn: PropertyRef = PropertyRef(
        "EncryptionKeyArn",
        description="The ARN of the KMS key that encrypts the recovery points in the vault.",
    )
    number_of_recovery_points: PropertyRef = PropertyRef(
        "NumberOfRecoveryPoints",
        description="The number of recovery points in the vault.",
    )
    locked: PropertyRef = PropertyRef(
        "Locked",
        description="Whether AWS Backup Vault Lock protects the vault.",
    )
    min_retention_days: PropertyRef = PropertyRef(
        "MinRetentionDays",
        description="The minimum retention period, in days, that Vault Lock enforces.",
    )
    max_retention_days: PropertyRef = PropertyRef(
        "MaxRetentionDays",
        description="The maximum retention period, in days, that Vault Lock enforces.",
    )
    lock_date: PropertyRef = PropertyRef(
        "LockDate",
        description="When the Vault Lock configuration becomes immutable.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupVaultToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupVaultToAWSAccountRel(CartographyRelSchema):
    """
    Scopes each backup vault to the AWS account it was found in.
    """

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSBackupVaultToAWSAccountRelProperties = (
        AWSBackupVaultToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupVaultToKMSKeyRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSBackupVaultToKMSKeyRel(CartographyRelSchema):
    """Links a backup vault to the KMS key that encrypts its recovery points."""

    target_node_label: str = "AWSKMSKey"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("EncryptionKeyArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ENCRYPTED_BY"
    properties: AWSBackupVaultToKMSKeyRelProperties = (
        AWSBackupVaultToKMSKeyRelProperties()
    )


@dataclass(frozen=True)
class AWSBackupVaultSchema(CartographyNodeSchema):
    """Representation of an AWS Backup [backup vault](https://docs.aws.amazon.com/aws-backup/latest/devguide/API_BackupVaultListMember.html).

    A vault stores recovery points. The `ENCRYPTED_BY` relationship exists only
    when the `kms` sync has loaded the vault's key.
    """

    label: str = "AWSBackupVault"
    properties: AWSBackupVaultNodeProperties = AWSBackupVaultNodeProperties()
    sub_resource_relationship: AWSBackupVaultToAWSAccountRel = (
        AWSBackupVaultToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [AWSBackupVaultToKMSKeyRel()],
    )
