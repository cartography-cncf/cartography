from datetime import datetime
from datetime import timezone
from unittest import mock

import boto3
import pytest
from botocore.stub import Stubber

from cartography.intel.aws import backup
from cartography.intel.aws.resources import RESOURCE_FUNCTIONS
from tests.data.aws.backup import GET_BACKUP_PLAN
from tests.data.aws.backup import LIST_BACKUP_PLANS
from tests.data.aws.backup import LIST_BACKUP_SELECTIONS
from tests.data.aws.backup import PLAN_ARN
from tests.data.aws.backup import PLAN_ID
from tests.data.aws.backup import SELECTION_ID
from tests.data.aws.backup import VAULT_ARN


def test_backup_syncs_after_the_resources_it_links_to():
    # Arrange
    order = list(RESOURCE_FUNCTIONS)

    # Act
    backup_position = order.index("backup")

    # Assert
    for dependency in (
        "iam",
        "kms",
        "ec2:instance",
        "ec2:volumes",
        "rds",
        "dynamodb",
        "efs",
        "s3",
    ):
        assert order.index(dependency) < backup_position


def test_transform_backup_plans_resolves_target_vaults_by_name():
    # Arrange
    vault_arns_by_name = {"primary-vault": VAULT_ARN}

    # Act
    plans = backup.transform_backup_plans(
        LIST_BACKUP_PLANS,
        GET_BACKUP_PLAN,
        vault_arns_by_name,
    )

    # Assert
    assert len(plans) == 1
    assert plans[0]["BackupPlanArn"] == PLAN_ARN
    assert plans[0]["rule_count"] == 1
    assert plans[0]["target_vault_names"] == ["primary-vault"]
    assert plans[0]["target_vault_arns"] == [VAULT_ARN]


def test_transform_backup_plans_keeps_an_unknown_vault_name_without_an_arn():
    # Arrange: the rule targets a vault that the region listing does not return.

    # Act
    plans = backup.transform_backup_plans(LIST_BACKUP_PLANS, GET_BACKUP_PLAN, {})

    # Assert
    assert plans[0]["target_vault_names"] == ["primary-vault"]
    assert plans[0]["target_vault_arns"] == []


def test_transform_backup_plans_drops_a_plan_deleted_during_the_sync():
    # Act
    plans = backup.transform_backup_plans(LIST_BACKUP_PLANS, {}, {})

    # Assert
    assert plans == []


def test_transform_backup_plans_drops_a_plan_returned_with_a_deletion_date():
    # Arrange
    deleted_detail = {
        PLAN_ID: {
            **GET_BACKUP_PLAN[PLAN_ID],
            "DeletionDate": datetime(2025, 1, 1, tzinfo=timezone.utc),
        },
    }

    # Act
    plans = backup.transform_backup_plans(LIST_BACKUP_PLANS, deleted_detail, {})

    # Assert
    assert plans == []


def test_transform_backup_selections_builds_a_plan_scoped_id():
    # Arrange
    plans = backup.transform_backup_plans(LIST_BACKUP_PLANS, GET_BACKUP_PLAN, {})

    # Act
    selections = backup.transform_backup_selections(plans, LIST_BACKUP_SELECTIONS)

    # Assert
    assert [s["id"] for s in selections] == [
        f"{PLAN_ARN}/selection/{SELECTION_ID}",
    ]
    assert selections[0]["BackupPlanId"] == PLAN_ID
    assert selections[0]["BackupPlanArn"] == PLAN_ARN


def _stubbed_backup_client():
    session = boto3.session.Session(
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
        region_name="us-east-1",
    )
    client = session.client("backup", region_name="us-east-1")
    return client, Stubber(client)


@pytest.mark.parametrize("error_code", ["AccessDenied", "AccessDeniedException"])
def test_get_backup_plan_details_skips_a_denied_plan(error_code):
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_client_error(
        "get_backup_plan",
        service_error_code=error_code,
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        details, complete = backup.get_backup_plan_details(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert: the plan is skipped and the read is reported as incomplete.
    assert details == {}
    assert complete is False
    stubber.assert_no_pending_responses()


def test_get_backup_selections_skips_a_denied_plan():
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_client_error(
        "list_backup_selections",
        service_error_code="AccessDeniedException",
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        selections, complete = backup.get_backup_selections(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert: the plan is skipped and the read is reported as incomplete.
    assert selections == {}
    assert complete is False
    stubber.assert_no_pending_responses()


def test_get_backup_plan_details_raises_an_unexpected_error():
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_client_error(
        "get_backup_plan",
        service_error_code="InvalidParameterValueException",
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act / Assert
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        with pytest.raises(client.exceptions.InvalidParameterValueException):
            backup.get_backup_plan_details(
                mock.MagicMock(),
                "us-east-1",
                [PLAN_ID],
            )


def test_get_backup_plan_details_skips_a_plan_that_is_not_found():
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_client_error(
        "get_backup_plan",
        service_error_code="ResourceNotFoundException",
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        details, complete = backup.get_backup_plan_details(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert: a plan that no longer exists counts as read.
    assert details == {}
    assert complete is True
    stubber.assert_no_pending_responses()


def test_get_backup_selections_skips_a_plan_that_is_not_found():
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_client_error(
        "list_backup_selections",
        service_error_code="ResourceNotFoundException",
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        selections, complete = backup.get_backup_selections(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert: a plan that no longer exists counts as read.
    assert selections == {}
    assert complete is True
    stubber.assert_no_pending_responses()


def test_get_backup_selections_reports_an_empty_list_as_complete():
    # Arrange
    client, stubber = _stubbed_backup_client()
    stubber.add_response(
        "list_backup_selections",
        {"BackupSelectionsList": []},
        expected_params={"BackupPlanId": PLAN_ID},
    )

    # Act
    with stubber, mock.patch.object(backup, "_backup_client", return_value=client):
        selections, complete = backup.get_backup_selections(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert: an empty successful listing stays deletable by cleanup.
    assert selections == {PLAN_ID: []}
    assert complete is True
    stubber.assert_no_pending_responses()


def _run_sync_with_read_results(plans_complete, selections_complete):
    with (
        mock.patch.object(backup, "get_backup_vaults", return_value=[]),
        mock.patch.object(backup, "get_backup_plans", return_value=LIST_BACKUP_PLANS),
        mock.patch.object(
            backup,
            "get_backup_plan_details",
            return_value=(GET_BACKUP_PLAN, plans_complete),
        ),
        mock.patch.object(
            backup,
            "get_backup_selections",
            return_value=(LIST_BACKUP_SELECTIONS, selections_complete),
        ),
        mock.patch.object(backup, "get_protected_resources", return_value=[]),
        mock.patch.object(backup, "load_backup_data"),
        mock.patch.object(backup, "merge_module_sync_metadata"),
        mock.patch.object(backup, "cleanup") as cleanup,
    ):
        backup.sync(
            mock.MagicMock(),
            mock.MagicMock(),
            ["us-east-1"],
            "000000000000",
            1,
            {"UPDATE_TAG": 1, "AWS_ID": "000000000000"},
        )
    return cleanup.call_args.kwargs


@pytest.mark.parametrize(
    ("plans_complete", "selections_complete", "expected"),
    [
        (True, True, {"plans_cleanup_safe": True, "selections_cleanup_safe": True}),
        (True, False, {"plans_cleanup_safe": True, "selections_cleanup_safe": False}),
        # An unreadable plan isn't loaded, so neither are its selections.
        (False, True, {"plans_cleanup_safe": False, "selections_cleanup_safe": False}),
    ],
)
def test_sync_skips_cleanup_for_unreadable_plans_and_selections(
    plans_complete,
    selections_complete,
    expected,
):
    # Act
    cleanup_kwargs = _run_sync_with_read_results(plans_complete, selections_complete)

    # Assert
    assert cleanup_kwargs == expected
