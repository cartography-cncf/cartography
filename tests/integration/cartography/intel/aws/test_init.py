import inspect
from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from unittest import mock

import botocore.exceptions
import neo4j
from moto import mock_aws
from pytest import mark
from pytest import raises

import cartography.config
import cartography.intel.aws
import cartography.util
from cartography.intel.aws.resources import AIOBOTOCORE_RESOURCE_FUNCTIONS
from cartography.intel.aws.resources import RESOURCE_FUNCTIONS
from tests.integration.util import check_nodes

# These unit tests are a sanity check for start*() and sync*() functions.

TEST_ACCOUNTS = {
    "profile1": "000000000000",
    "profile2": "000000000001",
    "profile3": "000000000002",
}
TEST_REGIONS = ["us-east-1", "us-west-2"]
TEST_UPDATE_TAG = 123456789
GRAPH_JOB_PARAMETERS = {"UPDATE_TAG": TEST_UPDATE_TAG}
PUBLIC_SSM_JOB_PARAMETERS = {
    **GRAPH_JOB_PARAMETERS,
    "aws_ssm_public_parameter_prefix_allowlist": "/aws/service/bottlerocket/",
}

# https://stackoverflow.com/a/56687648 - Allows us to test the RESOURCE_FUNCTIONS table.
AWS_RESOURCE_FUNCTIONS_STUB: Dict[str, Callable] = {
    sync_name: mock.MagicMock()
    for sync_name in cartography.intel.aws.resources.RESOURCE_FUNCTIONS.keys()
}


@mock.patch.object(cartography.intel.aws.ssm_intel, "sync_public_parameters")
@mock.patch.object(cartography.intel.aws, "_autodiscover_account_regions")
@mock.patch.object(cartography.intel.aws, "_get_boto3_session_for_profile")
def test_sync_shared_public_ssm_parameters_unions_profile_regions(
    mock_get_session,
    mock_autodiscover_regions,
    mock_sync_public_parameters,
    neo4j_session,
):
    # Arrange
    first_session = mock.MagicMock(name="first_session")
    second_session = mock.MagicMock(name="second_session")
    mock_get_session.side_effect = [first_session, second_session]
    mock_autodiscover_regions.side_effect = [
        ["us-east-1", "us-west-2"],
        ["us-west-2", "eu-west-1"],
    ]
    common_job_parameters = PUBLIC_SSM_JOB_PARAMETERS.copy()

    # Act
    cartography.intel.aws._sync_shared_public_ssm_parameters(
        neo4j_session,
        mock.MagicMock(),
        {"first": "111111111111", "second": "222222222222"},
        ["ssm"],
        common_job_parameters,
        configured_regions=None,
        aws_best_effort_mode=False,
    )

    # Assert
    region_session_candidates = mock_sync_public_parameters.call_args.args[1]
    assert list(region_session_candidates) == [
        "us-east-1",
        "us-west-2",
        "eu-west-1",
    ]
    assert region_session_candidates["us-east-1"] == [first_session]
    assert region_session_candidates["us-west-2"] == [
        first_session,
        second_session,
    ]
    assert region_session_candidates["eu-west-1"] == [second_session]
    assert mock_sync_public_parameters.call_args.kwargs["cleanup_allowed"] is True


@mock.patch.object(cartography.intel.aws.ssm_intel, "sync_public_parameters")
@mock.patch.object(cartography.intel.aws, "_autodiscover_account_regions")
@mock.patch.object(cartography.intel.aws, "_get_boto3_session_for_profile")
def test_sync_shared_public_ssm_parameters_best_effort_skips_profile_setup_failure(
    mock_get_session,
    mock_autodiscover_regions,
    mock_sync_public_parameters,
    neo4j_session,
):
    # Arrange
    working_session = mock.MagicMock(name="working_session")
    mock_get_session.side_effect = [
        botocore.exceptions.ProfileNotFound(profile="broken"),
        working_session,
    ]
    mock_autodiscover_regions.return_value = ["us-west-2"]

    # Act
    cartography.intel.aws._sync_shared_public_ssm_parameters(
        neo4j_session,
        mock.MagicMock(),
        {"broken": "111111111111", "working": "222222222222"},
        ["ssm"],
        PUBLIC_SSM_JOB_PARAMETERS.copy(),
        configured_regions=None,
        aws_best_effort_mode=True,
    )

    # Assert
    assert mock_sync_public_parameters.call_args.args[1] == {
        "us-west-2": [working_session]
    }
    assert mock_sync_public_parameters.call_args.kwargs["cleanup_allowed"] is False


@mock.patch.object(cartography.intel.aws, "_get_boto3_session_for_profile")
def test_sync_shared_public_ssm_parameters_fails_loudly_on_profile_setup_error(
    mock_get_session,
    neo4j_session,
):
    # Arrange
    mock_get_session.side_effect = botocore.exceptions.ProfileNotFound(profile="broken")

    # Act and assert
    with raises(botocore.exceptions.ProfileNotFound):
        cartography.intel.aws._sync_shared_public_ssm_parameters(
            neo4j_session,
            mock.MagicMock(),
            {"broken": "111111111111"},
            ["ssm"],
            PUBLIC_SSM_JOB_PARAMETERS.copy(),
            configured_regions=None,
            aws_best_effort_mode=False,
        )


@mock.patch.object(
    cartography.intel.aws.ssm_intel,
    "sync_public_parameters",
    side_effect=RuntimeError("load failed"),
)
def test_sync_shared_public_ssm_parameters_does_not_mask_unexpected_errors(
    mock_sync_public_parameters,
    neo4j_session,
):
    # Act and assert
    with raises(RuntimeError, match="load failed"):
        cartography.intel.aws._sync_shared_public_ssm_parameters(
            neo4j_session,
            mock.MagicMock(),
            {"default": "111111111111"},
            ["ssm"],
            PUBLIC_SSM_JOB_PARAMETERS.copy(),
            configured_regions=["us-east-1"],
            aws_best_effort_mode=True,
        )

    mock_sync_public_parameters.assert_called_once()


@mock.patch.object(cartography.intel.aws.ssm_intel, "sync_public_parameters")
@mock.patch.object(cartography.intel.aws, "_autodiscover_account_regions")
@mock.patch.object(cartography.intel.aws, "_get_boto3_session_for_profile")
@mark.parametrize("allowlist", [None, "", ","])
def test_sync_shared_public_ssm_parameters_skips_aws_calls_when_disabled(
    mock_get_session,
    mock_autodiscover_regions,
    mock_sync_public_parameters,
    neo4j_session,
    allowlist,
):
    # Arrange
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "aws_ssm_public_parameter_prefix_allowlist": allowlist,
    }

    # Act
    cartography.intel.aws._sync_shared_public_ssm_parameters(
        neo4j_session,
        mock.MagicMock(),
        {"default": "111111111111"},
        ["ssm"],
        common_job_parameters,
        configured_regions=None,
        aws_best_effort_mode=False,
    )

    # Assert
    mock_get_session.assert_not_called()
    mock_autodiscover_regions.assert_not_called()
    mock_sync_public_parameters.assert_called_once_with(
        neo4j_session,
        {},
        TEST_UPDATE_TAG,
        common_job_parameters,
    )


def make_aws_sync_test_kwargs(
    neo4j_session: neo4j.Session,
    mock_boto3_session: mock.MagicMock,
) -> Dict[str, Any]:
    """
    Returns a dummy dict of kwargs to use for AWS sync functions.
    The keys of this dict are also used to ensure that parameter names for all sync functions are standardized; see
    `test_standardize_aws_sync_kwargs`.
    Note: aiobotocore_session is NOT included here because it's only used by the syncs in AIOBOTOCORE_RESOURCE_FUNCTIONS,
    which have a different signature from the standard AWS sync functions.
    """
    return {
        "neo4j_session": neo4j_session,
        "boto3_session": mock_boto3_session(),
        "current_aws_account_id": "1234",
        "update_tag": TEST_UPDATE_TAG,
        "regions": TEST_REGIONS,
        "common_job_parameters": GRAPH_JOB_PARAMETERS,
    }


@mock.patch.object(cartography.intel.aws.organizations, "sync", return_value=None)
@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_one,
    mock_boto3_session,
    mock_aiobotocore_session,
    mock_sync_orgs,
    neo4j_session,
):
    mock_boto3_session.return_value.region_name = "us-east-1"
    call_order = []
    mock_sync_organizations_for_accounts.side_effect = (
        lambda *args, **kwargs: call_order.append("organizations") or []
    )
    mock_sync_one.side_effect = lambda *args, **kwargs: call_order.append("account")

    cartography.intel.aws._sync_multiple_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_best_effort_mode=False,
        use_explicit_profile=True,
    )

    assert call_order == ["organizations", "account", "account", "account"]

    # Ensure we call _sync_one_account on all accounts in our list.
    mock_sync_one.assert_any_call(
        neo4j_session,
        mock_boto3_session(profile_name="profile1"),
        "000000000000",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        regions=None,
        aws_requested_syncs=[],
        aiobotocore_session_factory=mock.ANY,
    )
    mock_sync_one.assert_any_call(
        neo4j_session,
        mock_boto3_session(profile_name="profile2"),
        "000000000001",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        regions=None,
        aws_requested_syncs=[],
        aiobotocore_session_factory=mock.ANY,
    )
    mock_sync_one.assert_any_call(
        neo4j_session,
        mock_boto3_session(profile_name="profile3"),
        "000000000002",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        regions=None,
        aws_requested_syncs=[],
        aiobotocore_session_factory=mock.ANY,
    )
    assert [
        account_call.kwargs["aiobotocore_session_factory"].keywords
        for account_call in mock_sync_one.call_args_list
    ] == [
        {"profile": "profile1"},
        {"profile": "profile2"},
        {"profile": "profile3"},
    ]
    mock_aiobotocore_session.assert_not_called()

    # Ensure _sync_one_account is called once for each account and Organizations
    # discovery happens once before the per-account resource loop.
    assert mock_sync_one.call_count == len(TEST_ACCOUNTS.keys())
    mock_sync_organizations_for_accounts.assert_called_once_with(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        organization_account_ids=None,
        use_explicit_profile=True,
    )

    # This is a brittle test, but it is here to ensure that the mock_cleanup path is correct.
    assert mock_cleanup.call_count == 1


@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_uses_management_candidate_first(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    mock_boto3_session,
    neo4j_session,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "profile2",
            "000000000001",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "profile1",
            "000000000000",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
    ]
    mock_sync_aws_organization_for_account.return_value = (
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000000",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
            organization_id="o-example",
        )
    )

    # Act
    cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        use_explicit_profile=True,
    )

    # Assert
    assert [
        call.args[2] for call in mock_sync_aws_organization_for_account.call_args_list
    ] == ["000000000000"]


@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_tries_next_candidate_after_denial(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    mock_boto3_session,
    neo4j_session,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "profile2",
            "000000000001",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "profile1",
            "000000000000",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
    ]
    mock_sync_aws_organization_for_account.side_effect = [
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000000",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
            organization_id="o-example",
            error_code="AccessDeniedException",
        ),
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000001",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
            organization_id="o-example",
        ),
    ]

    # Act
    results = cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        use_explicit_profile=True,
    )

    # Assert
    assert [
        call.args[2] for call in mock_sync_aws_organization_for_account.call_args_list
    ] == [
        "000000000000",
        "000000000001",
    ]
    assert [result.status for result in results] == [
        cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
        cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
    ]


@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_uses_one_default_session(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    neo4j_session,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "default",
            "000000000000",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
    ]
    mock_sync_aws_organization_for_account.return_value = (
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000000",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
            organization_id="o-example",
        )
    )

    # Act
    cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        use_explicit_profile=False,
    )

    # Assert
    mock_discover_candidates.assert_called_once_with(TEST_ACCOUNTS, False)
    mock_sync_aws_organization_for_account.assert_called_once()


@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_discovers_only_explicit_candidates(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    mock_boto3_session,
    neo4j_session,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "profile2",
            "000000000001",
            organization_id="o-example",
            management_account_id="000000000001",
        ),
    ]
    mock_sync_aws_organization_for_account.return_value = (
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000001",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
            organization_id="o-example",
        )
    )

    # Act
    cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        organization_account_ids=["000000000001"],
        use_explicit_profile=True,
    )

    # Assert
    mock_discover_candidates.assert_called_once_with({"profile2": "000000000001"}, True)
    mock_boto3_session.assert_called_once_with(profile_name="profile2")
    mock_sync_aws_organization_for_account.assert_called_once()
    assert mock_sync_aws_organization_for_account.call_args.args[2] == "000000000001"


@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_explicit_candidates_prefer_management(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    mock_boto3_session,
    neo4j_session,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "member-profile",
            "000000000001",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "management-profile",
            "000000000000",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
    ]
    mock_sync_aws_organization_for_account.return_value = (
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000000",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.SYNCED,
            organization_id="o-example",
        )
    )

    # Act
    cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        organization_account_ids=["000000000001", "000000000000"],
        use_explicit_profile=True,
    )

    # Assert
    mock_discover_candidates.assert_called_once_with(
        {
            "profile1": "000000000000",
            "profile2": "000000000001",
        },
        True,
    )
    assert [
        call.args[2] for call in mock_sync_aws_organization_for_account.call_args_list
    ] == ["000000000000"]


@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_aws_organization_for_account")
@mock.patch.object(cartography.intel.aws, "_discover_aws_organization_candidates")
def test_sync_aws_organizations_for_accounts_preserves_graph_when_all_candidates_fail(
    mock_discover_candidates,
    mock_sync_aws_organization_for_account,
    mock_boto3_session,
    neo4j_session,
    caplog,
):
    # Arrange
    mock_discover_candidates.return_value = [
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "member-profile",
            "000000000001",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
        cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            "management-profile",
            "000000000000",
            organization_id="o-example",
            management_account_id="000000000000",
        ),
    ]
    mock_sync_aws_organization_for_account.side_effect = [
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000000",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
            organization_id="o-example",
            error_code="AccessDeniedException",
        ),
        cartography.intel.aws.organizations.AWSOrganizationSyncResult(
            "000000000001",
            cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
            organization_id="o-example",
            error_code="AccessDeniedException",
        ),
    ]

    # Act
    results = cartography.intel.aws._sync_aws_organizations_for_accounts(
        neo4j_session,
        TEST_ACCOUNTS,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        use_explicit_profile=True,
    )

    # Assert
    assert [
        call.args[2] for call in mock_sync_aws_organization_for_account.call_args_list
    ] == ["000000000000", "000000000001"]
    assert [result.status for result in results] == [
        cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
        cartography.intel.aws.organizations.AWSOrganizationSyncStatus.ACCESS_DENIED,
    ]
    assert (
        "Unable to find an account with access to enumerate AWS Organization o-example."
        in caplog.text
    )


def test_discover_aws_organization_candidates_keeps_account_order(mocker):
    # Arrange
    def fake_discover(profile_name, account_id, use_explicit_profile):
        return cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            profile_name,
            account_id,
            organization_id=f"org-{account_id}",
        )

    mocker.patch.object(
        cartography.intel.aws,
        "_discover_aws_organization_candidate",
        side_effect=fake_discover,
    )

    # Act
    candidates = cartography.intel.aws._discover_aws_organization_candidates(
        TEST_ACCOUNTS,
        use_explicit_profile=True,
    )

    # Assert
    assert [(c.profile_name, c.account_id) for c in candidates] == list(
        TEST_ACCOUNTS.items(),
    )


def test_discover_aws_organization_candidates_warns_when_default_session_truncates(
    mocker,
    caplog,
):
    # Arrange
    def fake_discover(profile_name, account_id, use_explicit_profile):
        return cartography.intel.aws.AWSOrganizationDiscoveryCandidate(
            profile_name,
            account_id,
            organization_id=f"org-{account_id}",
        )

    mocker.patch.object(
        cartography.intel.aws,
        "_discover_aws_organization_candidate",
        side_effect=fake_discover,
    )

    # Act
    candidates = cartography.intel.aws._discover_aws_organization_candidates(
        TEST_ACCOUNTS,
        use_explicit_profile=False,
    )

    # Assert
    assert [(c.profile_name, c.account_id) for c in candidates] == [
        ("profile1", "000000000000"),
    ]
    assert (
        "AWS Organizations discovery is using the default AWS session, so only the first configured AWS account"
        in caplog.text
    )


@mock.patch.object(cartography.intel.aws.organizations, "sync", return_value=None)
@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts_single_profile_uses_profile_name(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_one,
    mock_boto3_session,
    mock_aiobotocore_session,
    mock_sync_orgs,
    neo4j_session,
):
    mock_boto3_session.return_value.region_name = "us-east-1"
    # Regression for #1142 and #1185: single explicit profile must not fall back to the default session.
    single_account = {"spoke1": "000000000099"}

    cartography.intel.aws._sync_multiple_accounts(
        neo4j_session,
        single_account,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_best_effort_mode=False,
        use_explicit_profile=True,
    )

    mock_boto3_session.assert_any_call(profile_name="spoke1")
    mock_sync_one.assert_called_once_with(
        neo4j_session,
        mock_boto3_session(profile_name="spoke1"),
        "000000000099",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        regions=None,
        aws_requested_syncs=[],
        aiobotocore_session_factory=mock.ANY,
    )
    assert mock_sync_one.call_args.kwargs["aiobotocore_session_factory"].keywords == {
        "profile": "spoke1"
    }
    mock_aiobotocore_session.assert_not_called()


@mock.patch.object(cartography.intel.aws.organizations, "sync", return_value=None)
@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts_default_path_uses_default_session(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_one,
    mock_boto3_session,
    mock_aiobotocore_session,
    mock_sync_orgs,
    neo4j_session,
):
    mock_boto3_session.return_value.region_name = "us-east-1"
    # Without --aws-sync-all-profiles the default session must be used (preserves #1042 fix for env-var-only creds).
    default_account = {"default": "000000000000"}

    cartography.intel.aws._sync_multiple_accounts(
        neo4j_session,
        default_account,
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_best_effort_mode=False,
        use_explicit_profile=False,
    )

    for call in mock_boto3_session.call_args_list:
        assert "profile_name" not in call.kwargs
    mock_sync_one.assert_called_once_with(
        neo4j_session,
        mock_boto3_session(),
        "000000000000",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        regions=None,
        aws_requested_syncs=[],
        aiobotocore_session_factory=mock.ANY,
    )
    assert mock_sync_one.call_args.kwargs["aiobotocore_session_factory"].keywords == {
        "profile": None
    }
    mock_aiobotocore_session.assert_not_called()


@mock_aws
@mock.patch.object(cartography.intel.aws.organizations, "sync", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts_profile_session_is_usable(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_orgs,
    neo4j_session,
    monkeypatch,
    tmp_path,
):
    # Smoke test for #1042/#1142/#1185: the real boto3 Session built for each profile
    # must resolve credentials from the configured profile and support live AWS calls.
    # Unlike the mocked plumbing tests above, nothing patches boto3.Session here.
    creds_file = tmp_path / "credentials"
    creds_file.write_text(
        "[spoke1]\n"
        "aws_access_key_id = spoke-access\n"
        "aws_secret_access_key = spoke-secret\n",
    )
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(creds_file))
    monkeypatch.delenv("AWS_PROFILE", raising=False)

    captured_sessions = []

    def capture(neo4j_session, boto3_session, *args, **kwargs):
        captured_sessions.append(boto3_session)

    with mock.patch.object(
        cartography.intel.aws, "_sync_one_account", side_effect=capture
    ):
        cartography.intel.aws._sync_multiple_accounts(
            neo4j_session,
            {"spoke1": "000000000099"},
            TEST_UPDATE_TAG,
            GRAPH_JOB_PARAMETERS,
            aws_best_effort_mode=False,
            use_explicit_profile=True,
        )

    assert len(captured_sessions) == 1
    session = captured_sessions[0]
    assert session.profile_name == "spoke1"
    creds = session.get_credentials()
    assert creds is not None
    assert creds.access_key == "spoke-access"
    # The session is good enough to call STS through moto — if profile_name weren't
    # honored, this would fail with NoCredentialsError (empty creds file).
    identity = session.client("sts", region_name="us-east-1").get_caller_identity()
    assert "Account" in identity


@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts_govcloud_profile_root_principal(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_one,
    neo4j_session,
    monkeypatch,
    tmp_path,
):
    # A configured account whose profile is in a GovCloud region gets an aws-us-gov root
    # principal, which matches the "arn:aws-us-gov:iam::<account>:root" in trust policies.
    # Arrange
    neo4j_session.run("MATCH (n:AWSRootPrincipal) DETACH DELETE n")
    config_file = tmp_path / "config"
    config_file.write_text("[profile example-gov]\nregion = us-gov-west-1\n")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(config_file))
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)

    # Act
    cartography.intel.aws._sync_multiple_accounts(
        neo4j_session,
        {"example-gov": "111122223333"},
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_best_effort_mode=False,
        use_explicit_profile=True,
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSRootPrincipal", ["arn"]) == {
        ("arn:aws-us-gov:iam::111122223333:root",),
    }


@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
def test_sync_multiple_accounts_root_principal_uses_aws_regions(
    mock_cleanup,
    mock_sync_organizations_for_accounts,
    mock_sync_one,
    neo4j_session,
    monkeypatch,
    tmp_path,
):
    # With --aws-regions set, iam.sync builds the root principal with the partition of
    # those regions. The account loop must use the same partition even when the profile's
    # region is in another one, or the account ends up with two root principals.
    # Arrange
    neo4j_session.run("MATCH (n:AWSRootPrincipal) DETACH DELETE n")
    config_file = tmp_path / "config"
    config_file.write_text("[profile example]\nregion = us-east-1\n")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(config_file))
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_REGION", raising=False)

    # Act
    cartography.intel.aws._sync_multiple_accounts(
        neo4j_session,
        {"example": "111122223333"},
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_best_effort_mode=False,
        regions=["us-gov-west-1"],
        use_explicit_profile=True,
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSRootPrincipal", ["arn"]) == {
        ("arn:aws-us-gov:iam::111122223333:root",),
    }


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations")
@mock.patch.object(cartography.intel.aws, "_sync_multiple_accounts", return_value=True)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_shared_public_ssm_parameters",
    return_value=None,
)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
def test_start_aws_ingestion(
    mock_perform_analysis,
    mock_sync_shared_public_ssm_parameters,
    mock_sync_multiple,
    mock_orgs,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
    monkeypatch,
):
    # Arrange
    monkeypatch.delenv("AWS_SSM_PUBLIC_PARAMETER_PREFIX_ALLOWLIST", raising=False)
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        experimental_aws_inspector_batch=100,
        aws_tagging_api_cleanup_batch=1000,
    )

    # Act
    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    assert mock_sync_multiple.call_count == 1
    assert mock_sync_multiple.call_args.kwargs["organization_account_ids"] is None
    mock_perform_analysis.assert_called_once_with(
        list(RESOURCE_FUNCTIONS.keys()),
        neo4j_session,
        {
            "UPDATE_TAG": test_config.update_tag,
            "permission_relationships_file": test_config.permission_relationships_file,
            "aws_guardduty_severity_threshold": None,
            "aws_cloudtrail_management_events_lookback_hours": test_config.aws_cloudtrail_management_events_lookback_hours,
            "experimental_aws_inspector_batch": test_config.experimental_aws_inspector_batch,
            "aws_inspector_ecr_in_use_days": None,
            "aws_tagging_api_cleanup_batch": test_config.aws_tagging_api_cleanup_batch,
            "aws_ssm_public_parameter_prefix_allowlist": "",
        },
    )
    mock_sync_shared_public_ssm_parameters.assert_called_once()
    shared_call_args = mock_sync_shared_public_ssm_parameters.call_args.args
    assert shared_call_args[0] is neo4j_session
    assert shared_call_args[3] == list(RESOURCE_FUNCTIONS.keys())
    assert shared_call_args[4]["aws_ssm_public_parameter_prefix_allowlist"] == ""
    assert shared_call_args[6] == test_config.aws_best_effort_mode


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations")
@mock.patch.object(cartography.intel.aws, "_sync_multiple_accounts", return_value=True)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_shared_public_ssm_parameters",
    return_value=None,
)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
def test_start_aws_ingestion_uses_public_ssm_allowlist_from_environment(
    mock_perform_analysis,
    mock_sync_shared_public_ssm_parameters,
    mock_sync_multiple,
    mock_orgs,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
    monkeypatch,
):
    monkeypatch.setenv(
        "AWS_SSM_PUBLIC_PARAMETER_PREFIX_ALLOWLIST",
        "/aws/service/bottlerocket/",
    )
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        aws_ssm_public_parameter_prefix_allowlist=None,
    )

    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    common_job_parameters = mock_perform_analysis.call_args.args[2]
    assert (
        common_job_parameters["aws_ssm_public_parameter_prefix_allowlist"]
        == "/aws/service/bottlerocket/"
    )


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations")
@mock.patch.object(cartography.intel.aws, "_sync_multiple_accounts", return_value=True)
@mock.patch.object(
    cartography.intel.aws,
    "_sync_shared_public_ssm_parameters",
    return_value=None,
)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
def test_start_aws_ingestion_allows_disabling_public_ssm_allowlist_with_empty_string(
    mock_perform_analysis,
    mock_sync_shared_public_ssm_parameters,
    mock_sync_multiple,
    mock_orgs,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        aws_ssm_public_parameter_prefix_allowlist="",
    )

    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    common_job_parameters = mock_perform_analysis.call_args.args[2]
    assert common_job_parameters["aws_ssm_public_parameter_prefix_allowlist"] == ""


def test_kms_syncs_before_kms_dependent_resources():
    """Resources that wire ENCRYPTED_BY edges by matching existing AWSKMSKey nodes
    (backup, s3, rds, efs, dynamodb) must sync after kms, otherwise the edges are
    silently missed on a full sync."""
    order = list(RESOURCE_FUNCTIONS.keys())
    kms_index = order.index("kms")
    for dependent in ("backup", "s3", "rds", "efs", "dynamodb"):
        assert kms_index < order.index(dependent), (
            f"'kms' must sync before '{dependent}' so the ENCRYPTED_BY edge can "
            f"match existing AWSKMSKey nodes"
        )


def test_route53_syncs_after_its_dns_points_to_targets():
    """The route53 loader creates DNS_POINTS_TO by matching nodes that already exist, so the
    modules holding those nodes must sync first, otherwise the edges are silently missed and
    cleanup_route53 deletes the ones a previous run created."""
    order = list(RESOURCE_FUNCTIONS.keys())
    route53_index = order.index("route53")
    for dependency in (
        "ec2:load_balancer",
        "ec2:load_balancer_v2",
        "ec2:instance",
        "elastic_ip_addresses",
    ):
        assert order.index(dependency) < route53_index, (
            f"'{dependency}' must sync before 'route53' so its DNS_POINTS_TO edges can "
            f"match existing nodes"
        )


def test_route53_syncs_before_elasticsearch():
    """elasticsearch ingests its endpoint's DNS record with raw Cypher and its cleanup DETACH
    DELETEs any stale DNSRecord pointing at an AWSESDomain. If route53 ran first and attached
    its own record, that cleanup would delete the route53-owned node on every later run,
    before route53 re-stamps it."""
    order = list(RESOURCE_FUNCTIONS.keys())
    assert order.index("route53") < order.index("elasticsearch")


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations")
@mock.patch.object(cartography.intel.aws, "_sync_multiple_accounts", return_value=True)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
def test_start_aws_ingestion_passes_organization_account_ids(
    mock_perform_analysis,
    mock_sync_multiple,
    mock_orgs,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    # Arrange
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        aws_organization_account_ids="000000000000, 000000000001",
    )

    # Act
    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    assert mock_sync_multiple.call_args.kwargs["organization_account_ids"] == [
        "000000000000",
        "000000000001",
    ]


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations.get_aws_accounts_from_botocore_config")
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "cleanup_orphan_tags"
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job")
def test_start_aws_ingestion_raises_aggregated_exceptions_with_aws_best_effort_mode(
    mock_run_cleanup_job,
    mock_cleanup_orphan_tags,
    mock_perform_analysis,
    mock_sync_one,
    mock_sync_organizations_for_accounts,
    mock_get_aws_account,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    # Arrange
    mock_boto3.return_value.region_name = "us-east-1"
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        aws_best_effort_mode=True,
    )
    mock_sync_one.side_effect = KeyError("foo")
    mock_get_aws_account.return_value = {
        "test_profile": "test_account",
        "test_profile2": "test_account2",
    }

    # Act
    with raises(Exception) as e:
        cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    message = str(e.value)
    assert message.count("KeyError") == 2
    assert "test_account" in message
    assert "test_account2" in message
    assert mock_sync_one.call_count == 2
    assert mock_sync_organizations_for_accounts.call_count == 1
    assert mock_run_cleanup_job.call_count == 0
    assert mock_cleanup_orphan_tags.call_count == 0
    assert mock_perform_analysis.call_count == 0


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations.get_aws_accounts_from_botocore_config")
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "cleanup_orphan_tags"
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job")
def test_start_aws_ingestion_raises_one_exception_without_aws_best_effort_mode(
    mock_run_cleanup_job,
    mock_cleanup_orphan_tags,
    mock_perform_analysis,
    mock_sync_one,
    mock_sync_organizations_for_accounts,
    mock_get_aws_account,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    # Arrange
    mock_boto3.return_value.region_name = "us-east-1"
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
    )
    mock_sync_one.side_effect = KeyError("foo")
    mock_get_aws_account.return_value = {
        "test_profile": "test_account",
        "test_profile2": "test_account2",
    }

    # Act
    with raises(Exception) as e:
        cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    assert "KeyError" in str(e)
    assert str(e.value).count("foo") == 1
    assert mock_sync_one.call_count == 1
    assert mock_sync_organizations_for_accounts.call_count == 1
    assert mock_run_cleanup_job.call_count == 0
    assert mock_cleanup_orphan_tags.call_count == 0
    assert mock_perform_analysis.call_count == 0


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations.get_aws_accounts_from_botocore_config")
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "cleanup_orphan_tags"
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job")
def test_start_aws_ingestion_does_cleanup(
    mock_run_cleanup_job,
    mock_cleanup_orphan_tags,
    mock_perform_analysis,
    mock_sync_one,
    mock_sync_organizations_for_accounts,
    mock_get_aws_account,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    # Arrange
    mock_boto3.return_value.region_name = "us-east-1"
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
    )
    mock_get_aws_account.return_value = {
        "test_profile": "test_account",
        "test_profile2": "test_account2",
    }

    # Act
    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    assert mock_perform_analysis.call_count == 1
    assert mock_run_cleanup_job.call_count == 1
    assert mock_cleanup_orphan_tags.call_count == 1
    assert mock_sync_organizations_for_accounts.call_count == 1


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch("cartography.intel.aws.organizations.get_aws_accounts_from_botocore_config")
@mock.patch.object(
    cartography.intel.aws,
    "_sync_aws_organizations_for_accounts",
    return_value=[],
)
@mock.patch.object(cartography.intel.aws, "_sync_one_account", return_value=None)
@mock.patch.object(cartography.intel.aws, "_perform_aws_analysis", return_value=None)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "cleanup_orphan_tags"
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job")
def test_start_aws_ingestion_skips_tag_orphan_cleanup_without_tagging_sync(
    mock_run_cleanup_job,
    mock_cleanup_orphan_tags,
    mock_perform_analysis,
    mock_sync_one,
    mock_sync_organizations_for_accounts,
    mock_get_aws_account,
    mock_boto3,
    mock_aiobotocore,
    neo4j_session,
):
    # Arrange
    mock_boto3.return_value.region_name = "us-east-1"
    test_config = cartography.config.Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=TEST_UPDATE_TAG,
        aws_sync_all_profiles=True,
        aws_requested_syncs="ec2:instance",
    )
    mock_get_aws_account.return_value = {"test_profile": "test_account"}

    # Act
    cartography.intel.aws.start_aws_ingestion(neo4j_session, test_config)

    # Assert
    assert mock_run_cleanup_job.call_count == 1
    assert mock_cleanup_orphan_tags.call_count == 0


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.dict(
    "cartography.intel.aws.RESOURCE_FUNCTIONS", AWS_RESOURCE_FUNCTIONS_STUB
)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "sync", return_value=None
)
@mock.patch("cartography.intel.aws.permission_relationships.sync")
@mock.patch.object(
    cartography.intel.aws, "_autodiscover_account_regions", return_value=TEST_REGIONS
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
@mock.patch.object(cartography.util, "run_typed_analysis_job", return_value=None)
@mock.patch.object(cartography.intel.aws, "run_typed_analysis_job", return_value=None)
def test_sync_one_account_all_sync_functions(
    mock_analysis,
    mock_guarded_analysis,
    mock_cleanup,
    mock_autodiscover,
    mock_perm_rels,
    mock_tags,
    mock_boto3_session,
    mock_aiobotocore_session,
    neo4j_session,
):
    aws_sync_test_kwargs: Dict[str, Any] = make_aws_sync_test_kwargs(
        neo4j_session,
        mock_boto3_session,
    )
    cartography.intel.aws._sync_one_account(
        **aws_sync_test_kwargs,
        aiobotocore_session=mock_aiobotocore_session(),
    )

    # Test that ALL syncs got called.
    for sync_name in cartography.intel.aws.resources.RESOURCE_FUNCTIONS.keys():
        # The aiobotocore syncs take aiobotocore_session instead of boto3_session and are
        # called with positional args in _sync_one_account
        if sync_name == "ecr:image_layers":
            AWS_RESOURCE_FUNCTIONS_STUB[sync_name].assert_called_with(
                neo4j_session,
                mock_aiobotocore_session(),
                TEST_REGIONS,
                "1234",
                TEST_UPDATE_TAG,
                GRAPH_JOB_PARAMETERS,
                aiobotocore_session_factory=None,
            )
        elif sync_name == "inspector":
            AWS_RESOURCE_FUNCTIONS_STUB[sync_name].assert_called_with(
                neo4j_session,
                mock_aiobotocore_session(),
                TEST_REGIONS,
                "1234",
                TEST_UPDATE_TAG,
                GRAPH_JOB_PARAMETERS,
            )
        else:
            AWS_RESOURCE_FUNCTIONS_STUB[sync_name].assert_called_with(
                **aws_sync_test_kwargs,
            )

    # Check that the boilerplate functions get called as expected. Brittle, but a good sanity check.
    assert mock_autodiscover.call_count == 0
    assert mock_cleanup.call_count == 0
    # All dependencies are present, so the three guarded analyses reach the executor.
    assert mock_guarded_analysis.call_count == 3
    # LB/NACL runs directly after its dependency check, and the unmodeled internet
    # path check runs before the syncs, to withdraw the account's previous check, and
    # after them.
    assert mock_analysis.call_count == 3


def test_sync_one_account_gives_each_async_sync_its_own_session(
    mocker,
    neo4j_session,
):
    # Arrange
    ecr_sync = mock.MagicMock()
    inspector_sync = mock.MagicMock()
    ecr_session = mock.MagicMock(name="ecr_session")
    inspector_session = mock.MagicMock(name="inspector_session")
    session_factory = mock.MagicMock(
        side_effect=[ecr_session, inspector_session],
    )
    boto3_session = mock.MagicMock()
    mocker.patch.object(cartography.intel.aws, "migrate_legacy_aws_labels")
    mocker.patch.object(cartography.intel.aws, "run_typed_analysis_job")

    # Act
    with mock.patch.dict(
        cartography.intel.aws.RESOURCE_FUNCTIONS,
        {"ecr:image_layers": ecr_sync, "inspector": inspector_sync},
        clear=True,
    ):
        cartography.intel.aws._sync_one_account(
            neo4j_session,
            boto3_session,
            "111122223333",
            TEST_UPDATE_TAG,
            GRAPH_JOB_PARAMETERS,
            regions=TEST_REGIONS,
            aws_requested_syncs=["ecr:image_layers", "inspector"],
            aiobotocore_session_factory=session_factory,
        )

    # Assert
    assert ecr_sync.call_args.args[1] is ecr_session
    assert ecr_sync.call_args.kwargs["aiobotocore_session_factory"] is session_factory
    assert inspector_sync.call_args.args[1] is inspector_session


@mock.patch("cartography.intel.aws.AioSession")
@mock.patch("cartography.intel.aws.boto3.Session")
@mock.patch.dict(
    "cartography.intel.aws.RESOURCE_FUNCTIONS", AWS_RESOURCE_FUNCTIONS_STUB
)
@mock.patch.object(
    cartography.intel.aws.resourcegroupstaggingapi, "sync", return_value=None
)
@mock.patch("cartography.intel.aws.permission_relationships.sync")
@mock.patch.object(
    cartography.intel.aws, "_autodiscover_account_regions", return_value=TEST_REGIONS
)
@mock.patch.object(cartography.intel.aws, "run_cleanup_job", return_value=None)
@mock.patch.object(cartography.util, "run_typed_analysis_job", return_value=None)
@mock.patch.object(cartography.intel.aws, "run_typed_analysis_job", return_value=None)
def test_sync_one_account_just_iam_rels_and_tags(
    mock_analysis,
    mock_guarded_analysis,
    mock_cleanup,
    mock_autodiscover,
    mock_perm_rels,
    mock_tags,
    mock_boto3_session,
    mock_aiobotocore_session,
    neo4j_session,
):
    aws_sync_test_kwargs: Dict[str, any] = make_aws_sync_test_kwargs(
        neo4j_session,
        mock_boto3_session,
    )
    cartography.intel.aws._sync_one_account(
        neo4j_session,
        mock_boto3_session(),
        "1234",
        TEST_UPDATE_TAG,
        GRAPH_JOB_PARAMETERS,
        aws_requested_syncs=[
            "iam",
            "permission_relationships",
            "resourcegroupstaggingapi",
        ],
    )

    # Test that the syncs we requested (IAM, perm rels, tags) actually got called.
    AWS_RESOURCE_FUNCTIONS_STUB["iam"].assert_called_with(**aws_sync_test_kwargs)
    AWS_RESOURCE_FUNCTIONS_STUB["permission_relationships"].assert_called_with(
        **aws_sync_test_kwargs,
    )
    AWS_RESOURCE_FUNCTIONS_STUB["resourcegroupstaggingapi"].assert_called_with(
        **aws_sync_test_kwargs,
    )

    # _sync_one_account() above did not specify regions, so we expect 1 call to _autodiscover_account_regions().
    assert mock_autodiscover.call_count == 1
    assert mock_cleanup.call_count == 0
    # IAM alone satisfies only the IAM principal privileges analysis.
    assert mock_guarded_analysis.call_count == 1
    assert (
        mock_guarded_analysis.call_args.args[0].short_name
        == "aws_iam_principal_privileges"
    )
    assert mock_analysis.call_count == 0


def test_standardize_aws_sync_kwargs():
    """
    Makes sure that we always use a standard set of parameter names for AWS syncs referenced in the
    cartography.intel.aws.resources.RESOURCE_FUNCTIONS function table. This standardization gives us
    flexibility when calling these syncs as function pointers.

    Fine print: this test excludes parameters with default values (e.g. `tag_resource_type_mappings` in
    resourcegroupstaggingapi).

    The set of standardized sync param names is maintained in
    tests.integration.cartography.intel.aws.test_init.make_aws_sync_test_kwargs.

    Exception: the syncs in AIOBOTOCORE_RESOURCE_FUNCTIONS take aiobotocore_session instead of boto3_session and are
    called with positional args in _sync_one_account, so they are checked against their own argument names.
    """
    aws_sync_test_kwargs = make_aws_sync_test_kwargs(mock.MagicMock, mock.MagicMock)
    aiobotocore_sync_kwargs = [
        "neo4j_session",
        "aiobotocore_session",
        "regions",
        "current_aws_account_id",
        "update_tag",
        "common_job_parameters",
    ]

    for (
        func_name,
        sync_func,
    ) in cartography.intel.aws.resources.RESOURCE_FUNCTIONS.items():
        if func_name in AIOBOTOCORE_RESOURCE_FUNCTIONS:
            all_args: List[str] = inspect.getfullargspec(sync_func).args
            if len(all_args) == 0:
                all_args = inspect.getfullargspec(sync_func.__wrapped__).args
            for arg_name in all_args:
                if (
                    inspect.signature(sync_func).parameters[arg_name].default
                    == inspect._empty
                ):
                    assert arg_name in aiobotocore_sync_kwargs, (
                        f'Argument name "{arg_name}" in {func_name} sync function is non-standard. '
                        f"Expected arguments: {', '.join(aiobotocore_sync_kwargs)}"
                    )
            continue

        all_args: List[str] = inspect.getfullargspec(sync_func).args

        # Inspect the sync func if it is wrapped, e.g. by @timeit
        if len(all_args) == 0:
            all_args = inspect.getfullargspec(sync_func.__wrapped__).args

        for arg_name in all_args:
            valid_param_names: str = ", ".join(aws_sync_test_kwargs.keys())

            # Only enforce param names that don't have default values set.
            if (
                inspect.signature(sync_func).parameters[arg_name].default
                == inspect._empty
            ):
                assert arg_name in aws_sync_test_kwargs.keys(), (
                    f'Argument name "{arg_name}" in sync function "{sync_func.__module__}.{sync_func.__name__}" is '
                    f"non-standard. Valid ones include: {valid_param_names}. Please change your argument name to one "
                    f"of these standard ones, or if you are introducing a new argument name, then please update "
                    f"tests.integration.cartography.intel.aws.test_init.make_aws_sync_test_kwargs."
                )
