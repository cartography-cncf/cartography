from cartography.models.aws.cloudwatch.filter_coverage import audit_event_matches


def test_metric_filter_evaluates_fields_and_boolean_operators():
    create = "cloudtrail_changes/CreateTrail"
    stop = "cloudtrail_changes/StopLogging"
    assert create in audit_event_matches('{ $.eventName = "CreateTrail" }')
    assert stop not in audit_event_matches('{ $.eventName = "CreateTrail" }')
    assert {create, stop} <= set(
        audit_event_matches(
            '{ ($.eventName = "CreateTrail") || ($.eventName = "StopLogging") }'
        )
    )
    assert create not in audit_event_matches('{ $.eventName != "CreateTrail" }')
    assert create not in audit_event_matches(
        '{ $.eventName = "CreateTrail" && $.sourceIPAddress = "127.0.0.1" }'
    )
    assert create not in audit_event_matches('{ $.example = "CreateTrail" }')
