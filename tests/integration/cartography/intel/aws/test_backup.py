from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws.backup
from cartography.intel.aws.backup import sync
from tests.data.aws.backup import BACKUP_ROLE_ARN
from tests.data.aws.backup import BUCKET_ARN
from tests.data.aws.backup import BUCKET_NAME
from tests.data.aws.backup import GET_BACKUP_PLAN
from tests.data.aws.backup import INSTANCE_ARN
from tests.data.aws.backup import INSTANCE_ID
from tests.data.aws.backup import KMS_KEY_ARN
from tests.data.aws.backup import LIST_BACKUP_PLANS
from tests.data.aws.backup import LIST_BACKUP_SELECTIONS
from tests.data.aws.backup import LIST_BACKUP_VAULTS
from tests.data.aws.backup import LIST_PROTECTED_RESOURCES
from tests.data.aws.backup import LOCKED_VAULT_ARN
from tests.data.aws.backup import PLAN_ARN
from tests.data.aws.backup import PLAN_ID
from tests.data.aws.backup import SELECTION_ID
from tests.data.aws.backup import TABLE_ARN
from tests.data.aws.backup import TEST_ACCOUNT_ID
from tests.data.aws.backup import TEST_REGION
from tests.data.aws.backup import UNSYNCED_DB_ARN
from tests.data.aws.backup import VAULT_ARN
from tests.data.aws.backup import VOLUME_ARN
from tests.data.aws.backup import VOLUME_ID
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
SELECTION_NODE_ID = f"{PLAN_ARN}/selection/{SELECTION_ID}"


def _seed_existing_resources(neo4j_session, update_tag):
    # Nodes that other AWS modules own. The Backup sync must match them, not
    # create them.
    neo4j_session.run(
        """
        MERGE (k:AWSKMSKey {id: '11111111-2222-3333-4444-555555555555'})
        SET k.arn = $kms_arn, k.lastupdated = $update_tag
        MERGE (v:AWSEBSVolume {id: $volume_id})
        SET v.arn = $volume_arn, v.lastupdated = $update_tag
        MERGE (t:AWSDynamoDBTable {id: $table_arn})
        SET t.arn = $table_arn, t.lastupdated = $update_tag
        MERGE (r:AWSRole {id: $role_arn})
        SET r.arn = $role_arn, r.lastupdated = $update_tag
        MERGE (i:AWSEC2Instance {id: $instance_id})
        SET i.arn = $instance_arn, i.lastupdated = $update_tag
        MERGE (b:AWSS3Bucket {id: $bucket_name})
        SET b.arn = $bucket_arn, b.lastupdated = $update_tag
        """,
        instance_id=INSTANCE_ID,
        instance_arn=INSTANCE_ARN,
        bucket_name=BUCKET_NAME,
        bucket_arn=BUCKET_ARN,
        kms_arn=KMS_KEY_ARN,
        volume_id=VOLUME_ID,
        volume_arn=VOLUME_ARN,
        table_arn=TABLE_ARN,
        role_arn=BACKUP_ROLE_ARN,
        update_tag=update_tag,
    )


def _patch_get_functions():
    return (
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_vaults",
            return_value=LIST_BACKUP_VAULTS,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plans",
            return_value=LIST_BACKUP_PLANS,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plan_details",
            side_effect=lambda session, region, plan_ids: (
                {plan_id: GET_BACKUP_PLAN[plan_id] for plan_id in plan_ids},
                True,
            ),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_selections",
            side_effect=lambda session, region, plan_ids: (
                {
                    plan_id: LIST_BACKUP_SELECTIONS.get(plan_id, [])
                    for plan_id in plan_ids
                },
                True,
            ),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_protected_resources",
            return_value=LIST_PROTECTED_RESOURCES,
        ),
    )


def _run_sync(neo4j_session, update_tag):
    patches = _patch_get_functions()
    for p in patches:
        p.start()
    try:
        sync(
            neo4j_session,
            MagicMock(),
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            update_tag,
            {"UPDATE_TAG": update_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )
    finally:
        for p in patches:
            p.stop()


def test_sync_backup(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _seed_existing_resources(neo4j_session, TEST_UPDATE_TAG)

    # Act
    _run_sync(neo4j_session, TEST_UPDATE_TAG)

    # Assert: vaults
    assert check_nodes(
        neo4j_session,
        "AWSBackupVault",
        ["id", "name", "locked", "number_of_recovery_points", "region"],
    ) == {
        (VAULT_ARN, "primary-vault", False, 12, TEST_REGION),
        (LOCKED_VAULT_ARN, "locked-vault", True, 0, TEST_REGION),
    }
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSBackupVault",
        "id",
        "RESOURCE",
    ) == {(TEST_ACCOUNT_ID, VAULT_ARN), (TEST_ACCOUNT_ID, LOCKED_VAULT_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupVault",
        "id",
        "AWSKMSKey",
        "arn",
        "ENCRYPTED_BY",
    ) == {(VAULT_ARN, KMS_KEY_ARN)}

    # Assert: plans and the vaults their rules write to
    assert check_nodes(
        neo4j_session,
        "AWSBackupPlan",
        ["id", "name", "plan_id", "version_id", "rule_count"],
    ) == {(PLAN_ARN, "daily", PLAN_ID, "version-1", 1)}
    assert neo4j_session.run(
        "MATCH (p:AWSBackupPlan) RETURN p.target_vault_names AS names",
    ).single()["names"] == ["primary-vault"]
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSBackupPlan",
        "id",
        "RESOURCE",
    ) == {(TEST_ACCOUNT_ID, PLAN_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupVault",
        "id",
        "BACKS_UP_TO",
    ) == {(PLAN_ARN, VAULT_ARN)}

    # Assert: selections
    assert check_nodes(
        neo4j_session,
        "AWSBackupSelection",
        ["id", "name", "iam_role_arn", "backup_plan_arn"],
    ) == {(SELECTION_NODE_ID, "tagged-resources", BACKUP_ROLE_ARN, PLAN_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSBackupSelection",
        "id",
        "RESOURCE",
    ) == {(TEST_ACCOUNT_ID, SELECTION_NODE_ID)}
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupSelection",
        "id",
        "HAS_SELECTION",
    ) == {(PLAN_ARN, SELECTION_NODE_ID)}
    assert check_rels(
        neo4j_session,
        "AWSBackupSelection",
        "id",
        "AWSRole",
        "arn",
        "ASSOCIATED_WITH",
    ) == {(SELECTION_NODE_ID, BACKUP_ROLE_ARN)}

    # Assert: protected resources, including one whose resource is not in the graph
    assert check_nodes(
        neo4j_session,
        "AWSBackupProtectedResource",
        ["id", "resource_type"],
    ) == {
        (VOLUME_ARN, "EBS"),
        (TABLE_ARN, "DynamoDB"),
        (INSTANCE_ARN, "EC2"),
        (BUCKET_ARN, "S3"),
        (UNSYNCED_DB_ARN, "RDS"),
    }
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSBackupProtectedResource",
        "id",
        "RESOURCE",
    ) == {
        (TEST_ACCOUNT_ID, VOLUME_ARN),
        (TEST_ACCOUNT_ID, TABLE_ARN),
        (TEST_ACCOUNT_ID, INSTANCE_ARN),
        (TEST_ACCOUNT_ID, BUCKET_ARN),
        (TEST_ACCOUNT_ID, UNSYNCED_DB_ARN),
    }
    assert check_rels(
        neo4j_session,
        "AWSBackupProtectedResource",
        "id",
        "AWSBackupVault",
        "id",
        "LAST_BACKED_UP_TO",
    ) == {
        (VOLUME_ARN, VAULT_ARN),
        (TABLE_ARN, VAULT_ARN),
        (INSTANCE_ARN, VAULT_ARN),
        (BUCKET_ARN, VAULT_ARN),
        (UNSYNCED_DB_ARN, VAULT_ARN),
    }
    assert check_rels(
        neo4j_session,
        "AWSBackupProtectedResource",
        "id",
        "AWSEBSVolume",
        "arn",
        "BACKS_UP",
    ) == {(VOLUME_ARN, VOLUME_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupProtectedResource",
        "id",
        "AWSDynamoDBTable",
        "arn",
        "BACKS_UP",
    ) == {(TABLE_ARN, TABLE_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupProtectedResource",
        "id",
        "AWSEC2Instance",
        "arn",
        "BACKS_UP",
    ) == {(INSTANCE_ARN, INSTANCE_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupProtectedResource",
        "id",
        "AWSS3Bucket",
        "arn",
        "BACKS_UP",
    ) == {(BUCKET_ARN, BUCKET_ARN)}
    # The protected RDS instance is not in the graph, so no BACKS_UP edge and no
    # placeholder node.
    assert (
        neo4j_session.run(
            "MATCH (n:AWSRDSInstance) RETURN count(n) AS c",
        ).single()["c"]
        == 0
    )


def test_sync_backup_cleanup_removes_stale_nodes(neo4j_session):
    # Arrange: a first sync, then a second sync where one vault and the plan are gone.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _seed_existing_resources(neo4j_session, TEST_UPDATE_TAG)
    _run_sync(neo4j_session, TEST_UPDATE_TAG)

    new_tag = TEST_UPDATE_TAG + 1
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, new_tag)

    # Act
    with (
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_vaults",
            return_value=LIST_BACKUP_VAULTS[:1],
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plans",
            return_value=[],
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plan_details",
            return_value=({}, True),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_selections",
            return_value=({}, True),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_protected_resources",
            return_value=LIST_PROTECTED_RESOURCES[:1],
        ),
    ):
        sync(
            neo4j_session,
            MagicMock(),
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            new_tag,
            {"UPDATE_TAG": new_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )

    # Assert
    assert check_nodes(neo4j_session, "AWSBackupVault", ["id"]) == {(VAULT_ARN,)}
    assert check_nodes(neo4j_session, "AWSBackupPlan", ["id"]) == set()
    assert check_nodes(neo4j_session, "AWSBackupSelection", ["id"]) == set()
    assert check_nodes(neo4j_session, "AWSBackupProtectedResource", ["id"]) == {
        (VOLUME_ARN,),
    }
    # Nodes owned by other modules are untouched.
    assert check_nodes(neo4j_session, "AWSEBSVolume", ["id"]) == {(VOLUME_ID,)}
    assert check_nodes(neo4j_session, "AWSDynamoDBTable", ["id"]) == {(TABLE_ARN,)}


def _resync_with_plan_reads(neo4j_session, update_tag, plan_details, selections):
    with (
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_vaults",
            return_value=LIST_BACKUP_VAULTS,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plans",
            return_value=LIST_BACKUP_PLANS,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plan_details",
            return_value=plan_details,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_selections",
            return_value=selections,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_protected_resources",
            return_value=LIST_PROTECTED_RESOURCES,
        ),
    ):
        sync(
            neo4j_session,
            MagicMock(),
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            update_tag,
            {"UPDATE_TAG": update_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )


def _first_sync(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _seed_existing_resources(neo4j_session, TEST_UPDATE_TAG)
    _run_sync(neo4j_session, TEST_UPDATE_TAG)
    new_tag = TEST_UPDATE_TAG + 1
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, new_tag)
    return new_tag


def test_sync_backup_preserves_a_plan_that_cannot_be_read(neo4j_session):
    # Arrange
    new_tag = _first_sync(neo4j_session)

    # Act: `GetBackupPlan` is denied, so the plan details are incomplete.
    _resync_with_plan_reads(
        neo4j_session,
        new_tag,
        plan_details=({}, False),
        selections=(LIST_BACKUP_SELECTIONS, True),
    )

    # Assert: the plan, its selection, and their relationships survive cleanup.
    assert check_nodes(neo4j_session, "AWSBackupPlan", ["id"]) == {(PLAN_ARN,)}
    assert check_nodes(neo4j_session, "AWSBackupSelection", ["id"]) == {
        (SELECTION_NODE_ID,),
    }
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupVault",
        "id",
        "BACKS_UP_TO",
    ) == {(PLAN_ARN, VAULT_ARN)}
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupSelection",
        "id",
        "HAS_SELECTION",
    ) == {(PLAN_ARN, SELECTION_NODE_ID)}


def test_sync_backup_preserves_selections_that_cannot_be_listed(neo4j_session):
    # Arrange
    new_tag = _first_sync(neo4j_session)

    # Act: `ListBackupSelections` is denied for the plan.
    _resync_with_plan_reads(
        neo4j_session,
        new_tag,
        plan_details=(GET_BACKUP_PLAN, True),
        selections=({}, False),
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSBackupPlan", ["id"]) == {(PLAN_ARN,)}
    assert check_nodes(neo4j_session, "AWSBackupSelection", ["id"]) == {
        (SELECTION_NODE_ID,),
    }
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupSelection",
        "id",
        "HAS_SELECTION",
    ) == {(PLAN_ARN, SELECTION_NODE_ID)}


def test_sync_backup_removes_selections_when_the_listing_is_empty(neo4j_session):
    # Arrange
    new_tag = _first_sync(neo4j_session)

    # Act: the listing succeeds and returns no selections.
    _resync_with_plan_reads(
        neo4j_session,
        new_tag,
        plan_details=(GET_BACKUP_PLAN, True),
        selections=({PLAN_ID: []}, True),
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSBackupPlan", ["id"]) == {(PLAN_ARN,)}
    assert check_nodes(neo4j_session, "AWSBackupSelection", ["id"]) == set()


def test_sync_backup_preserves_data_when_region_listings_are_skipped(neo4j_session):
    # Arrange
    new_tag = _first_sync(neo4j_session)

    # Act: every regional listing is skipped, for example by a timeout.
    with (
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_vaults",
            return_value=None,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plans",
            return_value=None,
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_plan_details",
            return_value=({}, True),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_backup_selections",
            return_value=({}, True),
        ),
        patch.object(
            cartography.intel.aws.backup,
            "get_protected_resources",
            return_value=None,
        ),
    ):
        sync(
            neo4j_session,
            MagicMock(),
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            new_tag,
            {"UPDATE_TAG": new_tag, "AWS_ID": TEST_ACCOUNT_ID},
        )

    # Assert: the last-known-good nodes and their relationships survive cleanup.
    assert check_nodes(neo4j_session, "AWSBackupVault", ["id"]) == {
        (VAULT_ARN,),
        (LOCKED_VAULT_ARN,),
    }
    assert check_nodes(neo4j_session, "AWSBackupPlan", ["id"]) == {(PLAN_ARN,)}
    assert check_nodes(neo4j_session, "AWSBackupSelection", ["id"]) == {
        (SELECTION_NODE_ID,),
    }
    assert check_nodes(
        neo4j_session,
        "AWSBackupProtectedResource",
        ["id"],
    ) == {(resource["ResourceArn"],) for resource in LIST_PROTECTED_RESOURCES}
    assert check_rels(
        neo4j_session,
        "AWSBackupPlan",
        "id",
        "AWSBackupVault",
        "id",
        "BACKS_UP_TO",
    ) == {(PLAN_ARN, VAULT_ARN)}
