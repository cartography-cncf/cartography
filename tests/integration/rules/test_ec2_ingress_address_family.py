from cartography.rules.data.rules.ec2_compute_hygiene import (
    aws_ec2_instance_internal_ports_exposed,
)


def test_ec2_ingress_address_family(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND [['v6','::/0'],['wrong','0.0.0.0/0']] AS config
        MERGE (a:AWSAccount {id:'account'})
        CREATE (a)-[:RESOURCE]->(i:AWSEC2Instance {instanceid:config[0],state:'running',ipv6address:'2001:db8::1'})-[:MEMBER_OF_EC2_SECURITY_GROUP]->(sg:AWSEC2SecurityGroup),
        (sg)<-[:MEMBER_OF_EC2_SECURITY_GROUP]-(:AWSIpPermissionInbound {protocol:'tcp',fromport:3306,toport:3306})<-[:MEMBER_OF_IP_RULE]-(:AWSIpRange {range:config[1]})
    """
    ).consume()

    # Act and assert
    fact = aws_ec2_instance_internal_ports_exposed.facts[0]
    assert [
        (r["instance_id"], r["public_ip"]) for r in neo4j_session.run(fact.cypher_query)
    ] == [("v6", "2001:db8::1")]
