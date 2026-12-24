from cartography.rules.data.rules.elbv2_listener_tls_policy import (
    aws_elbv2_listener_secure_ssl_policy,
)


def test_listener_tls_minimum(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['1-0','1-1','1-2','1-3'] AS version
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(:AWSELBV2Listener {id:version, protocol:'HTTPS', ssl_policy:'ELBSecurityPolicy-TLS13-' + version + '-2021-06'})
    """
    ).consume()

    # Act and assert
    fact = aws_elbv2_listener_secure_ssl_policy.facts[0]
    assert {row["listener_id"] for row in neo4j_session.run(fact.cypher_query)} == {
        "1-0",
        "1-1",
    }
    assert {
        row["p"].end_node["id"] for row in neo4j_session.run(fact.cypher_visual_query)
    } == {"1-0", "1-1"}
