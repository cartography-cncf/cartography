import copy

import cartography.intel.aws.redshift
import cartography.intel.aws.route53
import tests.data.aws.redshift
import tests.data.aws.route53
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
TEST_AWS_ACCOUNTID = "AWSID"
TEST_AWS_REGION = "us-east-1"


def test_load_dnspointsto_redshift_relationships(neo4j_session):
    """
    1. Start with a clean database
    2. Load Redshift clusters and DNS records pointing at the cluster endpoint
    3. Ensure that the expected :DNS_POINTS_TO relationships have been created
    """
    # Arrange: start with a clean db. Redshift clusters must be loaded first; it's the
    # Route53 module that links DNS records to Redshift clusters.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        """
        MERGE (a:AWSAccount{id:$AccountId})
        ON CREATE SET a.firstseen = timestamp()
        SET a.lastupdated=$UpdateTag, a :Tenant
        """,
        AccountId=TEST_AWS_ACCOUNTID,
        UpdateTag=TEST_UPDATE_TAG,
    )
    clusters = cartography.intel.aws.redshift.transform_redshift_cluster_data(
        copy.deepcopy(tests.data.aws.redshift.CLUSTERS),
        TEST_AWS_REGION,
        TEST_AWS_ACCOUNTID,
    )
    cartography.intel.aws.redshift.load_redshift_cluster_data(
        neo4j_session,
        clusters,
        TEST_AWS_REGION,
        TEST_AWS_ACCOUNTID,
        TEST_UPDATE_TAG,
    )

    # Act
    cartography.intel.aws.route53.load_dns_details(
        neo4j_session,
        tests.data.aws.route53.GET_ZONES_REDSHIFT_RESPONSE,
        TEST_AWS_ACCOUNTID,
        TEST_UPDATE_TAG,
    )

    # Assert: both the CNAME and the ALIAS record point at the cluster endpoint,
    # while the near-miss record in the same zone does not.
    endpoint_address = tests.data.aws.redshift.CLUSTERS[0]["Endpoint"]["Address"]
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "name",
        "AWSRedshiftCluster",
        "endpoint_address",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        ("warehouse.example.com", endpoint_address),
        ("warehouse-alias.example.com", endpoint_address),
    }
    # The non-matching record exists but has no Redshift edge.
    unmatched = neo4j_session.run(
        """
        MATCH (d:AWSDNSRecord {name: 'replica.example.com'})
        RETURN d.value AS value,
               size([(d)-[:DNS_POINTS_TO]->(:AWSRedshiftCluster) | 1]) AS redshift_edges
        """
    ).single()
    assert unmatched is not None
    assert unmatched["redshift_edges"] == 0
