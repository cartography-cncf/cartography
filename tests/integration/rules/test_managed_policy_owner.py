from cartography.rules.data.rules.aws_iam_mfa_and_account_posture import (
    aws_iam_securityaudit_role_exists,
)
from cartography.rules.data.rules.aws_iam_mfa_and_account_posture import (
    aws_iam_support_role_exists,
)


def test_managed_policy_owner(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['aws','123456789012'] AS owner
        UNWIND ['SecurityAudit','AWSSupportAccess'] AS name
        MERGE (a:AWSAccount {id:owner,inscope:true})
        CREATE (a)-[:RESOURCE]->(:AWSRole)-[:POLICY]->(:AWSManagedPolicy {name:name,arn:'arn:aws-us-gov:iam::'+owner+':policy/'+name})
    """
    ).consume()

    # Act and assert
    for rule in (aws_iam_securityaudit_role_exists, aws_iam_support_role_exists):
        for query in (rule.facts[0].cypher_query, rule.facts[0].cypher_visual_query):
            assert [r["account_id"] for r in neo4j_session.run(query)] == [
                "123456789012"
            ]
