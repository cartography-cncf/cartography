from unittest.mock import MagicMock
from unittest.mock import patch

import cartography.intel.aws
import cartography.intel.aws.route53
from cartography.intel.aws.route53 import sync
from tests.data.aws.ec2.load_balancer_v2s import MIXED_CASE_LB_DNS_NAME
from tests.data.aws.ec2.load_balancer_v2s import MIXED_CASE_LOAD_BALANCER_V2_DATA
from tests.data.aws.ec2.load_balancers import LOAD_BALANCER_DATA
from tests.data.aws.route53 import GET_ZONES_MIXED_CASE_ALIAS_RESPONSE
from tests.data.aws.route53 import GET_ZONES_SAMPLE_RESPONSE
from tests.data.aws.route53 import GET_ZONES_WILDCARD_RESPONSE
from tests.data.aws.route53 import GET_ZONES_WITH_SUBZONE
from tests.integration.cartography.intel.aws.common import create_test_account
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_ACCOUNT_ID = "000000000000"
OTHER_ACCOUNT_ID = "222222222222"
TEST_REGION = "us-east-1"
TEST_UPDATE_TAG = 123456789
TEST_NAME_SERVER = "ec2-1-2-3-4.us-east-2.compute.amazonaws.com"


def _ensure_local_neo4j_has_test_ec2_records(neo4j_session):
    cartography.intel.aws.ec2.load_balancer_v2s.load_load_balancer_v2s(
        neo4j_session,
        LOAD_BALANCER_DATA,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )


@patch.object(
    cartography.intel.aws.route53,
    "get_zones",
    return_value=GET_ZONES_SAMPLE_RESPONSE,
)
def test_sync_route53(mock_get_zones, neo4j_session):
    """
    Test that Route53 sync correctly creates DNS zones, records, and relationships
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _ensure_local_neo4j_has_test_ec2_records(neo4j_session)

    # Create IP nodes that DNS records will point to
    neo4j_session.run(
        """
        UNWIND $ip_addresses as ip
        MERGE (ip_node:Ip{id: ip})
        ON CREATE SET ip_node.firstseen = timestamp(), ip_node.ip = ip
        SET ip_node.lastupdated = $update_tag
        """,
        ip_addresses=["1.2.3.4", "5.6.7.8", "9.10.11.12", "2001:db8::1", "2001:db8::2"],
        update_tag=TEST_UPDATE_TAG,
    )

    # Act
    sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_nodes(
        neo4j_session, "AWSDNSZone", ["zoneid", "name", "privatezone"]
    ) == {
        ("/hostedzone/HOSTED_ZONE", "example.com", False),
    }, "DNS Zones don't exist"

    assert check_nodes(neo4j_session, "AWSDNSZone", ["zoneid", "name"]) == {
        ("/hostedzone/HOSTED_ZONE", "example.com"),
    }, "DNS Zones don't exist"

    assert check_nodes(neo4j_session, "AWSDNSRecord", ["id", "name", "type"]) == {
        ("/hostedzone/HOSTED_ZONE/example.com/A", "example.com", "A"),
        ("/hostedzone/HOSTED_ZONE/ipv6.example.com/AAAA", "ipv6.example.com", "AAAA"),
        ("/hostedzone/HOSTED_ZONE/example.com/NS", "example.com", "NS"),
        (
            "/hostedzone/HOSTED_ZONE/_b6e76e6a1b6853211abcdef123454.example.com/CNAME",
            "_b6e76e6a1b6853211abcdef123454.example.com",
            "CNAME",
        ),
        (
            "/hostedzone/HOSTED_ZONE/elbv2.example.com/ALIAS",
            "elbv2.example.com",
            "ALIAS",
        ),
        (
            "/hostedzone/HOSTED_ZONE/aliasv6.example.com/ALIAS_AAAA",
            "aliasv6.example.com",
            "ALIAS",
        ),
        (
            "/hostedzone/HOSTED_ZONE/www.example.com/WEIGHTED_CNAME",
            "www.example.com",
            "CNAME",
        ),
        (
            "/hostedzone/HOSTED_ZONE/_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws/A",
            "_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws",
            "A",
        ),
        (
            "/hostedzone/HOSTED_ZONE/hello.what.example.com/A",
            "hello.what.example.com",
            "A",
        ),
    }, "DNS records don't exist"

    # DNS zones -- AWS account
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSDNSZone",
        "zoneid",
        "RESOURCE",
        rel_direction_right=True,
    ) == {
        (TEST_ACCOUNT_ID, "/hostedzone/HOSTED_ZONE")
    }, "DNS zones aren't connected to AWS account"

    # DNS zones -- AWS account
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSDNSZone",
        "zoneid",
        "MEMBER_OF_DNS_ZONE",
        rel_direction_right=True,
    ) == {
        ("/hostedzone/HOSTED_ZONE/example.com/A", "/hostedzone/HOSTED_ZONE"),
        ("/hostedzone/HOSTED_ZONE/example.com/NS", "/hostedzone/HOSTED_ZONE"),
        (
            "/hostedzone/HOSTED_ZONE/_b6e76e6a1b6853211abcdef123454.example.com/CNAME",
            "/hostedzone/HOSTED_ZONE",
        ),
        ("/hostedzone/HOSTED_ZONE/elbv2.example.com/ALIAS", "/hostedzone/HOSTED_ZONE"),
        (
            "/hostedzone/HOSTED_ZONE/aliasv6.example.com/ALIAS_AAAA",
            "/hostedzone/HOSTED_ZONE",
        ),
        (
            "/hostedzone/HOSTED_ZONE/www.example.com/WEIGHTED_CNAME",
            "/hostedzone/HOSTED_ZONE",
        ),
        (
            "/hostedzone/HOSTED_ZONE/_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws/A",
            "/hostedzone/HOSTED_ZONE",
        ),
        (
            "/hostedzone/HOSTED_ZONE/hello.what.example.com/A",
            "/hostedzone/HOSTED_ZONE",
        ),
        ("/hostedzone/HOSTED_ZONE/ipv6.example.com/AAAA", "/hostedzone/HOSTED_ZONE"),
    }, "DNS records aren't connected to DNS zones"

    assert check_nodes(neo4j_session, "AWSNameServer", ["id", "name", "zoneid"]) == {
        (f"{TEST_ACCOUNT_ID}/{TEST_NAME_SERVER}", TEST_NAME_SERVER, None),
    }, "Name servers don't exist, or store one zone's ID"

    # DNS records -- Name servers
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSNameServer",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "/hostedzone/HOSTED_ZONE/example.com/NS",
            f"{TEST_ACCOUNT_ID}/{TEST_NAME_SERVER}",
        ),
    }, "DNS records don't point to name servers"

    # DNS zones -- Name servers
    assert check_rels(
        neo4j_session,
        "AWSDNSZone",
        "zoneid",
        "AWSNameServer",
        "id",
        "NAMESERVER",
        rel_direction_right=True,
    ) == {
        ("/hostedzone/HOSTED_ZONE", f"{TEST_ACCOUNT_ID}/{TEST_NAME_SERVER}"),
    }, "DNS zones don't point to name servers"

    # DNS records -- DNS records
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSDNSRecord",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "/hostedzone/HOSTED_ZONE/_b6e76e6a1b6853211abcdef123454.example.com/CNAME",
            "/hostedzone/HOSTED_ZONE/_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws/A",
        ),
        (
            "/hostedzone/HOSTED_ZONE/www.example.com/WEIGHTED_CNAME",
            "/hostedzone/HOSTED_ZONE/hello.what.example.com/A",
        ),
    }, "DNS records don't point to other DNS records"

    # DNS records -- IP addresses
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "Ip",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        ("/hostedzone/HOSTED_ZONE/example.com/A", "1.2.3.4"),
        (
            "/hostedzone/HOSTED_ZONE/_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws/A",
            "5.6.7.8",
        ),
        ("/hostedzone/HOSTED_ZONE/hello.what.example.com/A", "9.10.11.12"),
        ("/hostedzone/HOSTED_ZONE/ipv6.example.com/AAAA", "2001:db8::1"),
        ("/hostedzone/HOSTED_ZONE/ipv6.example.com/AAAA", "2001:db8::2"),
    }, "DNS records don't point to IP addresses"


@patch.object(
    cartography.intel.aws.route53,
    "get_zones",
    return_value=GET_ZONES_SAMPLE_RESPONSE,
)
def test_sync_route53_with_existing_resources(mock_get_zones, neo4j_session):
    """
    Test that Route53 sync correctly links DNS records to existing AWS resources
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Pre-create some AWS resources that DNS records might point to
    neo4j_session.run(
        """
        MERGE (lb:AWSLoadBalancerV2 {id: "myawesomeloadbalancer.amazonaws.com", dnsname: "myawesomeloadbalancer.amazonaws.com"})
        SET lb.lastupdated = $update_tag
        """,
        update_tag=TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        """
        MERGE (ec2:AWSEC2Instance {id: "i-1234567890abcdef0", publicdnsname: "hello.what.example.com"})
        SET ec2.lastupdated = $update_tag
        """,
        update_tag=TEST_UPDATE_TAG,
    )

    # Act
    sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    # DNS records -- AWSLoadBalancerV2
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSLoadBalancerV2",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "/hostedzone/HOSTED_ZONE/elbv2.example.com/ALIAS",
            "myawesomeloadbalancer.amazonaws.com",
        ),
    }, "DNS records don't point to AWSLoadBalancerV2"

    # DNS records -- EC2 instances
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSEC2Instance",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "/hostedzone/HOSTED_ZONE/www.example.com/WEIGHTED_CNAME",
            "i-1234567890abcdef0",
        ),
    }, "DNS records don't point to EC2 instances"


@patch.object(
    cartography.intel.aws.route53,
    "get_zones",
    return_value=GET_ZONES_SAMPLE_RESPONSE,
)
def test_sync_route53_cleanup(mock_get_zones, neo4j_session):
    """
    Test that Route53 sync properly cleans up stale data
    """
    # Arrange
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Pre-create some stale DNS records with old update tag
    neo4j_session.run(
        """
        MERGE (record:AWSDNSRecord {id: "stale-record", name: "stale.example.com", lastupdated: 999999})
        MERGE (zone:AWSDNSZone {zoneid: "/hostedzone/HOSTED_ZONE", lastupdated: 999999})
        MERGE (account:AWSAccount {id: $account_id, lastupdated: $update_tag})
        MERGE (record)-[:MEMBER_OF_DNS_ZONE]->(zone)
        MERGE (record)<-[:RESOURCE]-(account)
        MERGE (account)-[:RESOURCE]->(zone)
        """,
        account_id=TEST_ACCOUNT_ID,
        update_tag=TEST_UPDATE_TAG,
    )

    # Act - Run sync with new update tag
    sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert - Stale record should be cleaned up (not present)
    assert check_nodes(neo4j_session, "AWSDNSRecord", ["id"]) == {
        ("/hostedzone/HOSTED_ZONE/example.com/A",),
        ("/hostedzone/HOSTED_ZONE/ipv6.example.com/AAAA",),
        ("/hostedzone/HOSTED_ZONE/example.com/NS",),
        ("/hostedzone/HOSTED_ZONE/_b6e76e6a1b6853211abcdef123454.example.com/CNAME",),
        ("/hostedzone/HOSTED_ZONE/elbv2.example.com/ALIAS",),
        ("/hostedzone/HOSTED_ZONE/aliasv6.example.com/ALIAS_AAAA",),
        ("/hostedzone/HOSTED_ZONE/www.example.com/WEIGHTED_CNAME",),
        (
            "/hostedzone/HOSTED_ZONE/_1f9ee9f5c4304947879ee77d0a995cc9.something.something.aws/A",
        ),
        ("/hostedzone/HOSTED_ZONE/hello.what.example.com/A",),
    }


def test_sync_route53_sub_zones(neo4j_session):
    """
    Test that Route53 sync links a parent zone to a sub zone that another AWS account
    holds, although each account holds its own node for the shared name server
    """
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    parent_zone, sub_zone = GET_ZONES_WITH_SUBZONE
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    create_test_account(neo4j_session, OTHER_ACCOUNT_ID, TEST_UPDATE_TAG)
    _sync_zones(neo4j_session, [sub_zone], TEST_UPDATE_TAG, OTHER_ACCOUNT_ID)

    # Act
    _sync_zones(neo4j_session, [parent_zone], TEST_UPDATE_TAG)

    # Assert - Sub-zone relationship should be created
    expected_rels = {
        ("/hostedzone/PARENT_ZONE", "/hostedzone/SUB_ZONE"),
    }
    actual_rels = check_rels(
        neo4j_session,
        "AWSDNSZone",
        "zoneid",
        "AWSDNSZone",
        "zoneid",
        "SUBZONE",
        rel_direction_right=True,
    )
    assert actual_rels == expected_rels, "Sub-zone relationship should be created"


@patch.object(
    cartography.intel.aws.route53,
    "get_zones",
    return_value=GET_ZONES_MIXED_CASE_ALIAS_RESPONSE,
)
def test_sync_route53_links_alias_to_mixed_case_load_balancer(
    mock_get_zones, neo4j_session
):
    """
    Route53 lowercases alias targets while the ELBv2 API preserves the load balancer name's
    case in DNSName, so both sides are lowercased at ingestion for the equality matcher.
    The load balancer is loaded through its real loader rather than a hand-written MERGE so
    the normalization is actually exercised.
    """
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    boto3_session = MagicMock()
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    cartography.intel.aws.ec2.load_balancer_v2s.load_load_balancer_v2s(
        neo4j_session,
        MIXED_CASE_LOAD_BALANCER_V2_DATA,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    # Act
    sync(
        neo4j_session,
        boto3_session,
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_rels(
        neo4j_session,
        "AWSDNSRecord",
        "id",
        "AWSLoadBalancerV2",
        "id",
        "DNS_POINTS_TO",
        rel_direction_right=True,
    ) == {
        (
            "/hostedzone/MIXED_CASE_ZONE/mixed.example.com/ALIAS",
            MIXED_CASE_LB_DNS_NAME,
        ),
    }


@patch.object(
    cartography.intel.aws.route53,
    "get_zones",
    return_value=GET_ZONES_WILDCARD_RESPONSE,
)
def test_sync_route53_decodes_wildcard_escapes_for_ontology(
    mock_get_zones, neo4j_session
):
    """
    Route53 returns `*` as `\\052`. The record keeps the raw name and id, while the ontology
    fields use the decoded name so a wildcard matches the same name from other providers.
    """
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    sync(
        neo4j_session,
        MagicMock(),
        [TEST_REGION],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    # Assert
    assert check_nodes(
        neo4j_session,
        "AWSDNSRecord",
        ["id", "name", "value", "_ont_name", "_ont_target_hostname"],
    ) == {
        (
            "/hostedzone/WILDCARD_ZONE/\\052.example.com/CNAME",
            "\\052.example.com",
            "ingress.example.net",
            "*.example.com",
            "ingress.example.net",
        ),
        (
            "/hostedzone/WILDCARD_ZONE/\\052.apps.example.com/ALIAS",
            "\\052.apps.example.com",
            "\\052.endpoint.example.net",
            "*.apps.example.com",
            "*.endpoint.example.net",
        ),
        (
            "/hostedzone/WILDCARD_ZONE/\\052.static.example.com/A",
            "\\052.static.example.com",
            "192.0.2.20",
            "*.static.example.com",
            None,
        ),
    }


SHARED_NAME_SERVER = "ns-1536.awsdns-00.co.uk"


def _zone_delegated_to(zone_id, name, name_servers):
    return (
        {
            "CallerReference": f"{name}-reference",
            "Config": {"PrivateZone": False},
            "Id": zone_id,
            "Name": f"{name}.",
            "ResourceRecordSetCount": 1,
        },
        [
            {
                "Name": f"{name}.",
                "ResourceRecords": [{"Value": f"{server}."} for server in name_servers],
                "TTL": 172800,
                "Type": "NS",
            },
        ],
    )


def _sync_zones(neo4j_session, zones, update_tag, account_id=TEST_ACCOUNT_ID):
    with patch.object(cartography.intel.aws.route53, "get_zones", return_value=zones):
        sync(
            neo4j_session,
            MagicMock(),
            [TEST_REGION],
            account_id,
            update_tag,
            {"UPDATE_TAG": update_tag, "AWS_ID": account_id},
        )


def _zones_using(neo4j_session, name_server):
    return set(
        neo4j_session.run(
            """
            MATCH (z:AWSDNSZone)-[:NAMESERVER]->(:AWSNameServer{name: $name_server})
            RETURN z.zoneid
            """,
            name_server=name_server,
        ).value()
    )


def test_zones_that_share_a_name_server_each_link_to_it(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)

    # Act
    _sync_zones(
        neo4j_session,
        [
            _zone_delegated_to(
                "/hostedzone/ZONE_A", "a.example.net", [SHARED_NAME_SERVER]
            ),
            _zone_delegated_to(
                "/hostedzone/ZONE_B", "b.example.net", [SHARED_NAME_SERVER]
            ),
        ],
        TEST_UPDATE_TAG,
    )

    # Assert
    assert _zones_using(neo4j_session, SHARED_NAME_SERVER) == {
        "/hostedzone/ZONE_A",
        "/hostedzone/ZONE_B",
    }
    assert check_nodes(neo4j_session, "AWSNameServer", ["id", "zoneid"]) == {
        (f"{TEST_ACCOUNT_ID}/{SHARED_NAME_SERVER}", None),
    }


def test_deleting_one_zone_keeps_the_name_server_of_the_other(neo4j_session):
    # Arrange
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    zone_a = _zone_delegated_to(
        "/hostedzone/ZONE_A", "a.example.net", [SHARED_NAME_SERVER]
    )
    zone_b = _zone_delegated_to(
        "/hostedzone/ZONE_B", "b.example.net", [SHARED_NAME_SERVER]
    )
    _sync_zones(neo4j_session, [zone_a, zone_b], TEST_UPDATE_TAG)

    # Act
    _sync_zones(neo4j_session, [zone_a], TEST_UPDATE_TAG + 1)

    # Assert
    assert _zones_using(neo4j_session, SHARED_NAME_SERVER) == {"/hostedzone/ZONE_A"}


def test_an_account_that_drops_a_name_server_keeps_it_for_another_account(
    neo4j_session,
):
    # Arrange: AWS reuses delegation-set name servers across accounts, and each account
    # syncs with its own update tag.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, 1)
    create_test_account(neo4j_session, OTHER_ACCOUNT_ID, 2)
    _sync_zones(
        neo4j_session,
        [
            _zone_delegated_to(
                "/hostedzone/ACCT_A", "a.example.net", [SHARED_NAME_SERVER]
            )
        ],
        1,
    )
    _sync_zones(
        neo4j_session,
        [
            _zone_delegated_to(
                "/hostedzone/ACCT_B", "b.example.net", [SHARED_NAME_SERVER]
            )
        ],
        2,
        OTHER_ACCOUNT_ID,
    )

    # Act
    _sync_zones(neo4j_session, [], 3)

    # Assert
    assert _zones_using(neo4j_session, SHARED_NAME_SERVER) == {"/hostedzone/ACCT_B"}
    assert check_rels(
        neo4j_session,
        "AWSAccount",
        "id",
        "AWSNameServer",
        "id",
        "RESOURCE",
        rel_direction_right=True,
    ) == {(OTHER_ACCOUNT_ID, f"{OTHER_ACCOUNT_ID}/{SHARED_NAME_SERVER}")}


def test_aws_analysis_removes_the_zoneid_an_older_version_stored(neo4j_session):
    # Arrange: an older version stored one zone's ID on each name server.
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    create_test_account(neo4j_session, TEST_ACCOUNT_ID, TEST_UPDATE_TAG)
    _sync_zones(
        neo4j_session,
        [
            _zone_delegated_to(
                "/hostedzone/ZONE_A", "a.example.net", [SHARED_NAME_SERVER]
            )
        ],
        TEST_UPDATE_TAG,
    )
    neo4j_session.run(
        "MATCH (ns:AWSNameServer{name: $name}) SET ns.zoneid = '/hostedzone/OTHER_ZONE'",
        name=SHARED_NAME_SERVER,
    )

    # Act
    cartography.intel.aws._perform_aws_analysis(
        ["route53"],
        neo4j_session,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    # Assert
    assert check_nodes(neo4j_session, "AWSNameServer", ["id", "zoneid"]) == {
        (f"{TEST_ACCOUNT_ID}/{SHARED_NAME_SERVER}", None),
    }
