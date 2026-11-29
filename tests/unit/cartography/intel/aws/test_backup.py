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
        details = backup.get_backup_plan_details(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert
    assert details == {}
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
        selections = backup.get_backup_selections(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert
    assert selections == {}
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
        details = backup.get_backup_plan_details(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert
    assert details == {}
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
        selections = backup.get_backup_selections(
            mock.MagicMock(),
            "us-east-1",
            [PLAN_ID],
        )

    # Assert
    assert selections == {}
    stubber.assert_no_pending_responses()
