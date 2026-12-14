from unittest.mock import MagicMock

from cartography.intel.aws.sagemaker import model_packages
from cartography.rules.data.rules.sagemaker_domain_and_registry import (
    aws_sagemaker_model_registry_approved,
)


def test_versioned_model_approval(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['approved','empty'] AS name
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(:AWSSageMakerModelPackageGroup {arn:name,model_package_group_name:name,region:'us-east-1'})
    """
    ).consume()

    # Act and assert
    session = MagicMock()
    client = session.client.return_value
    pages = client.get_paginator.return_value
    pages.paginate.return_value = [
        {"ModelPackageSummaryList": [{"ModelPackageArn": "version"}]}
    ]
    client.describe_model_package.return_value = {
        "ModelPackageArn": "version",
        "ModelPackageGroupName": "approved",
        "ModelPackageVersion": 1,
        "ModelApprovalStatus": "Approved",
    }
    raw = model_packages.get_model_packages(session, "us-east-1")
    pages.paginate.assert_called_once_with(ModelPackageType="Both")
    model_packages.load_model_packages(
        neo4j_session,
        model_packages.transform_model_packages(raw, "us-east-1"),
        "us-east-1",
        "account",
        1,
    )
    assert [
        r["group_arn"]
        for r in neo4j_session.run(
            aws_sagemaker_model_registry_approved.facts[0].cypher_query
        )
    ] == ["empty"]
