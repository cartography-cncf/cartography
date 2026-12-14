from cartography.rules.data.rules.ec2_network_exposure import (
    aws_ec2_networkacl_ingress_any_port,
)


def test_ec2_acl_port_protocols(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['1','-1','6','17'] AS proto
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(:AWSEC2NetworkAcl {network_acl_id:proto})<-[:MEMBER_OF_NACL]-(:AWSEC2NetworkAclRule {egress:false,ruleaction:'allow',protocol:proto,cidrblock:'0.0.0.0/0'})
    """
    ).consume()

    # Act and assert
    fact = aws_ec2_networkacl_ingress_any_port.facts[0]
    assert {r["network_acl_id"] for r in neo4j_session.run(fact.cypher_query)} == {
        "-1",
        "6",
        "17",
    }
