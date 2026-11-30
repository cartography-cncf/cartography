from cartography.rules.data.rules.apigateway_authorization import (
    aws_apigateway_public_api_authorized,
)


def test_public_api_preflight(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['MOCK','HTTP_PROXY'] AS kind
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(api:AWSAPIGatewayRestAPI {id:kind,endpoint_type:'REGIONAL'})-[:RESOURCE]->(res:AWSAPIGatewayResource)
        CREATE (res)-[:HAS_METHOD]->(:AWSAPIGatewayMethod {id:kind,httpmethod:'OPTIONS',authorization_type:'NONE'}),
        (res)-[:HAS_INTEGRATION]->(:AWSAPIGatewayIntegration {id:kind,type:kind}),
        (res)-[:HAS_METHOD]->(:AWSAPIGatewayMethod {id:kind+'get',httpmethod:'GET',authorization_type:'AWS_IAM'})
    """
    ).consume()

    # Act and assert
    fact = aws_apigateway_public_api_authorized.facts[0]
    for query in (fact.cypher_query, fact.cypher_visual_query):
        assert [r["api_id"] for r in neo4j_session.run(query)] == ["HTTP_PROXY"]
