# Copyright (c) 2020, Oracle and/or its affiliates.
from unittest.mock import MagicMock
from unittest.mock import patch

from oci.exceptions import ConfigFileNotFound

import cartography.intel.oci.iam as iam
from cartography.config import Config
from cartography.intel.oci import start_oci_ingestion
from tests.data.oci.iam import LIST_COMPARTMENTS
from tests.data.oci.iam import LIST_GROUP_MEMBERSHIPS
from tests.data.oci.iam import LIST_GROUPS
from tests.data.oci.iam import LIST_POLICIES
from tests.data.oci.iam import LIST_REGION_SUBSCRIPTIONS
from tests.data.oci.iam import LIST_USERS
from tests.integration import settings
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_TENANCY_ID = (
    "ocid1.tenancy.oc1..nqilyrb1l5t6gnmlcjgeim8q47vccnklev8k2ud9skn78eapu116oyv9wcr0"
)
TEST_REGION = "us-phoenix-1"
TEST_UPDATE_TAG = 123456789
OTHER_TENANCY_ID = "ocid1.tenancy.oc1..othertenancy"
TEST_SDK_CONFIG = {
    "tenancy": TEST_TENANCY_ID,
    "user": "ocid1.user.oc1..exampleuser",
    "fingerprint": "12:34:56:78:90:ab:cd:ef:12:34:56:78:90:ab:cd:ef",
    "region": TEST_REGION,
    "key_content": "-----BEGIN PRIVATE KEY-----\nexample\n-----END PRIVATE KEY-----",
}


def _create_test_tenancy(neo4j_session):
    """Create a test OCITenancy node for relationship testing."""
    neo4j_session.run(
        """
        MERGE (t:OCITenancy{ocid: $tenancy_id})
        SET t.lastupdated = $update_tag, t.name = 'test-tenancy'
        """,
        tenancy_id=TEST_TENANCY_ID,
        update_tag=TEST_UPDATE_TAG,
    )


@patch.object(iam, "get_user_list_data", return_value=LIST_USERS)
def test_sync_users(mock_get_users, neo4j_session):
    """
    Ensure that OCI users are synced correctly with their nodes and relationships.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # Act
    iam.sync_users(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - OCIUser nodes exist
    assert check_nodes(neo4j_session, "OCIUser", ["ocid", "name"]) == {
        (
            "ocid1.user.oc1..m5oaceraqeiq47zqstzy6ickbbfkw7vg4srozp4sskn78eapu116oyv9wcr0",
            "example-user-0",
        ),
        (
            "ocid1.user.oc1..srozp4sskn78eapu116oyv9wcr06ickbbfkw7vg4m5oaceraqeiq47zqstzy",
            "example-user-1",
        ),
    }

    # Assert - Relationships (OCITenancy)-[RESOURCE]->(OCIUser)
    assert check_rels(
        neo4j_session,
        "OCITenancy",
        "ocid",
        "OCIUser",
        "ocid",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (
            TEST_TENANCY_ID,
            "ocid1.user.oc1..m5oaceraqeiq47zqstzy6ickbbfkw7vg4srozp4sskn78eapu116oyv9wcr0",
        ),
        (
            TEST_TENANCY_ID,
            "ocid1.user.oc1..srozp4sskn78eapu116oyv9wcr06ickbbfkw7vg4m5oaceraqeiq47zqstzy",
        ),
    }


@patch.object(iam, "get_group_list_data", return_value=LIST_GROUPS)
def test_sync_groups(mock_get_groups, neo4j_session):
    """
    Ensure that OCI groups are synced correctly with their nodes and relationships.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # Act
    iam.sync_groups(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - OCIGroup nodes exist
    assert check_nodes(neo4j_session, "OCIGroup", ["ocid", "name"]) == {
        (
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
            "example-group-0",
        ),
        (
            "ocid1.group.oc1..bkan5que3j9ixlsf0xn56xrj7xnjgez0bhfqll68zt4d2b78uo745h5ze6at",
            "example-group-1",
        ),
    }

    # Assert - Relationships (OCITenancy)-[RESOURCE]->(OCIGroup)
    assert check_rels(
        neo4j_session,
        "OCITenancy",
        "ocid",
        "OCIGroup",
        "ocid",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (
            TEST_TENANCY_ID,
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
        ),
        (
            TEST_TENANCY_ID,
            "ocid1.group.oc1..bkan5que3j9ixlsf0xn56xrj7xnjgez0bhfqll68zt4d2b78uo745h5ze6at",
        ),
    }


@patch.object(iam, "get_group_list_data", return_value=LIST_GROUPS)
@patch.object(iam, "get_user_list_data", return_value=LIST_USERS)
@patch.object(iam, "get_group_membership_data", return_value=LIST_GROUP_MEMBERSHIPS)
def test_sync_group_memberships(
    mock_get_memberships, mock_get_users, mock_get_groups, neo4j_session
):
    """
    Ensure that OCI group memberships create correct user-group relationships.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # First sync users and groups
    iam.sync_users(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )
    group_ids = iam.sync_groups(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Act - Sync group memberships
    iam.sync_group_memberships(
        neo4j_session,
        mock_iam_client,
        group_ids,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - Relationships (OCIUser)-[MEMBER_OCID_GROUP]->(OCIGroup)
    expected_oci_group_membership = {
        (
            "ocid1.user.oc1..m5oaceraqeiq47zqstzy6ickbbfkw7vg4srozp4sskn78eapu116oyv9wcr0",
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
        ),
        (
            "ocid1.user.oc1..srozp4sskn78eapu116oyv9wcr06ickbbfkw7vg4m5oaceraqeiq47zqstzy",
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "OCIUser",
            "ocid",
            "OCIGroup",
            "ocid",
            "MEMBER_OCID_GROUP",
            rel_direction_right=True,
        )
        == expected_oci_group_membership
    )
    # Canonical ontology edge: (:UserAccount)-[:MEMBER_OF]->(:UserGroup)
    assert (
        check_rels(
            neo4j_session,
            "OCIUser",
            "ocid",
            "OCIGroup",
            "ocid",
            "MEMBER_OF",
            rel_direction_right=True,
        )
        == expected_oci_group_membership
    )


@patch.object(iam, "get_compartment_list_data", return_value=LIST_COMPARTMENTS)
def test_sync_compartments(mock_get_compartments, neo4j_session):
    """
    Ensure that OCI compartments are synced correctly with their nodes and relationships.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # Act
    iam.sync_compartments(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - OCICompartment nodes exist
    assert check_nodes(neo4j_session, "OCICompartment", ["ocid", "name"]) == {
        (
            "ocid1.compartment.oc1..cin4w1x06m84tnb54h038960q9i41vutzd5lmibackk8r1vaelmgf11rwazz",
            "example-compartment-0",
        ),
        (
            "ocid1.compartment.oc1..54h038960q9i41vutzd5lmibac4tnbkkcin4w1x06m88r1vaelmgf11rwazz",
            "example-compartment-1",
        ),
    }

    # Assert - Relationships (OCITenancy)-[OCI_COMPARTMENT]->(OCICompartment)
    assert check_rels(
        neo4j_session,
        "OCITenancy",
        "ocid",
        "OCICompartment",
        "ocid",
        "OCI_COMPARTMENT",
        rel_direction_right=True,
    ) == {
        (
            TEST_TENANCY_ID,
            "ocid1.compartment.oc1..cin4w1x06m84tnb54h038960q9i41vutzd5lmibackk8r1vaelmgf11rwazz",
        ),
        (
            TEST_TENANCY_ID,
            "ocid1.compartment.oc1..54h038960q9i41vutzd5lmibac4tnbkkcin4w1x06m88r1vaelmgf11rwazz",
        ),
    }


@patch.object(iam, "get_policy_list_data", return_value=LIST_POLICIES)
@patch.object(iam, "get_compartment_list_data", return_value=LIST_COMPARTMENTS)
def test_sync_policies(mock_get_compartments, mock_get_policies, neo4j_session):
    """
    Ensure that OCI policies are synced correctly with their nodes and relationships.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # First sync compartments (policies depend on compartments being in the graph)
    iam.sync_compartments(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Act
    iam.sync_policies(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - OCIPolicy nodes exist
    assert check_nodes(neo4j_session, "OCIPolicy", ["ocid", "name"]) == {
        (
            "ocid1.policy.oc1..aecin4w1x06m8lm4tvutzd5lmibackk8r1vgnb54h038960q9i41f11rwazz",
            "example-policy-0",
        ),
        (
            "ocid1.policy.oc1..4tvutzd5lmibackk8r1vaecin4w1x06m8lmgnb54h038960q9i41f11rwazz",
            "example-policy-1",
        ),
    }

    # Assert - Relationships (OCITenancy)-[OCI_POLICY]->(OCIPolicy)
    assert check_rels(
        neo4j_session,
        "OCITenancy",
        "ocid",
        "OCIPolicy",
        "ocid",
        "OCI_POLICY",
        rel_direction_right=True,
    ) == {
        (
            TEST_TENANCY_ID,
            "ocid1.policy.oc1..aecin4w1x06m8lm4tvutzd5lmibackk8r1vgnb54h038960q9i41f11rwazz",
        ),
        (
            TEST_TENANCY_ID,
            "ocid1.policy.oc1..4tvutzd5lmibackk8r1vaecin4w1x06m8lmgnb54h038960q9i41f11rwazz",
        ),
    }


@patch.object(
    iam, "get_region_subscriptions_list_data", return_value=LIST_REGION_SUBSCRIPTIONS
)
@patch.object(iam, "get_policy_list_data", return_value=LIST_POLICIES)
@patch.object(iam, "get_compartment_list_data", return_value=LIST_COMPARTMENTS)
@patch.object(iam, "get_group_membership_data", return_value=LIST_GROUP_MEMBERSHIPS)
@patch.object(iam, "get_group_list_data", return_value=LIST_GROUPS)
@patch.object(iam, "get_user_list_data", return_value=LIST_USERS)
def test_sync(
    mock_get_users,
    mock_get_groups,
    mock_get_memberships,
    mock_get_compartments,
    mock_get_policies,
    mock_get_regions,
    neo4j_session,
):
    """
    Ensure that the main sync function orchestrates all IAM sub-syncs correctly.
    This tests the full IAM sync workflow including users, groups, memberships,
    compartments, policies, and region subscriptions.
    """
    # Arrange
    _create_test_tenancy(neo4j_session)
    mock_iam_client = MagicMock()
    common_job_parameters = {
        "UPDATE_TAG": TEST_UPDATE_TAG,
        "OCI_TENANCY_ID": TEST_TENANCY_ID,
    }

    # Act - Call the main sync function
    iam.sync(
        neo4j_session,
        mock_iam_client,
        TEST_TENANCY_ID,
        TEST_UPDATE_TAG,
        common_job_parameters,
    )

    # Assert - OCIUser nodes exist
    assert check_nodes(neo4j_session, "OCIUser", ["ocid", "name"]) == {
        (
            "ocid1.user.oc1..m5oaceraqeiq47zqstzy6ickbbfkw7vg4srozp4sskn78eapu116oyv9wcr0",
            "example-user-0",
        ),
        (
            "ocid1.user.oc1..srozp4sskn78eapu116oyv9wcr06ickbbfkw7vg4m5oaceraqeiq47zqstzy",
            "example-user-1",
        ),
    }

    # Assert - OCIGroup nodes exist
    assert check_nodes(neo4j_session, "OCIGroup", ["ocid", "name"]) == {
        (
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
            "example-group-0",
        ),
        (
            "ocid1.group.oc1..bkan5que3j9ixlsf0xn56xrj7xnjgez0bhfqll68zt4d2b78uo745h5ze6at",
            "example-group-1",
        ),
    }

    # Assert - OCICompartment nodes exist
    assert check_nodes(neo4j_session, "OCICompartment", ["ocid", "name"]) == {
        (
            "ocid1.compartment.oc1..cin4w1x06m84tnb54h038960q9i41vutzd5lmibackk8r1vaelmgf11rwazz",
            "example-compartment-0",
        ),
        (
            "ocid1.compartment.oc1..54h038960q9i41vutzd5lmibac4tnbkkcin4w1x06m88r1vaelmgf11rwazz",
            "example-compartment-1",
        ),
    }

    # Assert - OCIPolicy nodes exist
    assert check_nodes(neo4j_session, "OCIPolicy", ["ocid", "name"]) == {
        (
            "ocid1.policy.oc1..aecin4w1x06m8lm4tvutzd5lmibackk8r1vgnb54h038960q9i41f11rwazz",
            "example-policy-0",
        ),
        (
            "ocid1.policy.oc1..4tvutzd5lmibackk8r1vaecin4w1x06m8lmgnb54h038960q9i41f11rwazz",
            "example-policy-1",
        ),
    }

    # Assert - OCIRegion nodes exist
    assert check_nodes(neo4j_session, "OCIRegion", ["key", "name"]) == {
        ("PHX", "us-phoenix-1"),
        ("IAD", "us-ashburn-1"),
    }

    # Assert - User-Group memberships
    expected_oci_group_membership = {
        (
            "ocid1.user.oc1..m5oaceraqeiq47zqstzy6ickbbfkw7vg4srozp4sskn78eapu116oyv9wcr0",
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
        ),
        (
            "ocid1.user.oc1..srozp4sskn78eapu116oyv9wcr06ickbbfkw7vg4m5oaceraqeiq47zqstzy",
            "ocid1.group.oc1..wa03xlg35zi0tb33qyrjteen36zrkauzhjz8pi0yzt4d2b78uo745h5ze6at",
        ),
    }
    assert (
        check_rels(
            neo4j_session,
            "OCIUser",
            "ocid",
            "OCIGroup",
            "ocid",
            "MEMBER_OCID_GROUP",
            rel_direction_right=True,
        )
        == expected_oci_group_membership
    )
    # Canonical ontology edge: (:UserAccount)-[:MEMBER_OF]->(:UserGroup)
    assert (
        check_rels(
            neo4j_session,
            "OCIUser",
            "ocid",
            "OCIGroup",
            "ocid",
            "MEMBER_OF",
            rel_direction_right=True,
        )
        == expected_oci_group_membership
    )

    # Assert - Tenancy-Region subscriptions
    assert check_rels(
        neo4j_session,
        "OCITenancy",
        "ocid",
        "OCIRegion",
        "key",
        "OCI_REGION_SUBSCRIPTION",
        rel_direction_right=True,
    ) == {
        (TEST_TENANCY_ID, "PHX"),
        (TEST_TENANCY_ID, "IAD"),
    }


@patch("cartography.intel.oci._sync_one_account")
@patch("cartography.intel.oci._initialize_resources")
@patch("oci.config.from_file", side_effect=ConfigFileNotFound("no ~/.oci/config"))
def test_start_oci_ingestion_syncs_in_memory_config(
    mock_from_file,
    mock_initialize_resources,
    mock_sync_one_account,
    neo4j_session,
):
    # Arrange
    neo4j_session.run("MATCH (t:OCITenancy) DETACH DELETE t")
    neo4j_session.run(
        "MERGE (t:OCITenancy{id: $id}) SET t.ocid = $id, t.lastupdated = $tag",
        id=OTHER_TENANCY_ID,
        tag=TEST_UPDATE_TAG - 1,
    )
    config = Config(
        neo4j_uri=settings.get("NEO4J_URL"),
        update_tag=TEST_UPDATE_TAG,
        oci_sdk_config=TEST_SDK_CONFIG,
    )

    # Act
    start_oci_ingestion(neo4j_session, config)

    # Assert
    mock_from_file.assert_not_called()
    mock_initialize_resources.assert_called_once_with(TEST_SDK_CONFIG)
    assert mock_sync_one_account.call_args.args[2] == TEST_TENANCY_ID
    assert check_nodes(neo4j_session, "OCITenancy", ["id", "name"]) == {
        (TEST_TENANCY_ID, "DEFAULT"),
        (OTHER_TENANCY_ID, None),
    }
