from cartography.rules.data.rules.aws_iam_role_trust_and_usage import (
    aws_iam_role_bedrock_access_stale,
)
from cartography.rules.data.rules.aws_iam_role_trust_and_usage import (
    aws_iam_role_service_trust_source_account,
)


def test_iam_bedrock_history(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['old','new','unknown'] AS id
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(r:AWSRole {id:id,arn:id,last_accessed_service_namespace:'s3',last_authenticated:toString(datetime())}),
        (r)-[:POLICY]->(:AWSManagedPolicy)-[:STATEMENT]->(:AWSPolicyStatement {effect:'Allow',action:['bedrock:*']}),
        (r)-[t:TRUSTS_AWS_PRINCIPAL]->(:AWSServicePrincipal)
        SET r.bedrock_usage_checked=CASE WHEN id='unknown' THEN null ELSE true END,
        r.bedrock_last_authenticated=CASE WHEN id='old' THEN datetime()-duration('P70D') ELSE datetime() END,
        t.has_condition=true,t.condition_keys=CASE WHEN id='old' THEN ['AWS:sourceACCOUNT'] ELSE ['another:key'] END
    """
    ).consume()

    # Act and assert
    assert [
        r["role_id"]
        for r in neo4j_session.run(
            aws_iam_role_bedrock_access_stale.facts[0].cypher_query
        )
    ] == ["old"]
    assert {
        r["role_arn"]
        for r in neo4j_session.run(
            aws_iam_role_service_trust_source_account.facts[0].cypher_query
        )
    } == {"new", "unknown"}
