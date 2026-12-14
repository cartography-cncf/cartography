from unittest.mock import MagicMock

from botocore.exceptions import ClientError

from cartography.intel.aws import cloudwatch
from cartography.rules.data.rules.cloudwatch_log_metrics_filters import (
    aws_cloudwatch_metric_filter_cloudtrail_changes,
)


def test_cloudtrail_metric_filter_coverage(neo4j_session):
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    events = [
        "CreateTrail",
        "UpdateTrail",
        "DeleteTrail",
        "StartLogging",
        "StopLogging",
    ]
    for account in ("split", "partial", "unrelated", "denied"):
        arn = f"arn:aws:logs:us-east-1:{account}:log-group:trail"
        neo4j_session.run(
            "CREATE (:AWSAccount {id:$id,inscope:true})-[:RESOURCE]->(:AWSCloudTrailTrail {cloudwatch_logs_log_group_arn:$arn})",
            id=account,
            arn=arn,
        ).consume()
        session = MagicMock()
        client = session.client.return_value
        groups = [
            {"logGroupName": name, "logGroupArn": arn.removesuffix("trail") + name}
            for name in ("trail", "other")
        ]
        filters = [
            {
                "filterName": event,
                "logGroupName": "other" if account == "unrelated" else "trail",
                "filterPattern": f'{{ $.eventName = "{event}" }}',
                "metricTransformations": [
                    {
                        "metricName": event,
                        "metricNamespace": "Audit",
                        "metricValue": "1",
                    }
                ],
            }
            for event in (events[:1] if account == "partial" else events)
        ]
        pages = {
            "describe_log_groups": [{"logGroups": groups}],
            "describe_metric_filters": [{"metricFilters": filters}],
            "describe_alarms": [{"MetricAlarms": []}],
        }

        def paginator(operation):
            if account == "denied" and operation == "describe_metric_filters":
                raise ClientError(
                    {"Error": {"Code": "AccessDenied", "Message": "denied"}},
                    "DescribeMetricFilters",
                )
            return MagicMock(**{"paginate.return_value": pages[operation]})

        client.get_paginator.side_effect = paginator
        cloudwatch.sync(
            neo4j_session,
            session,
            ["us-east-1"],
            account,
            1,
            {"AWS_ID": account, "UPDATE_TAG": 1},
        )
    fact = aws_cloudwatch_metric_filter_cloudtrail_changes.facts[0]
    assert {r["account_id"] for r in neo4j_session.run(fact.cypher_query)} == {
        "partial",
        "unrelated",
    }
    assert {r["a"]["id"] for r in neo4j_session.run(fact.cypher_visual_query)} == {
        "partial",
        "unrelated",
    }
