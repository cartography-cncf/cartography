from cartography.rules.data.rules.aws_iam_policy_grants import (
    aws_iam_policy_role_assumption_privilege_escalation,
)


def test_iam_deny_scope(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND [['unrelated','sts:AssumeRole','*',null],['scoped','iam:PassRole','arn:role:single',null],['condition','iam:PassRole','*','{}'],['denied','iam:*','*',null]] AS config
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(:AWSPrincipal)-[:POLICY]->(policy:AWSPolicy)
        CREATE (policy)-[:STATEMENT]->(:AWSPolicyStatement {id:config[0],effect:'Allow',action:['iam:PassRole'],resource:['*']})
        CREATE (policy)-[:STATEMENT]->(deny:AWSPolicyStatement {effect:'Deny',action:[config[1]],resource:[config[2]]})
        SET deny.condition=config[3], deny.id=config[0]+'-deny'
    """
    ).consume()

    # Act and assert
    fact = aws_iam_policy_role_assumption_privilege_escalation.facts[0]
    assert {r["statement_id"] for r in neo4j_session.run(fact.cypher_query)} == {
        "unrelated",
        "scoped",
        "condition",
    }

    for row in neo4j_session.run(fact.cypher_query):
        assert row["attached_deny_statement_ids"] == [row["statement_id"] + "-deny"]
