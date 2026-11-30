from cartography.rules.data.rules.cloudfront_tls_configuration import (
    aws_cloudfront_tls13_minimum,
)


def test_cloudfront_minimum_protocol(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND [['old','TLSv1.2_2025',true],['modern','TLSv1.3_2025',true],['disabled','TLSv1.2_2025',false]] AS dist
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(:AWSCloudFrontDistribution {distribution_id:dist[0],minimum_protocol_version:dist[1],enabled:dist[2]})
    """
    ).consume()

    # Act and assert
    fact = aws_cloudfront_tls13_minimum.facts[0]
    assert [r["distribution_id"] for r in neo4j_session.run(fact.cypher_query)] == [
        "old"
    ]
    assert neo4j_session.run(fact.cypher_count_query).single()["count"] == 2
