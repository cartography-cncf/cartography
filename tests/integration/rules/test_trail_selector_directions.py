from cartography.intel.aws import cloudtrail
from cartography.rules.data.rules.cloudtrail_event_coverage import (
    aws_cloudtrail_management_events_read_write,
)
from cartography.rules.data.rules.cloudtrail_event_coverage import (
    aws_cloudtrail_s3_data_events_read,
)
from cartography.rules.data.rules.cloudtrail_event_coverage import (
    aws_cloudtrail_s3_data_events_write,
)


def test_trail_selector_directions(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n").consume()
    neo4j_session.run(
        """
        UNWIND ['advanced','none','unknown'] AS id
        CREATE (a:AWSAccount {id:id,inscope:true})
        FOREACH (_ IN CASE WHEN id='unknown' THEN [1] ELSE [] END | CREATE (a)-[:RESOURCE]->(:AWSCloudTrailTrail))
    """
    ).consume()

    # Act and assert
    arn = "arn:aws:cloudtrail:us-east-1:advanced:trail/trail"
    trail = {
        "TrailARN": arn,
        "AdvancedEventSelectors": [
            {"FieldSelectors": [{"Field": "eventCategory", "Equals": ["Management"]}]},
            {
                "FieldSelectors": [
                    {"Field": "eventCategory", "Equals": ["Data"]},
                    {"Field": "resources.type", "Equals": ["AWS::S3::Object"]},
                    {"Field": "readOnly", "Equals": ["true"]},
                ]
            },
        ],
    }
    data = cloudtrail.transform_cloudtrail_trails([trail], "us-east-1")
    cloudtrail.load_cloudtrail_trails(neo4j_session, data, "us-east-1", "advanced", 1)
    for rule, missing in (
        (aws_cloudtrail_management_events_read_write, {"none"}),
        (aws_cloudtrail_s3_data_events_read, {"none"}),
        (aws_cloudtrail_s3_data_events_write, {"none", "advanced"}),
    ):
        fact = rule.facts[0]
        assert {
            r["account_id"] for r in neo4j_session.run(fact.cypher_query)
        } == missing
        assert {
            r["a"]["id"] for r in neo4j_session.run(fact.cypher_visual_query)
        } == missing
