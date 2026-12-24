from cartography.rules.data.rules.aws_iam_credential_hygiene import (
    aws_iam_user_console_access_unused,
)


def test_historical_console_access(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        CREATE (a:AWSAccount {id:'account'}),
        (a)-[:RESOURCE]->(:AWSUser {arn:'old',passwordlastused_dt:datetime()-duration('P90D')}),
        (a)-[:RESOURCE]->(:AWSUser {arn:'recent',passwordlastused_dt:datetime()}),
        (a)-[:RESOURCE]->(:AWSUser {arn:'unknown'})
    """
    ).consume()

    # Act and assert
    fact = aws_iam_user_console_access_unused.facts[0]
    assert [r["user_arn"] for r in neo4j_session.run(fact.cypher_query)] == ["old"]
    assert neo4j_session.run(fact.cypher_count_query).single()["count"] == 2
