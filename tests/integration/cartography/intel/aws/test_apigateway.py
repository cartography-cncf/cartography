import copy
from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws.apigateway
import cartography.intel.aws.lambda_function
import tests.data.aws.apigateway
import tests.data.aws.lambda_function
from cartography.client.core.tx import load
from cartography.models.aws.apigateway.apigatewaycertificate import (
    APIGatewayClientCertificateSchema,
)
from cartography.models.aws.apigateway.apigatewayresource import (
    APIGatewayResourceSchema,
)
from cartography.models.aws.apigateway.apigatewaystage import APIGatewayStageSchema
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "eu-west-1"
TEST_UPDATE_TAG = 123456789


def test_load_apigateway_rest_apis(neo4j_session):
    data = tests.data.aws.apigateway.GET_REST_APIS
    cartography.intel.aws.apigateway.load_apigateway_rest_apis(
        neo4j_session,
        data,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        "test-001",
        "test-002",
    }

    nodes = neo4j_session.run(
        """
        MATCH (r:AWSAPIGatewayRestAPI) RETURN r.id;
        """,
    )
    actual_nodes = {n["r.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_load_apigateway_rest_apis_relationships(neo4j_session):
    # Create Test AWSAccount
    neo4j_session.run(
        """
        MERGE (aws:AWSAccount{id: $aws_account_id})
        ON CREATE SET aws.firstseen = timestamp()
        SET aws.lastupdated = $aws_update_tag, aws :Tenant
        """,
        aws_account_id=TEST_ACCOUNT_ID,
        aws_update_tag=TEST_UPDATE_TAG,
    )

    # Load Test API Gateway REST APIs
    data = tests.data.aws.apigateway.GET_REST_APIS
    cartography.intel.aws.apigateway.load_apigateway_rest_apis(
        neo4j_session,
        data,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    expected = {
        (TEST_ACCOUNT_ID, "test-001"),
        (TEST_ACCOUNT_ID, "test-002"),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH (n1:AWSAccount)-[:RESOURCE]->(n2:AWSAPIGatewayRestAPI) RETURN n1.id, n2.id;
        """,
    )
    actual = {(r["n1.id"], r["n2.id"]) for r in result}

    assert actual == expected


def test_load_apigateway_stages(neo4j_session):
    data = tests.data.aws.apigateway.GET_STAGES
    load(
        neo4j_session,
        APIGatewayStageSchema(),
        data,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected_nodes = {
        "arn:aws:apigateway:::test-001/Cartography-testing-infra",
        "arn:aws:apigateway:::test-002/Cartography-testing-unit",
    }

    nodes = neo4j_session.run(
        """
        MATCH (r:AWSAPIGatewayStage) RETURN r.id;
        """,
    )
    actual_nodes = {n["r.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_load_apigateway_stages_relationships(neo4j_session):
    # Load Test REST API
    data_rest_api = tests.data.aws.apigateway.GET_REST_APIS
    cartography.intel.aws.apigateway.load_apigateway_rest_apis(
        neo4j_session,
        data_rest_api,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    # Load test API Gateway Stages
    data_stages = tests.data.aws.apigateway.GET_STAGES
    load(
        neo4j_session,
        APIGatewayStageSchema(),
        data_stages,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected = {
        (
            "test-001",
            "arn:aws:apigateway:::test-001/Cartography-testing-infra",
        ),
        (
            "test-002",
            "arn:aws:apigateway:::test-002/Cartography-testing-unit",
        ),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH (n1:AWSAPIGatewayRestAPI)-[:ASSOCIATED_WITH]->(n2:AWSAPIGatewayStage) RETURN n1.id, n2.id;
        """,
    )
    actual = {(r["n1.id"], r["n2.id"]) for r in result}

    assert actual == expected


def test_load_apigateway_certificates(neo4j_session):
    data = tests.data.aws.apigateway.GET_CERTIFICATES
    load(
        neo4j_session,
        APIGatewayClientCertificateSchema(),
        data,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected_nodes = {
        "cert-001",
        "cert-002",
    }

    nodes = neo4j_session.run(
        """
        MATCH (r:AWSAPIGatewayClientCertificate) RETURN r.id;
        """,
    )
    actual_nodes = {n["r.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_load_apigateway_certificates_relationships(neo4j_session):
    # Load test API Gateway Stages
    data_stages = tests.data.aws.apigateway.GET_STAGES
    load(
        neo4j_session,
        APIGatewayStageSchema(),
        data_stages,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    # Load test Client Certificates
    data_certificates = tests.data.aws.apigateway.GET_CERTIFICATES
    load(
        neo4j_session,
        APIGatewayClientCertificateSchema(),
        data_certificates,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected = {
        (
            "arn:aws:apigateway:::test-001/Cartography-testing-infra",
            "cert-001",
        ),
        (
            "arn:aws:apigateway:::test-002/Cartography-testing-unit",
            "cert-002",
        ),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH (n1:AWSAPIGatewayStage)-[:HAS_CERTIFICATE]->(n2:AWSAPIGatewayClientCertificate) RETURN n1.id, n2.id;
        """,
    )
    actual = {(r["n1.id"], r["n2.id"]) for r in result}

    assert actual == expected


def test_load_apigateway_resources(neo4j_session):
    data = tests.data.aws.apigateway.GET_RESOURCES
    load(
        neo4j_session,
        APIGatewayResourceSchema(),
        data,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected_nodes = {
        "3kzxbg5sa2",
    }

    nodes = neo4j_session.run(
        """
        MATCH (r:AWSAPIGatewayResource) RETURN r.id;
        """,
    )
    actual_nodes = {n["r.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_load_apigateway_resources_relationships(neo4j_session):
    # Load Test REST API
    data_rest_api = tests.data.aws.apigateway.GET_REST_APIS
    cartography.intel.aws.apigateway.load_apigateway_rest_apis(
        neo4j_session,
        data_rest_api,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    # Load test API Gateway Resource resources
    data_resources = tests.data.aws.apigateway.GET_RESOURCES
    load(
        neo4j_session,
        APIGatewayResourceSchema(),
        data_resources,
        lastupdated=TEST_UPDATE_TAG,
        AWS_ID=TEST_ACCOUNT_ID,
    )

    expected = {
        (
            "test-001",
            "3kzxbg5sa2",
        ),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH (n1:AWSAPIGatewayRestAPI)-[:RESOURCE]->(n2:AWSAPIGatewayResource) RETURN n1.id, n2.id;
        """,
    )
    actual = {(r["n1.id"], r["n2.id"]) for r in result}

    assert actual == expected


@patch.object(
    cartography.intel.aws.apigateway,
    "get_rest_api_deployments",
    return_value=tests.data.aws.apigateway.GET_REST_API_DEPLOYMENTS,
)
@patch.object(
    cartography.intel.aws.apigateway,
    "get_apigateway_rest_apis",
    return_value=tests.data.aws.apigateway.GET_REST_APIS,
)
@patch.object(
    cartography.intel.aws.apigateway,
    "get_rest_api_details",
    return_value=tests.data.aws.apigateway.GET_REST_API_DETAILS,
)
def test_sync_apigateway(
    mock_get_details, mock_get_apis, mock_get_deployments, neo4j_session
):
    """
    Verify that API Gateway resources are properly synced
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    cartography.intel.aws.apigateway.sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert REST APIs exist with correct policy-level access (anonymous_access)
    # and network-level exposure (exposed_internet) based on endpoint type
    assert check_nodes(
        neo4j_session,
        "AWSAPIGatewayRestAPI",
        ["id", "anonymous_access", "endpoint_type", "exposed_internet"],
    ) == {
        # test-001: REGIONAL endpoint (internet exposed) + open policy (anonymous access)
        ("test-001", True, "REGIONAL", True),
        # test-002: PRIVATE endpoint (VPC only) + restricted policy (no anonymous access)
        ("test-002", False, "PRIVATE", False),
    }

    # Assert Stages exist
    assert check_nodes(neo4j_session, "AWSAPIGatewayStage", ["id"]) == {
        ("arn:aws:apigateway:::test-001/Cartography-testing-infra",),
        ("arn:aws:apigateway:::test-002/Cartography-testing-unit",),
    }

    # Assert Certificates exist
    assert check_nodes(neo4j_session, "AWSAPIGatewayClientCertificate", ["id"]) == {
        ("cert-001",),
        ("cert-002",),
    }

    # Assert Resources exist
    assert check_nodes(neo4j_session, "AWSAPIGatewayResource", ["id"]) == {
        ("3kzxbg5sa2",),
    }

    assert check_nodes(neo4j_session, "AWSAPIGatewayDeployment", ["id"]) == {
        ("test-001/dep1",),
        ("test-002/dep2",),
    }

    assert check_nodes(neo4j_session, "AWSAPIGatewayMethod", ["id"]) == {
        ("test-001/3kzxbg5sa2/GET",),
    }

    assert check_nodes(neo4j_session, "AWSAPIGatewayIntegration", ["id"]) == {
        ("test-001/3kzxbg5sa2/GET",),
    }

    # Assert AWS Account to REST API relationships
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayRestAPI",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "test-001"),
        (TEST_ACCOUNT_ID, "test-002"),
    }

    # Assert AWS Account to Stage relationships
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayStage",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "arn:aws:apigateway:::test-001/Cartography-testing-infra"),
        (TEST_ACCOUNT_ID, "arn:aws:apigateway:::test-002/Cartography-testing-unit"),
    }

    # Assert AWS Account to Certificate relationships
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayClientCertificate",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "cert-001"),
        (TEST_ACCOUNT_ID, "cert-002"),
    }
    # Assert AWS Account to Resource relationships
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayResource",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "3kzxbg5sa2"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayDeployment",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "test-001/dep1"),
        (TEST_ACCOUNT_ID, "test-002/dep2"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAPIGatewayRestAPI",
        "id",
        "AWSAPIGatewayDeployment",
        "id",
        "HAS_DEPLOYMENT",
        rel_direction_right=True,
    ) == {
        ("test-001", "test-001/dep1"),
        ("test-002", "test-002/dep2"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayMethod",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "test-001/3kzxbg5sa2/GET"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSAPIGatewayIntegration",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "test-001/3kzxbg5sa2/GET"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAPIGatewayResource",
        "id",
        "AWSAPIGatewayMethod",
        "id",
        "HAS_METHOD",
        rel_direction_right=True,
    ) == {
        ("3kzxbg5sa2", "test-001/3kzxbg5sa2/GET"),
    }

    assert check_rels(
        neo4j_session,
        "AWSAPIGatewayResource",
        "id",
        "AWSAPIGatewayIntegration",
        "id",
        "HAS_INTEGRATION",
        rel_direction_right=True,
    ) == {
        ("3kzxbg5sa2", "test-001/3kzxbg5sa2/GET"),
    }


def test_apigateway_integration_to_lambda(neo4j_session):
    """A Lambda-backed REST integration links to the AWSLambda it invokes."""
    # Arrange
    # The session is module-scoped; reset so this test does not depend on
    # leftovers from earlier tests in the module.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    lambda_region = "us-west-2"
    lambda_arn = "arn:aws:lambda:us-west-2:000000000000:function:sample-function-1"

    # Load the Lambda function whose ARN is embedded in the integration uri.
    lambda_data = copy.deepcopy(
        tests.data.aws.lambda_function.LIST_LAMBDA_FUNCTIONS[:1],
    )
    transformed_lambda = (
        cartography.intel.aws.lambda_function.transform_lambda_functions(
            lambda_data,
            tests.data.aws.lambda_function.LIST_LAMBDA_PERMISSIONS,
            {},
            lambda_region,
        )
    )
    cartography.intel.aws.lambda_function.load_lambda_functions(
        neo4j_session,
        transformed_lambda,
        lambda_region,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    # REST API details with one Lambda-backed and one HTTP-backed integration.
    # Deep-copy because transform_rest_api_details mutates rows in place.
    details = [
        (
            "test-001",
            [],
            None,
            copy.deepcopy(tests.data.aws.apigateway.GET_RESOURCES),
            copy.deepcopy(tests.data.aws.apigateway.GET_METHODS),
            [
                copy.deepcopy(tests.data.aws.apigateway.GET_INTEGRATION_LAMBDA),
                copy.deepcopy(tests.data.aws.apigateway.GET_INTEGRATION_HTTP),
            ],
            None,
        ),
    ]

    # Act
    cartography.intel.aws.apigateway.load_rest_api_details(
        neo4j_session,
        details,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    # Assert
    # Only the Lambda-backed integration gets an INTEGRATES_WITH edge; the HTTP
    # integration (null lambda_function_arn) must not produce one.
    assert check_rels(
        neo4j_session,
        "AWSAPIGatewayIntegration",
        "id",
        "AWSLambda",
        "arn",
        "INTEGRATES_WITH",
        rel_direction_right=True,
    ) == {
        ("test-001/3kzxbg5sa2/GET", lambda_arn),
    }


def test_selecting_apigateway_alone_warns_about_lambda(neo4j_session, mocker, caplog):
    import cartography.intel.aws as aws

    mocker.patch.dict(aws.RESOURCE_FUNCTIONS, {"apigateway": mocker.Mock()})
    aws._sync_one_account(
        neo4j_session,
        mocker.Mock(),
        "account",
        1,
        {"AWS_ID": "account", "UPDATE_TAG": 1},
        regions=["us-east-1"],
        aws_requested_syncs=["apigateway"],
    )
    assert (
        "Module 'apigateway' is requested without its dependencies ['lambda_function']"
        in caplog.text
    )
