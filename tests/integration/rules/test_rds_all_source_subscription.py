from cartography.rules.data.rules.security_monitoring_gaps import (
    aws_rds_cluster_critical_event_subscription,
)
from cartography.rules.data.rules.security_monitoring_gaps import (
    aws_rds_instance_critical_event_subscription,
)
from cartography.rules.data.rules.security_monitoring_gaps import (
    aws_rds_instance_event_subscription_parameter_groups,
)
from cartography.rules.data.rules.security_monitoring_gaps import (
    aws_rds_instance_event_subscription_security_groups,
)


def test_rds_all_source_subscription(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        CREATE (:AWSAccount {inscope:true,id:'all'})-[:RESOURCE]->(:AWSRDSEventSubscription {enabled:true,status:'active'}),
        (:AWSAccount {inscope:true,id:'other'})-[:RESOURCE]->(:AWSRDSEventSubscription {enabled:true,status:'active',source_type:'db-snapshot'})
    """
    ).consume()

    # Act and assert
    for rule in (
        aws_rds_cluster_critical_event_subscription,
        aws_rds_instance_critical_event_subscription,
        aws_rds_instance_event_subscription_parameter_groups,
        aws_rds_instance_event_subscription_security_groups,
    ):
        assert [
            row["account_id"] for row in neo4j_session.run(rule.facts[0].cypher_query)
        ] == ["other"]
