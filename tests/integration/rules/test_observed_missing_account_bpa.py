from unittest.mock import MagicMock

from botocore.exceptions import ClientError

from cartography.intel.aws import s3accountpublicaccessblock
from cartography.rules.data.rules.s3_bucket_audit_and_resilience import (
    aws_s3_account_public_access_block,
)


def test_observed_missing_account_bpa(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        CREATE (:AWSAccount {id:'observed'}), (:AWSAccount {id:'denied'})
    """
    ).consume()

    # Act and assert
    session = MagicMock()
    client = session.client.return_value
    fact = aws_s3_account_public_access_block.facts[0]
    for account, tag, error in (
        ("observed", 1, "NoSuchPublicAccessBlockConfiguration"),
        ("observed", 2, "AccessDenied"),
        ("denied", 2, "AccessDenied"),
    ):
        client.get_public_access_block.side_effect = ClientError(
            {"Error": {"Code": error, "Message": error}}, "GetPublicAccessBlock"
        )
        s3accountpublicaccessblock.sync(
            neo4j_session,
            session,
            ["us-east-1", "us-west-2"],
            account,
            tag,
            {"AWS_ID": account, "UPDATE_TAG": tag},
        )
        assert [r["account_id"] for r in neo4j_session.run(fact.cypher_query)] == [
            "observed"
        ]
