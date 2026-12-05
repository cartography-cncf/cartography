from datetime import datetime

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"

KMS_KEY_ARN = (
    "arn:aws:kms:us-east-1:000000000000:key/11111111-2222-3333-4444-555555555555"
)
VAULT_ARN = "arn:aws:backup:us-east-1:000000000000:backup-vault:primary-vault"
LOCKED_VAULT_ARN = "arn:aws:backup:us-east-1:000000000000:backup-vault:locked-vault"
PLAN_ID = "aaaaaaaa-1111-2222-3333-444444444444"
PLAN_ARN = f"arn:aws:backup:us-east-1:000000000000:backup-plan:{PLAN_ID}"
SELECTION_ID = "bbbbbbbb-1111-2222-3333-444444444444"
BACKUP_ROLE_ARN = "arn:aws:iam::000000000000:role/backup-service-role"
VOLUME_ID = "vol-0123456789abcdef0"
VOLUME_ARN = f"arn:aws:ec2:us-east-1:000000000000:volume/{VOLUME_ID}"
TABLE_ARN = "arn:aws:dynamodb:us-east-1:000000000000:table/orders"
INSTANCE_ID = "i-0123456789abcdef0"
INSTANCE_ARN = f"arn:aws:ec2:us-east-1:000000000000:instance/{INSTANCE_ID}"
BUCKET_NAME = "example-backup-bucket"
BUCKET_ARN = f"arn:aws:s3:::{BUCKET_NAME}"
UNSYNCED_DB_ARN = "arn:aws:rds:us-east-1:000000000000:db:not-synced-db"
RECOVERY_POINT_ARN = "arn:aws:ec2:us-east-1::snapshot/snap-0123456789abcdef0"

LIST_BACKUP_VAULTS = [
    {
        "BackupVaultName": "primary-vault",
        "BackupVaultArn": VAULT_ARN,
        "VaultType": "BACKUP_VAULT",
        "VaultState": "AVAILABLE",
        "CreationDate": datetime(2026, 1, 1, 0, 0, 0),
        "EncryptionKeyArn": KMS_KEY_ARN,
        "CreatorRequestId": "request-1",
        "NumberOfRecoveryPoints": 12,
        "Locked": False,
    },
    {
        "BackupVaultName": "locked-vault",
        "BackupVaultArn": LOCKED_VAULT_ARN,
        "VaultType": "BACKUP_VAULT",
        "VaultState": "AVAILABLE",
        "CreationDate": datetime(2026, 1, 2, 0, 0, 0),
        "NumberOfRecoveryPoints": 0,
        "Locked": True,
        "MinRetentionDays": 7,
        "MaxRetentionDays": 365,
        "LockDate": datetime(2026, 1, 5, 0, 0, 0),
    },
]

LIST_BACKUP_PLANS = [
    {
        "BackupPlanArn": PLAN_ARN,
        "BackupPlanId": PLAN_ID,
        "CreationDate": datetime(2026, 1, 1, 0, 0, 0),
        "VersionId": "version-1",
        "BackupPlanName": "daily",
        "LastExecutionDate": datetime(2026, 2, 1, 5, 0, 0),
    },
]

GET_BACKUP_PLAN = {
    PLAN_ID: {
        "BackupPlan": {
            "BackupPlanName": "daily",
            "Rules": [
                {
                    "RuleName": "daily-rule",
                    "TargetBackupVaultName": "primary-vault",
                    "ScheduleExpression": "cron(0 5 ? * * *)",
                    "Lifecycle": {"DeleteAfterDays": 35},
                    "RuleId": "rule-1",
                },
            ],
        },
        "BackupPlanId": PLAN_ID,
        "BackupPlanArn": PLAN_ARN,
        "VersionId": "version-1",
    },
}

LIST_BACKUP_SELECTIONS = {
    PLAN_ID: [
        {
            "SelectionId": SELECTION_ID,
            "SelectionName": "tagged-resources",
            "BackupPlanId": PLAN_ID,
            "CreationDate": datetime(2026, 1, 1, 0, 0, 0),
            "IamRoleArn": BACKUP_ROLE_ARN,
        },
    ],
}

LIST_PROTECTED_RESOURCES = [
    {
        "ResourceArn": VOLUME_ARN,
        "ResourceType": "EBS",
        "LastBackupTime": datetime(2026, 2, 1, 5, 10, 0),
        "LastBackupVaultArn": VAULT_ARN,
        "LastRecoveryPointArn": RECOVERY_POINT_ARN,
    },
    {
        "ResourceArn": TABLE_ARN,
        "ResourceType": "DynamoDB",
        "ResourceName": "orders",
        "LastBackupTime": datetime(2026, 2, 1, 5, 20, 0),
        "LastBackupVaultArn": VAULT_ARN,
    },
    {
        "ResourceArn": INSTANCE_ARN,
        "ResourceType": "EC2",
        "LastBackupTime": datetime(2026, 2, 1, 5, 25, 0),
        "LastBackupVaultArn": VAULT_ARN,
    },
    {
        "ResourceArn": BUCKET_ARN,
        "ResourceType": "S3",
        "ResourceName": BUCKET_NAME,
        "LastBackupTime": datetime(2026, 2, 1, 5, 28, 0),
        "LastBackupVaultArn": VAULT_ARN,
    },
    {
        "ResourceArn": UNSYNCED_DB_ARN,
        "ResourceType": "RDS",
        "ResourceName": "not-synced-db",
        "LastBackupTime": datetime(2026, 2, 1, 5, 30, 0),
        "LastBackupVaultArn": VAULT_ARN,
    },
]
