from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

import cartography.intel.aws.s3
import cartography.intel.aws.sns
import tests.data.aws.s3
from cartography.client.core.tx import read_list_of_dicts_tx
from cartography.intel.aws.s3 import FETCH_FAILED
from cartography.intel.aws.s3 import sync
from cartography.rules.data.rules.object_storage_public import _aws_s3_public
from tests.data.aws.s3 import GET_S3_BUCKET_DETAILS
from tests.data.aws.s3 import LIST_BUCKETS
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789


@patch.object(
    cartography.intel.aws.s3,
    "_sync_s3_notifications",
)
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_details",
    return_value=iter(GET_S3_BUCKET_DETAILS),
)
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=LIST_BUCKETS,
)
def test_sync_s3(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    Ensure that S3 sync creates buckets, ACLs, and policy statements with correct relationships.
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - AWSS3Bucket nodes exist
    assert check_nodes(neo4j_session, "AWSS3Bucket", ["id", "name", "region"]) == {
        ("bucket-1", "bucket-1", "eu-west-1"),
        ("bucket-2", "bucket-2", "me-south-1"),
        ("bucket-3", "bucket-3", None),
    }

    # Assert - Relationships (AWSAccount)-[RESOURCE]->(AWSS3Bucket)
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSS3Bucket",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "bucket-1"),
        (TEST_ACCOUNT_ID, "bucket-2"),
        (TEST_ACCOUNT_ID, "bucket-3"),
    }

    # Assert - AWSS3Acl nodes exist
    assert (
        len(check_nodes(neo4j_session, "AWSS3Acl", ["id"])) == 5
    )  # 1 for bucket-1, 2 for bucket-2, 2 for bucket-3

    # Assert - Relationships (AWSS3Acl)-[APPLIES_TO]->(AWSS3Bucket)
    acl_rels = check_rels(
        neo4j_session,
        "AWSS3Acl",
        "id",
        "AWSS3Bucket",
        "id",
        "APPLIES_TO",
        rel_direction_right=True,
    )
    assert len(acl_rels) == 5

    # Assert - AWSS3PolicyStatement nodes exist (only for bucket-1)
    assert len(check_nodes(neo4j_session, "AWSS3PolicyStatement", ["id"])) == 3

    # Assert - Relationships (AWSS3Bucket)-[POLICY_STATEMENT]->(AWSS3PolicyStatement)
    assert check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "id",
        "AWSS3PolicyStatement",
        "id",
        "POLICY_STATEMENT",
        rel_direction_right=True,
    ) == {
        ("bucket-1", "bucket-1/policy_statement/1/IPAllow"),
        ("bucket-1", "bucket-1/policy_statement/2/S3PolicyId2"),
        ("bucket-1", "bucket-1/policy_statement/3/"),
    }


def test_load_s3_buckets(neo4j_session, *args):
    """
    Ensure that expected buckets get loaded with their key fields.
    """
    data = tests.data.aws.s3.LIST_BUCKETS
    cartography.intel.aws.s3.load_s3_buckets(
        neo4j_session,
        data,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        (
            "bucket-1",
            "bucket-1",
            "eu-west-1",
        ),
        (
            "bucket-2",
            "bucket-2",
            "me-south-1",
        ),
        (
            "bucket-3",
            "bucket-3",
            None,
        ),
    }

    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3Bucket) return s.id, s.name, s.region
        """,
    )
    actual_nodes = {
        (
            n["s.id"],
            n["s.name"],
            n["s.region"],
        )
        for n in nodes
    }
    assert actual_nodes == expected_nodes


def test_load_s3_encryption(neo4j_session, *args):
    """
    Ensure that expected bucket gets loaded with their encryption fields.
    """
    # Seed the KMS key referenced by bucket-1 so the ENCRYPTED_BY edge can match
    # it at load time.
    neo4j_session.run(
        """
        MERGE (k:AWSKMSKey{id: $key_id})
        SET k.arn = $key_arn, k.lastupdated = $update_tag
        """,
        key_id="9a1ad414-6e3b-47ce-8366-6b8f26ba467d",
        key_arn="arn:aws:kms:eu-east-1:000000000000:key/9a1ad414-6e3b-47ce-8366-6b8f26ba467d",
        update_tag=TEST_UPDATE_TAG,
    )
    data = tests.data.aws.s3.GET_ENCRYPTION
    cartography.intel.aws.s3._load_s3_encryption(neo4j_session, data, TEST_UPDATE_TAG)

    expected_nodes = {
        (
            "bucket-1",
            True,
            "aws:kms",
            "arn:aws:kms:eu-east-1:000000000000:key/9a1ad414-6e3b-47ce-8366-6b8f26ba467d",
            False,
        ),
    }

    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3Bucket)
        WHERE s.id = 'bucket-1'
        RETURN s.id, s.default_encryption, s.encryption_algorithm, s.encryption_key_id, s.bucket_key_enabled
        """,
    )
    actual_nodes = {
        (
            n["s.id"],
            n["s.default_encryption"],
            n["s.encryption_algorithm"],
            n["s.encryption_key_id"],
            n["s.bucket_key_enabled"],
        )
        for n in nodes
    }
    assert actual_nodes == expected_nodes

    # Canonical ontology edge: (:ObjectStorage)-[:ENCRYPTED_BY]->(:EncryptionKey)
    assert check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "id",
        "AWSKMSKey",
        "arn",
        "ENCRYPTED_BY",
        rel_direction_right=True,
    ) == {
        (
            "bucket-1",
            "arn:aws:kms:eu-east-1:000000000000:key/9a1ad414-6e3b-47ce-8366-6b8f26ba467d",
        ),
    }


def test_s3_encryption_relationship_cleanup(neo4j_session):
    """A stale (:AWSS3Bucket)-[:ENCRYPTED_BY]->(:AWSKMSKey) edge is removed when the
    bucket stops using that KMS key (key rotation or KMS encryption disabled).
    The edge lives on the S3BucketEncryptionSchema composite (no sub_resource),
    so it must be cleaned via its own rel-only cleanup."""
    key_arn = "arn:aws:kms:us-east-1:000000000000:key/cleanup-test-key"
    neo4j_session.run(
        "MERGE (k:AWSKMSKey{id: $id}) SET k.arn = $arn, k.lastupdated = $tag",
        id="cleanup-test-key",
        arn=key_arn,
        tag=TEST_UPDATE_TAG,
    )

    # First sync: the bucket is encrypted with the customer-managed KMS key.
    cartography.intel.aws.s3._load_s3_encryption(
        neo4j_session,
        {
            "bucket": "bucket-cleanup",
            "default_encryption": True,
            "encryption_algorithm": "aws:kms",
            "encryption_key_id": key_arn,
            "bucket_key_enabled": False,
        },
        TEST_UPDATE_TAG,
    )
    assert ("bucket-cleanup", key_arn) in check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "id",
        "AWSKMSKey",
        "arn",
        "ENCRYPTED_BY",
        rel_direction_right=True,
    )

    # Second sync at a new update tag: default encryption falls back to SSE-S3
    # (no KMS key), so no ENCRYPTED_BY edge is re-created.
    new_tag = TEST_UPDATE_TAG + 1
    cartography.intel.aws.s3._load_s3_encryption(
        neo4j_session,
        {
            "bucket": "bucket-cleanup",
            "default_encryption": True,
            "encryption_algorithm": "AES256",
            "encryption_key_id": None,
            "bucket_key_enabled": False,
        },
        new_tag,
    )
    # Use an account id that matches no other bucket so the scoped AWSS3Bucket node
    # cleanup leaves this file's shared buckets untouched; the encryption rel
    # cleanup (no sub_resource) runs globally and removes the stale edge.
    cartography.intel.aws.s3.cleanup_s3_buckets(
        neo4j_session,
        {"UPDATE_TAG": new_tag, "AWS_ID": "999999999999"},
    )

    # The stale edge to the old key must be gone.
    assert ("bucket-cleanup", key_arn) not in check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "id",
        "AWSKMSKey",
        "arn",
        "ENCRYPTED_BY",
        rel_direction_right=True,
    )


def test_load_s3_policies(neo4j_session, *args):
    """
    Ensure that expected bucket policy statements are loaded with their key fields.
    """
    data = cartography.intel.aws.s3.parse_policy_statements(
        "bucket-1",
        tests.data.aws.s3.LIST_STATEMENTS,
    )
    cartography.intel.aws.s3._load_s3_policy_statements(
        neo4j_session,
        data,
        TEST_UPDATE_TAG,
    )

    expected_nodes = [
        (
            "S3PolicyId1",
            "2012-10-17",
            "bucket-1/policy_statement/1/IPAllow",
            "IPAllow",
            "Deny",
            '"*"',
            "s3:*",
            [
                "arn:aws:s3:::DOC-EXAMPLE-BUCKET",
                "arn:aws:s3:::DOC-EXAMPLE-BUCKET/*",
            ],
            '{"NotIpAddress": {"aws:SourceIp": "54.240.143.0/24"}}',
        ),
        (
            "S3PolicyId1",
            "2012-10-17",
            "bucket-1/policy_statement/2/S3PolicyId2",
            "S3PolicyId2",
            "Deny",
            '"*"',
            "s3:*",
            "arn:aws:s3:::DOC-EXAMPLE-BUCKET/taxdocuments/*",
            '{"Null": {"aws:MultiFactorAuthAge": true}}',
        ),
        (
            "S3PolicyId1",
            "2012-10-17",
            "bucket-1/policy_statement/3/",
            "",
            "Allow",
            '"*"',
            ["s3:GetObject"],
            "arn:aws:s3:::DOC-EXAMPLE-BUCKET/*",
            None,
        ),
    ]

    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3PolicyStatement)
        WHERE s.bucket = 'bucket-1'
        RETURN
        s.policy_id, s.policy_version, s.id, s.sid, s.effect, s.principal, s.action, s.resource, s.condition
        """,
    )
    actual_nodes = [
        (
            n["s.policy_id"],
            n["s.policy_version"],
            n["s.id"],
            n["s.sid"],
            n["s.effect"],
            n["s.principal"],
            n["s.action"],
            n["s.resource"],
            n["s.condition"],
        )
        for n in nodes
    ]
    assert len(actual_nodes) == 3
    for node in actual_nodes:
        assert node in expected_nodes

    actual_relationships = neo4j_session.run(
        """
        MATCH (:AWSS3Bucket{id:"bucket-1"})-[r:POLICY_STATEMENT]->(:AWSS3PolicyStatement) RETURN count(r)
        """,
    )

    assert actual_relationships.single().value() == 3


def test_load_s3_bucket_ownership(neo4j_session, *args):
    """
    Ensure that expected bucket gets loaded with their bucket ownership controls fields.
    """
    data = tests.data.aws.s3.GET_BUCKET_OWNERSHIP_CONTROLS
    cartography.intel.aws.s3._load_bucket_ownership_controls(
        neo4j_session, data, TEST_UPDATE_TAG
    )

    expected_nodes = {
        (
            "bucket-1",
            "BucketOwnerPreferred",
        ),
    }

    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3Bucket)
        WHERE s.id = 'bucket-1'
        RETURN s.id, s.object_ownership
        """,
    )
    actual_nodes = {
        (
            n["s.id"],
            n["s.object_ownership"],
        )
        for n in nodes
    }
    assert actual_nodes == expected_nodes


def test_s3_sns_relationship(neo4j_session):
    """Test that S3 bucket to SNS topic relationships are created correctly."""

    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    cartography.intel.aws.s3.load_s3_buckets(
        neo4j_session,
        tests.data.aws.s3.LIST_BUCKETS,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    cartography.intel.aws.sns.load_sns_topics(
        neo4j_session,
        tests.data.aws.s3.SNS_TOPICS,
        "us-east-1",
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    parsed_notifications = cartography.intel.aws.s3.parse_notification_configuration(
        "bucket-1",
        tests.data.aws.s3.S3_NOTIFICATIONS,
    )

    cartography.intel.aws.s3._load_s3_notifications(
        neo4j_session,
        parsed_notifications,
        TEST_UPDATE_TAG,
    )

    assert check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "id",
        "AWSSNSTopic",
        "arn",
        "NOTIFIES",
        rel_direction_right=True,
    ) == {
        ("bucket-1", "arn:aws:sns:us-east-1:123456789012:test-topic"),
    }

    cartography.intel.aws.s3._cleanup_s3_notifications(
        neo4j_session,
        "bucket-1",
        TEST_UPDATE_TAG + 1,
    )

    assert (
        check_rels(
            neo4j_session,
            "AWSS3Bucket",
            "id",
            "AWSSNSTopic",
            "arn",
            "NOTIFIES",
            rel_direction_right=True,
        )
        == set()
    )


def test_load_s3_bucket_logging(neo4j_session):
    """
    Ensure that expected bucket gets loaded with their bucket logging fields.
    """
    # Test enabled logging
    # Arrange
    parsed_data_enabled = cartography.intel.aws.s3.parse_bucket_logging(
        "bucket-1", tests.data.aws.s3.GET_BUCKET_LOGGING_ENABLED
    )
    expected_nodes_enabled = {
        (
            parsed_data_enabled["bucket"],
            parsed_data_enabled["logging_enabled"],
            parsed_data_enabled["target_bucket"],
        ),
    }

    # Act
    cartography.intel.aws.s3._load_bucket_logging(
        neo4j_session, [parsed_data_enabled], TEST_UPDATE_TAG
    )

    # Assert
    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3Bucket)
        WHERE s.name = 'bucket-1'
        RETURN s.name, s.logging_enabled, s.logging_target_bucket
        """,
    )
    actual_nodes = {
        (
            n["s.name"],
            n["s.logging_enabled"],
            n["s.logging_target_bucket"],
        )
        for n in nodes
    }
    assert actual_nodes == expected_nodes_enabled

    # Test disabled logging
    # Arrange
    parsed_data_disabled = cartography.intel.aws.s3.parse_bucket_logging(
        "bucket-2", tests.data.aws.s3.GET_BUCKET_LOGGING_DISABLED
    )
    expected_nodes_disabled = {
        (
            parsed_data_disabled["bucket"],
            parsed_data_disabled["logging_enabled"],
            parsed_data_disabled["target_bucket"],
        ),
    }

    # Act
    cartography.intel.aws.s3._load_bucket_logging(
        neo4j_session, [parsed_data_disabled], TEST_UPDATE_TAG
    )

    # Assert
    nodes = neo4j_session.run(
        """
        MATCH (s:AWSS3Bucket)
        WHERE s.name = 'bucket-2'
        RETURN s.name, s.logging_enabled, s.logging_target_bucket
        """,
    )
    actual_nodes = {
        (
            n["s.name"],
            n["s.logging_enabled"],
            n["s.logging_target_bucket"],
        )
        for n in nodes
    }
    assert actual_nodes == expected_nodes_disabled


@pytest.mark.parametrize(
    "region, partition",
    [("us-east-1", "aws"), ("us-gov-west-1", "aws-us-gov")],
)
@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=LIST_BUCKETS,
)
def test_sync_s3_bucket_arn_partition(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    region,
    partition,
    neo4j_session,
):
    """
    Bucket ARNs use the partition of the account, so IAM policy resources such as
    "arn:aws-us-gov:s3:::bucket-1/*" match the bucket node in AWS GovCloud (US).
    """
    # Arrange
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    mock_get_bucket_details.return_value = iter(GET_S3_BUCKET_DETAILS)
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    sync(
        neo4j_session,
        boto3_session,
        [region],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSS3Bucket", ["id", "arn"]) == {
        ("bucket-1", f"arn:{partition}:s3:::bucket-1"),
        ("bucket-2", f"arn:{partition}:s3:::bucket-2"),
        ("bucket-3", f"arn:{partition}:s3:::bucket-3"),
    }


_ACL_READ_ACTIONS = [
    "s3:ListBucket",
    "s3:ListBucketMultipartUploads",
    "s3:ListBucketVersions",
]

# Each value is (policy_anonymous_access, policy_anonymous_actions,
# anonymous_access, anonymous_actions, _ont_public).
_EXPOSURE_AFTER_FULL_SYNC = {
    "policy-public-bucket": (True, ["s3:GetObject"], True, ["s3:GetObject"], True),
    "acl-public-bucket": (False, [], True, _ACL_READ_ACTIONS, True),
    "policy-and-acl-public-bucket": (
        True,
        ["s3:GetObject"],
        True,
        sorted(["s3:GetObject", *_ACL_READ_ACTIONS]),
        True,
    ),
    "private-bucket": (False, [], False, [], False),
}


def _sorted_or_none(actions):
    # Keep null apart from an empty list.
    return None if actions is None else sorted(actions)


def _bucket_exposure(neo4j_session):
    return {
        record["name"]: (
            record["policy_anonymous_access"],
            _sorted_or_none(record["policy_anonymous_actions"]),
            record["anonymous_access"],
            _sorted_or_none(record["anonymous_actions"]),
            record["public"],
        )
        for record in neo4j_session.run(
            """
            MATCH (b:AWSS3Bucket)
            RETURN b.name AS name,
                   b.policy_anonymous_access AS policy_anonymous_access,
                   b.policy_anonymous_actions AS policy_anonymous_actions,
                   b.anonymous_access AS anonymous_access,
                   b.anonymous_actions AS anonymous_actions,
                   b._ont_public AS public
            """,
        )
    }


def _bucket_acl_exposure(neo4j_session):
    return {
        record["name"]: (
            record["acl_anonymous_access"],
            _sorted_or_none(record["acl_anonymous_actions"]),
        )
        for record in neo4j_session.run(
            """
            MATCH (b:AWSS3Bucket)
            RETURN b.name AS name,
                   b.acl_anonymous_access AS acl_anonymous_access,
                   b.acl_anonymous_actions AS acl_anonymous_actions
            """,
        )
    }


def _policy_statement_count(neo4j_session, bucket_name):
    return neo4j_session.run(
        """
        MATCH (:AWSS3Bucket {name: $name})-[:POLICY_STATEMENT]->(s:AWSS3PolicyStatement)
        RETURN count(s) AS statements
        """,
        name=bucket_name,
    ).single()["statements"]


def _sync_exposure_buckets(neo4j_session, mock_get_bucket_details, details, tag):
    mock_get_bucket_details.return_value = iter(details)
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        tag,
        {"UPDATE_TAG": tag, "AWS_ID": TEST_ACCOUNT_ID},
    )


def _with_policy(details, policy_by_bucket):
    return [
        (name, acl, policy_by_bucket.get(name, policy), *rest)
        for name, acl, policy, *rest in details
    ]


def _with_acl(details, acl_by_bucket):
    return [(name, acl_by_bucket.get(name, acl), *rest) for name, acl, *rest in details]


def _public_acl_grants(neo4j_session):
    return {
        (
            record["bucket"],
            record["permission"],
            record["acl_tag"],
            tuple(record["rel_tags"]),
        )
        for record in neo4j_session.run(
            """
            MATCH (a:AWSAccount)-[r1:RESOURCE]->(acl:AWSS3Acl)
                  -[r2:APPLIES_TO]->(b:AWSS3Bucket)
            WHERE acl.uri = 'http://acs.amazonaws.com/groups/global/AllUsers'
            RETURN b.name AS bucket, acl.permission AS permission,
                   acl.lastupdated AS acl_tag,
                   [r1.lastupdated, r2.lastupdated] AS rel_tags
            """,
        )
    }


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_keeps_policy_anonymous_access(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    The ACL analysis must not erase the anonymous access that the bucket policy grants.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    mock_get_bucket_details.return_value = iter(
        tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    )

    # Act
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - the policy result and the ACL result combine. The policy properties
    # hold the policy result alone, and a private bucket stores false and an empty
    # list, not null.
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC
    # The object storage rule now finds the bucket that is public only by policy.
    findings = neo4j_session.execute_read(
        read_list_of_dicts_tx,
        _aws_s3_public.cypher_query,
    )
    assert {f["id"] for f in findings} == {
        "policy-public-bucket",
        "acl-public-bucket",
        "policy-and-acl-public-bucket",
    }

    # Act - a second sync must give the same result
    next_tag = TEST_UPDATE_TAG + 1
    mock_get_bucket_details.return_value = iter(
        tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    )
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        next_tag,
        {"UPDATE_TAG": next_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_keeps_policy_result_when_policy_fetch_fails(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    A failed policy fetch skips the policy load, so the last policy result stays.
    """
    # Arrange - a first sync reads every bucket policy
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    mock_get_bucket_details.return_value = iter(
        tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    )
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )
    before = _bucket_exposure(neo4j_session)
    assert _policy_statement_count(neo4j_session, "policy-public-bucket") == 1

    # Act - a later sync where every policy fetch fails
    next_tag = TEST_UPDATE_TAG + 1
    mock_get_bucket_details.return_value = iter(
        [
            (name, acl, FETCH_FAILED, *rest)
            for name, acl, _policy, *rest in tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
        ]
    )
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        next_tag,
        {"UPDATE_TAG": next_tag, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - the policy result of the first sync still counts
    assert before == _EXPOSURE_AFTER_FULL_SYNC
    assert _bucket_exposure(neo4j_session) == before
    # The statements of the last policy result stay with that result.
    assert _policy_statement_count(neo4j_session, "policy-public-bucket") == 1
    assert _policy_statement_count(neo4j_session, "policy-and-acl-public-bucket") == 1


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_failed_policy_fetch_keeps_only_that_bucket_statements(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    A failed policy fetch keeps the statements of that bucket only. A bucket whose
    policy read succeeds and has no policy loses its old statements.
    """
    # Arrange - a first sync reads every bucket policy
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3PolicyStatement) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    details = tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        details,
        TEST_UPDATE_TAG,
    )

    # Act - the policy fetch of one bucket fails, and the other bucket has no policy
    next_tag = TEST_UPDATE_TAG + 1
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_policy(
            details,
            {
                "policy-public-bucket": FETCH_FAILED,
                "policy-and-acl-public-bucket": None,
            },
        ),
        next_tag,
    )

    # Assert - the failed bucket keeps its statement, with its relationships
    # touched in this sync, and the other bucket loses its statement
    assert check_nodes(
        neo4j_session,
        "AWSS3PolicyStatement",
        ["bucket", "lastupdated"],
    ) == {("policy-public-bucket", next_tag)}
    assert check_rels(
        neo4j_session,
        "AWSS3Bucket",
        "name",
        "AWSS3PolicyStatement",
        "bucket",
        "POLICY_STATEMENT",
        rel_direction_right=True,
    ) == {("policy-public-bucket", "policy-public-bucket")}
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSS3PolicyStatement",
        "bucket",
        "RESOURCE",
        rel_direction_right=True,
    ) == {(TEST_ACCOUNT_ID, "policy-public-bucket")}

    # Act - the next sync reads the policy, and the bucket no longer has one
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_policy(
            details,
            {"policy-public-bucket": None, "policy-and-acl-public-bucket": None},
        ),
        next_tag + 1,
    )

    # Assert - the old statement is gone
    assert check_nodes(neo4j_session, "AWSS3PolicyStatement", ["bucket"]) == set()


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_bucket_policy_never_read_stays_null(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    A bucket whose policy was never read has no policy result, so only the ACL counts.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    details = tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS

    # Act - the first sync of these buckets, where every policy fetch fails
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_policy(details, {name: FETCH_FAILED for name, *_ in details}),
        TEST_UPDATE_TAG,
    )

    # Assert - no policy result exists, and a bucket with no public ACL grant
    # reads null, not false
    assert _bucket_exposure(neo4j_session) == {
        "policy-public-bucket": (None, None, None, None, None),
        "acl-public-bucket": (None, None, True, _ACL_READ_ACTIONS, True),
        "policy-and-acl-public-bucket": (None, None, True, _ACL_READ_ACTIONS, True),
        "private-bucket": (None, None, None, None, None),
    }

    # Act - the next sync reads every policy
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        details,
        TEST_UPDATE_TAG + 1,
    )

    # Assert
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_keeps_acl_and_policy_results_apart(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    The raw ACL and policy results stay in their own properties, and the combined
    result follows the truth table in the AWSS3Bucket schema docs.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS,
        TEST_UPDATE_TAG,
    )

    # Assert - (acl_anonymous_access, acl_anonymous_actions)
    assert _bucket_acl_exposure(neo4j_session) == {
        "policy-public-bucket": (False, []),
        "acl-public-bucket": (True, _ACL_READ_ACTIONS),
        "policy-and-acl-public-bucket": (True, _ACL_READ_ACTIONS),
        "private-bucket": (False, []),
    }
    # Assert - one bucket per row of the truth table
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC
    # Assert - the combined actions list the policy actions first, then the ACL
    # actions, in the same order on each sync
    record = neo4j_session.run(
        """
        MATCH (b:AWSS3Bucket {name: 'policy-and-acl-public-bucket'})
        RETURN b.anonymous_actions AS actions
        """,
    ).single()
    assert record["actions"] == [
        "s3:GetObject",
        "s3:ListBucket",
        "s3:ListBucketVersions",
        "s3:ListBucketMultipartUploads",
    ]


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_bucket_acl_never_read_stays_null(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    A bucket whose ACL was never read has a null ACL result. A public policy still
    makes the combined result true, and a private policy leaves it null.
    """
    # Arrange
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    details = tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS

    # Act - the first sync of these buckets, where every ACL fetch fails
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_acl(details, {name: FETCH_FAILED for name, *_ in details}),
        TEST_UPDATE_TAG,
    )

    # Assert
    assert _bucket_acl_exposure(neo4j_session) == {
        "policy-public-bucket": (None, None),
        "acl-public-bucket": (None, None),
        "policy-and-acl-public-bucket": (None, None),
        "private-bucket": (None, None),
    }
    assert _bucket_exposure(neo4j_session) == {
        "policy-public-bucket": (True, ["s3:GetObject"], True, ["s3:GetObject"], True),
        "acl-public-bucket": (False, [], None, None, None),
        "policy-and-acl-public-bucket": (
            True,
            ["s3:GetObject"],
            True,
            ["s3:GetObject"],
            True,
        ),
        "private-bucket": (False, [], None, None, None),
    }

    # Act - the next sync reads every ACL
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        details,
        TEST_UPDATE_TAG + 1,
    )

    # Assert
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_removed_public_policy_clears_anonymous_access(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    When a public bucket policy is removed, the combined result drops the policy part.
    """
    # Arrange - a first sync where two buckets have a public policy
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    details = tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        details,
        TEST_UPDATE_TAG,
    )
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC

    # Act - a later sync where both buckets have no policy
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_policy(
            details,
            {"policy-public-bucket": None, "policy-and-acl-public-bucket": None},
        ),
        TEST_UPDATE_TAG + 1,
    )

    # Assert - the policy part is gone, and the ACL part stays
    assert _bucket_exposure(neo4j_session) == {
        **_EXPOSURE_AFTER_FULL_SYNC,
        "policy-public-bucket": (False, [], False, [], False),
        "policy-and-acl-public-bucket": (False, [], True, _ACL_READ_ACTIONS, True),
    }


@patch.object(cartography.intel.aws.s3, "_sync_s3_notifications")
@patch.object(cartography.intel.aws.s3, "get_s3_bucket_details")
@patch.object(
    cartography.intel.aws.s3,
    "get_s3_bucket_list",
    return_value=tests.data.aws.s3.EXPOSURE_BUCKETS,
)
def test_sync_s3_keeps_acl_result_when_acl_fetch_fails(
    mock_get_bucket_list,
    mock_get_bucket_details,
    mock_sync_notifications,
    neo4j_session,
):
    """
    A failed ACL fetch keeps the last ACL nodes of that bucket, so a bucket that is
    public through its ACL stays public until a successful read shows otherwise,
    and turns private in the sync of that read.
    """
    # Arrange - a first sync reads every ACL, and one bucket is public by ACL only
    neo4j_session.run("MATCH (n:AWSS3Bucket) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3Acl) DETACH DELETE n")
    neo4j_session.run("MATCH (n:AWSS3PolicyStatement) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    details = tests.data.aws.s3.EXPOSURE_BUCKET_DETAILS
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        details,
        TEST_UPDATE_TAG,
    )
    acl_failed = _with_acl(details, {"acl-public-bucket": FETCH_FAILED})

    # Act - two syncs in a row where the ACL fetch of that bucket fails. The
    # second sync shows whether the first one's cleanup kept the ACL nodes.
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        acl_failed,
        TEST_UPDATE_TAG + 1,
    )
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        acl_failed,
        TEST_UPDATE_TAG + 2,
    )

    # Assert - the bucket is still public through its last ACL, and its ACL node
    # and relationships carry the update tag of this sync. The ACL node ID does not
    # include the bucket name, so both buckets share one public-read ACL node.
    assert _bucket_exposure(neo4j_session) == _EXPOSURE_AFTER_FULL_SYNC
    tag = TEST_UPDATE_TAG + 2
    assert _public_acl_grants(neo4j_session) == {
        ("acl-public-bucket", "READ", tag, (tag, tag)),
        ("policy-and-acl-public-bucket", "READ", tag, (tag, tag)),
    }

    # Act - the next sync reads the ACL, and the bucket is now private
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_acl(details, {"acl-public-bucket": tests.data.aws.s3.PRIVATE_ACL}),
        TEST_UPDATE_TAG + 3,
    )

    # Assert - the old public grant no longer applies to the bucket. The other
    # bucket still has the same grant, so the shared ACL node carries the update tag
    # of this sync. The analysis reads only the ACL relationships of this sync, so
    # the bucket is private in the same sync that read its private ACL.
    tag = TEST_UPDATE_TAG + 3
    assert _public_acl_grants(neo4j_session) == {
        ("policy-and-acl-public-bucket", "READ", tag, (tag, tag)),
    }
    private_acl_result = {
        **_EXPOSURE_AFTER_FULL_SYNC,
        "acl-public-bucket": (False, [], False, [], False),
    }
    assert _bucket_exposure(neo4j_session) == private_acl_result
    assert _bucket_acl_exposure(neo4j_session)["acl-public-bucket"] == (False, [])

    # Act - the next sync reads the same private ACL
    _sync_exposure_buckets(
        neo4j_session,
        mock_get_bucket_details,
        _with_acl(details, {"acl-public-bucket": tests.data.aws.s3.PRIVATE_ACL}),
        TEST_UPDATE_TAG + 4,
    )

    # Assert - the bucket stays private
    assert _bucket_exposure(neo4j_session) == private_acl_result
