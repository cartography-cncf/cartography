from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws.iam
import cartography.intel.aws.permission_relationships
import cartography.intel.aws.s3
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789

# Test data: a simple IAM role with a policy that allows S3 read access
SIMPLE_ROLE_DATA = {
    "Roles": [
        {
            "Path": "/",
            "RoleName": "TestReadRole",
            "RoleId": "AROABC123DEFGHIJKLMN",
            "Arn": "arn:aws:iam::000000000000:role/TestReadRole",
            "CreateDate": "2023-01-01T00:00:00+00:00",
            "AssumeRolePolicyDocument": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {"AWS": "arn:aws:iam::000000000000:root"},
                        "Action": "sts:AssumeRole",
                    }
                ],
            },
        }
    ]
}

# Mock policy data that grants S3 read access
ROLE_POLICY_DATA = {
    "arn:aws:iam::000000000000:role/TestReadRole": {
        "S3ReadPolicy": [
            {
                "Effect": "Allow",
                "Action": ["s3:GetObject"],
                "Resource": ["arn:aws:s3:::test-bucket*"],
            }
        ]
    }
}

SSM_ROLE_POLICY_DATA = {
    "arn:aws:iam::000000000000:role/TestReadRole": {
        "SSMSessionPolicy": [
            {
                "Effect": "Allow",
                "Action": ["ssm:StartSession"],
                "Resource": ["*"],
            }
        ]
    }
}

PASSROLE_POLICY_DATA = {
    "arn:aws:iam::000000000000:role/TestReadRole": {
        "PassRolePolicy": [
            {
                "Effect": "Allow",
                "Action": ["iam:PassRole"],
                "Resource": ["arn:aws:iam::000000000000:role/PassableRole"],
            }
        ]
    }
}


def test_permission_relationships_with_iam_integration(neo4j_session):
    """
    Integration test that reproduces issue #1918.
    """
    # Arrange
    # Step 1: Create AWS account
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Step 2: Create S3 bucket resource (out of band to be quick and dirty)
    neo4j_session.run(
        """
        MATCH (aws:AWSAccount{id: $AccountId})
        MERGE (s3:AWSS3Bucket{arn: 'arn:aws:s3:::test-bucket'})<-[:RESOURCE]-(aws)
        SET s3.lastupdated = $UpdateTag
        """,
        AccountId=TEST_ACCOUNT_ID,
        UpdateTag=TEST_UPDATE_TAG,
    )

    # Step 3: Create IAM roles and policies using sync_roles
    with (
        patch(
            "cartography.intel.aws.iam.get_role_list_data",
            return_value=SIMPLE_ROLE_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_policy_data",
            return_value=ROLE_POLICY_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_managed_policy_data", return_value={}
        ),
    ):
        # Call sync_roles to create the complete IAM structure
        common_job_parameters = {"AWS_ID": TEST_ACCOUNT_ID}
        cartography.intel.aws.iam.sync_roles(
            neo4j_session,
            MagicMock(),
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            common_job_parameters,
        )

    # Act:
    # Call get_policies_for_principal which should trigger the bug
    # This function calls parse_statement_node and should crash with AttributeError
    # if the bug exists, or work correctly if the bug is fixed
    policies = cartography.intel.aws.iam.get_policies_for_principal(
        neo4j_session, "arn:aws:iam::000000000000:role/TestReadRole"
    )
    assert policies

    # If we reach here, the bug is fixed - now test the full permission relationships flow
    cartography.intel.aws.permission_relationships.sync(
        neo4j_session,
        None,  # boto3_session not needed for this test
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {
            "permission_relationships_file": "cartography/data/permission_relationships.yaml",
        },
    )

    # Assert: Verify the relationship was created correctly
    actual_rels = check_rels(
        neo4j_session,
        "AWSRole",
        "arn",
        "AWSS3Bucket",
        "arn",
        "CAN_READ",
    )

    expected_rels = {
        ("arn:aws:iam::000000000000:role/TestReadRole", "arn:aws:s3:::test-bucket")
    }

    assert (
        actual_rels == expected_rels
    ), f"Expected CAN_READ relationship not found. Got: {actual_rels}"


def test_permission_relationships_can_passrole(neo4j_session):
    """
    A principal with iam:PassRole on a target AWSRole should get a
    (:AWSPrincipal)-[:CAN_PASS_ROLE]->(:AWSRole) edge via the declarative
    resolver. This is the prerequisite for PassRole-based privesc detections
    (e.g. Karpenter workload identity abuse).
    """
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Seed the target role out-of-band (sync_roles only creates TestReadRole).
    neo4j_session.run(
        """
        MATCH (aws:AWSAccount{id: $AccountId})
        MERGE (r:AWSRole:AWSPrincipal{
            arn: 'arn:aws:iam::000000000000:role/PassableRole'
        })<-[:RESOURCE]-(aws)
        SET r.roleid = 'AROAPASSABLEROLEID0',
            r.name = 'PassableRole',
            r.lastupdated = $UpdateTag
        """,
        AccountId=TEST_ACCOUNT_ID,
        UpdateTag=TEST_UPDATE_TAG,
    )

    with (
        patch(
            "cartography.intel.aws.iam.get_role_list_data",
            return_value=SIMPLE_ROLE_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_policy_data",
            return_value=PASSROLE_POLICY_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_managed_policy_data", return_value={}
        ),
    ):
        common_job_parameters = {"AWS_ID": TEST_ACCOUNT_ID}
        cartography.intel.aws.iam.sync_roles(
            neo4j_session,
            MagicMock(),
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            common_job_parameters,
        )

    cartography.intel.aws.permission_relationships.sync(
        neo4j_session,
        None,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {
            "permission_relationships_file": "cartography/data/permission_relationships.yaml",
        },
    )

    actual_rels = check_rels(
        neo4j_session,
        "AWSRole",
        "arn",
        "AWSRole",
        "arn",
        "CAN_PASS_ROLE",
    )

    expected_rels = {
        (
            "arn:aws:iam::000000000000:role/TestReadRole",
            "arn:aws:iam::000000000000:role/PassableRole",
        )
    }

    assert (
        actual_rels == expected_rels
    ), f"Expected CAN_PASS_ROLE relationship not found. Got: {actual_rels}"


def test_permission_relationships_ssm_precondition(neo4j_session):
    """
    A principal with ssm:StartSession should only get a CAN_START_SESSION edge to an
    EC2 instance that is actually managed by SSM (i.e. has a HAS_INFORMATION edge to an
    AWSSSMInstanceInformation node). See issue #1643.
    """
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Two instances with ARNs: one SSM-managed, one not.
    neo4j_session.run(
        """
        MATCH (aws:AWSAccount{id: $AccountId})
        MERGE (managed:AWSEC2Instance{id: 'i-managed'})<-[:RESOURCE]-(aws)
        SET managed.arn = 'arn:aws:ec2:us-east-1:000000000000:instance/i-managed',
            managed.lastupdated = $UpdateTag
        MERGE (ssm:AWSSSMInstanceInformation{id: 'i-managed'})
        MERGE (managed)-[:HAS_INFORMATION]->(ssm)
        MERGE (unmanaged:AWSEC2Instance{id: 'i-unmanaged'})<-[:RESOURCE]-(aws)
        SET unmanaged.arn = 'arn:aws:ec2:us-east-1:000000000000:instance/i-unmanaged',
            unmanaged.lastupdated = $UpdateTag
        """,
        AccountId=TEST_ACCOUNT_ID,
        UpdateTag=TEST_UPDATE_TAG,
    )

    with (
        patch(
            "cartography.intel.aws.iam.get_role_list_data",
            return_value=SIMPLE_ROLE_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_policy_data",
            return_value=SSM_ROLE_POLICY_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_managed_policy_data", return_value={}
        ),
        patch(
            "cartography.intel.aws.permission_relationships.parse_permission_relationships_file",
            return_value=[
                {
                    "target_label": "AWSEC2Instance",
                    "permissions": ["ssm:StartSession"],
                    "relationship_name": "CAN_START_SESSION",
                    "target_precondition": {
                        "related_label": "AWSSSMInstanceInformation",
                        "relationship": "HAS_INFORMATION",
                        "direction": "outgoing",
                    },
                },
            ],
        ),
    ):
        common_job_parameters = {"AWS_ID": TEST_ACCOUNT_ID}
        cartography.intel.aws.iam.sync_roles(
            neo4j_session,
            MagicMock(),
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            common_job_parameters,
        )

        cartography.intel.aws.permission_relationships.sync(
            neo4j_session,
            None,
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            {
                "permission_relationships_file": "dummy-path.yaml",
            },
        )

    actual_rels = check_rels(
        neo4j_session,
        "AWSRole",
        "arn",
        "AWSEC2Instance",
        "id",
        "CAN_START_SESSION",
    )

    # Only the SSM-managed instance should get the edge.
    assert actual_rels == {
        ("arn:aws:iam::000000000000:role/TestReadRole", "i-managed"),
    }

    # Clean up the ARN'd instances so we don't pollute other tests in this module
    # (the neo4j_session fixture only wipes the DB at module teardown).
    neo4j_session.run(
        """
        MATCH (e:AWSEC2Instance) WHERE e.id IN ['i-managed', 'i-unmanaged'] DETACH DELETE e
        """,
    )
    neo4j_session.run(
        """
        MATCH (s:AWSSSMInstanceInformation{id: 'i-managed'}) DETACH DELETE s
        """,
    )


def test_permission_relationships_skips_resources_without_arn(neo4j_session):
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    neo4j_session.run(
        """
        MATCH (aws:AWSAccount{id: $AccountId})
        MERGE (ec2:AWSEC2Instance{id: 'i-1234567890abcdef0'})<-[:RESOURCE]-(aws)
        SET ec2.lastupdated = $UpdateTag
        """,
        AccountId=TEST_ACCOUNT_ID,
        UpdateTag=TEST_UPDATE_TAG,
    )

    with (
        patch(
            "cartography.intel.aws.iam.get_role_list_data",
            return_value=SIMPLE_ROLE_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_policy_data",
            return_value=SSM_ROLE_POLICY_DATA,
        ),
        patch(
            "cartography.intel.aws.iam.get_role_managed_policy_data", return_value={}
        ),
        patch(
            "cartography.intel.aws.permission_relationships.parse_permission_relationships_file",
            return_value=[
                {
                    "target_label": "AWSEC2Instance",
                    "permissions": ["ssm:StartSession"],
                    "relationship_name": "SSM_FULL_ACCESS",
                },
            ],
        ),
    ):
        common_job_parameters = {"AWS_ID": TEST_ACCOUNT_ID}
        cartography.intel.aws.iam.sync_roles(
            neo4j_session,
            MagicMock(),
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            common_job_parameters,
        )

        cartography.intel.aws.permission_relationships.sync(
            neo4j_session,
            None,
            [TEST_REGION],
            TEST_ACCOUNT_ID,
            TEST_UPDATE_TAG,
            {
                "permission_relationships_file": "dummy-path.yaml",
            },
        )

    actual_rels = check_rels(
        neo4j_session,
        "AWSRole",
        "arn",
        "AWSEC2Instance",
        "id",
        "SSM_FULL_ACCESS",
    )

    assert actual_rels == set()


def test_deny_with_notresource_limits_role_to_the_listed_bucket(neo4j_session):
    # The Deny statement has NotResource and no Resource, so it is stored without
    # a resource property. This checks that it survives the IAM sync and the read
    # back from the graph. Its own account keeps roles and buckets from other
    # tests out of the evaluation.
    account_id = "000000038702"
    role_arn = f"arn:aws:iam::{account_id}:role/OnlyOneBucket"
    create_test_account(neo4j_session, account_id, TEST_UPDATE_TAG)
    cartography.intel.aws.s3.load_s3_buckets(
        neo4j_session,
        {
            "Buckets": [
                {"Name": name, "Region": TEST_REGION, "CreationDate": "2023-01-01"}
                for name in ("only-bucket", "other-bucket")
            ],
        },
        account_id,
        TEST_UPDATE_TAG,
    )
    with (
        patch(
            "cartography.intel.aws.iam.get_role_list_data",
            return_value={
                "Roles": [
                    {
                        "Path": "/",
                        "RoleName": "OnlyOneBucket",
                        "RoleId": "AROAONLYONEBUCKET000",
                        "Arn": role_arn,
                        "CreateDate": "2023-01-01T00:00:00+00:00",
                        "AssumeRolePolicyDocument": {
                            "Version": "2012-10-17",
                            "Statement": [],
                        },
                    },
                ],
            },
        ),
        patch(
            "cartography.intel.aws.iam.get_role_policy_data",
            return_value={
                role_arn: {
                    "OnlyOneBucket": [
                        {"Effect": "Allow", "Action": "s3:*", "Resource": "*"},
                        {
                            "Effect": "Deny",
                            "Action": "s3:*",
                            "NotResource": [
                                "arn:aws:s3:::only-bucket",
                                "arn:aws:s3:::only-bucket/*",
                            ],
                        },
                    ],
                },
            },
        ),
        patch(
            "cartography.intel.aws.iam.get_role_managed_policy_data", return_value={}
        ),
    ):
        cartography.intel.aws.iam.sync_roles(
            neo4j_session,
            MagicMock(),
            account_id,
            TEST_UPDATE_TAG,
            {"AWS_ID": account_id},
        )

    cartography.intel.aws.permission_relationships.sync(
        neo4j_session,
        None,
        [TEST_REGION],
        account_id,
        TEST_UPDATE_TAG,
        {
            "permission_relationships_file": "cartography/data/permission_relationships.yaml",
        },
    )

    for rel_name in ("CAN_READ", "CAN_WRITE"):
        assert {
            bucket
            for role, bucket in check_rels(
                neo4j_session, "AWSRole", "arn", "AWSS3Bucket", "arn", rel_name
            )
            if role == role_arn
        } == {"arn:aws:s3:::only-bucket"}, rel_name
