from unittest.mock import MagicMock

from botocore.exceptions import ClientError

import cartography.intel.aws.ec2.vpc_peerings
import tests.data.aws.ec2.vpc_peerings

TEST_ACCOUNT_ID = "000000000000"
TEST_REGION = "eu-north-1"
TEST_UPDATE_TAG = 123456789


def test_load_vpc_peerings(neo4j_session):
    data = tests.data.aws.ec2.vpc_peerings.DESCRIBE_VPC_PEERINGS
    vpc_peerings, accepter_cidrs, requester_cidrs, vpc_nodes = (
        cartography.intel.aws.ec2.vpc_peerings.transform_vpc_peering_data(
            data,
        )
    )
    aws_accounts = (
        cartography.intel.aws.ec2.vpc_peerings.transform_aws_accounts_from_vpc_peering(
            data,
        )
    )

    cartography.intel.aws.ec2.vpc_peerings.load_aws_accounts_from_vpc_peering(
        neo4j_session,
        aws_accounts,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        vpc_nodes,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_accepter_cidrs(
        neo4j_session,
        accepter_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_requester_cidrs(
        neo4j_session,
        requester_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_peerings(
        neo4j_session,
        vpc_peerings,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        "pcx-09969456d9ec69ab6",
    }

    nodes = neo4j_session.run(
        """
        MATCH (pcx:AWSPeeringConnection) RETURN pcx.id;
        """,
    )
    actual_nodes = {n["pcx.id"] for n in nodes}

    assert actual_nodes == expected_nodes


def test_vpc_peering_relationships_vpc(neo4j_session):
    data = tests.data.aws.ec2.vpc_peerings.DESCRIBE_VPC_PEERINGS
    vpc_peerings, accepter_cidrs, requester_cidrs, vpc_nodes = (
        cartography.intel.aws.ec2.vpc_peerings.transform_vpc_peering_data(
            data,
        )
    )
    aws_accounts = (
        cartography.intel.aws.ec2.vpc_peerings.transform_aws_accounts_from_vpc_peering(
            data,
        )
    )

    cartography.intel.aws.ec2.vpc_peerings.load_aws_accounts_from_vpc_peering(
        neo4j_session,
        aws_accounts,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        vpc_nodes,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_accepter_cidrs(
        neo4j_session,
        accepter_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_requester_cidrs(
        neo4j_session,
        requester_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_peerings(
        neo4j_session,
        vpc_peerings,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        (
            "vpc-055d355d6d2e498fa",
            "pcx-09969456d9ec69ab6",
            "vpc-0015dc961e537676a",
        ),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH
        (rvpc:AWSVpc)-[:REQUESTER_VPC]-(pcx:AWSPeeringConnection)-[:ACCEPTER_VPC]-(avpc:AWSVpc)
        RETURN rvpc.id, pcx.id, avpc.id;
        """,
    )
    actual = {(r["rvpc.id"], r["pcx.id"], r["avpc.id"]) for r in result}

    assert actual == expected_nodes


def test_vpc_peering_relationships_cidr(neo4j_session):
    data = tests.data.aws.ec2.vpc_peerings.DESCRIBE_VPC_PEERINGS
    vpc_peerings, accepter_cidrs, requester_cidrs, vpc_nodes = (
        cartography.intel.aws.ec2.vpc_peerings.transform_vpc_peering_data(
            data,
        )
    )
    aws_accounts = (
        cartography.intel.aws.ec2.vpc_peerings.transform_aws_accounts_from_vpc_peering(
            data,
        )
    )

    cartography.intel.aws.ec2.vpc_peerings.load_aws_accounts_from_vpc_peering(
        neo4j_session,
        aws_accounts,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        vpc_nodes,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_accepter_cidrs(
        neo4j_session,
        accepter_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_requester_cidrs(
        neo4j_session,
        requester_cidrs,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_peerings(
        neo4j_session,
        vpc_peerings,
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    expected_nodes = {
        (
            "vpc-055d355d6d2e498fa|10.1.0.0/16",
            "pcx-09969456d9ec69ab6",
            "vpc-0015dc961e537676a|10.0.0.0/16",
        ),
    }

    # Fetch relationships
    result = neo4j_session.run(
        """
        MATCH
        (r:AWSIpv4CidrBlock)-[:REQUESTER_CIDR]-(p:AWSPeeringConnection)-[]-(a:AWSIpv4CidrBlock)
        RETURN r.id, p.id, a.id;
        """,
    )
    actual = {(r["r.id"], r["p.id"], r["a.id"]) for r in result}

    assert actual == expected_nodes


def test_peering_sync_preserves_real_vpc_properties(neo4j_session):
    """The peering API has no VPC detail, so it must not null what the VPC sync wrote.

    Peering data yields VPCs with PrimaryCIDRBlock and State of None. Writing those over a VPC
    the EC2 VPC sync already described erased its real values, which also made rules filtering
    on primary_cidr_block silently drop the VPC.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )

    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        MERGE (v:AWSVpc {id: 'vpc-real'})
        SET v.primary_cidr_block = '10.0.0.0/16', v.state = 'available'
        MERGE (a)-[:RESOURCE]->(v)
        """,
        account_id=TEST_ACCOUNT_ID,
    )

    # A peering-only VPC the graph has not seen before.
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        [
            {
                "VpcId": "vpc-real",
                "PrimaryCIDRBlock": None,
                "InstanceTenancy": None,
                "State": None,
                "IsDefault": None,
                "DhcpOptionsId": None,
                "AccountId": TEST_ACCOUNT_ID,
            },
            {
                "VpcId": "vpc-peer-only",
                "PrimaryCIDRBlock": None,
                "InstanceTenancy": None,
                "State": None,
                "IsDefault": None,
                "DhcpOptionsId": None,
                "AccountId": TEST_ACCOUNT_ID,
            },
        ],
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    real = neo4j_session.run(
        "MATCH (v:AWSVpc {id: 'vpc-real'}) "
        "RETURN v.primary_cidr_block AS cidr, v.state AS state",
    ).single()
    assert real["cidr"] == "10.0.0.0/16"
    assert real["state"] == "available"

    # The unknown VPC is created, carries the schema completeness, and is linked to the account.
    peer = neo4j_session.run(
        "MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc {id: 'vpc-peer-only'}) "
        "RETURN v.lastupdated AS lastupdated, labels(v) AS labels",
        account_id=TEST_ACCOUNT_ID,
    ).single()
    assert peer is not None
    assert peer["lastupdated"] == TEST_UPDATE_TAG
    assert "VirtualNetwork" in peer["labels"]


def test_peering_cleanup_keeps_populated_vpcs(neo4j_session):
    """Cleanup must never delete a VPC that carries real data, even if flagged."""
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        """
        CREATE (:AWSAccount {id: $account_id})
        """,
        account_id=TEST_ACCOUNT_ID,
    )
    # A stale, flagged placeholder: disposable.
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        CREATE (a)-[:RESOURCE]->(:AWSVpc {
            id: 'vpc-stale-placeholder',
            _created_by_peering_sync: true,
            lastupdated: 1
        })
        """,
        account_id=TEST_ACCOUNT_ID,
    )
    # A flagged node that holds real data: must survive.
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        CREATE (a)-[:RESOURCE]->(:AWSVpc {
            id: 'vpc-populated',
            _created_by_peering_sync: true,
            primary_cidr_block: '10.1.0.0/16',
            lastupdated: 1
        })
        """,
        account_id=TEST_ACCOUNT_ID,
    )

    cartography.intel.aws.ec2.vpc_peerings.cleanup_vpc_peerings(
        neo4j_session,
        {
            "UPDATE_TAG": TEST_UPDATE_TAG + 1,
            "AWS_ID": TEST_ACCOUNT_ID,
        },
        TEST_ACCOUNT_ID,
    )

    remaining = {
        r["id"] for r in neo4j_session.run("MATCH (v:AWSVpc) RETURN v.id AS id")
    }
    assert remaining == {"vpc-populated"}


def test_peering_cleanup_is_scoped_to_the_synced_account(neo4j_session):
    """Account A's cleanup must not delete account B's placeholders.

    The peering sync runs per account and a placeholder belongs to whichever
    account saw the peering first, so an unscoped delete removes another
    account's nodes whenever that account was not synced this cycle.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    other_account_id = "111111111111"
    neo4j_session.run(
        """
        CREATE (:AWSAccount {id: $account_id})
        CREATE (:AWSAccount {id: $other_account_id})
        """,
        account_id=TEST_ACCOUNT_ID,
        other_account_id=other_account_id,
    )
    for owner, vpc_id in (
        (TEST_ACCOUNT_ID, "vpc-mine-stale"),
        (other_account_id, "vpc-theirs-stale"),
    ):
        neo4j_session.run(
            """
            MATCH (a:AWSAccount {id: $account_id})
            CREATE (a)-[:RESOURCE]->(:AWSVpc {
                id: $vpc_id,
                _created_by_peering_sync: true,
                lastupdated: 1
            })
            """,
            account_id=owner,
            vpc_id=vpc_id,
        )

    cartography.intel.aws.ec2.vpc_peerings.cleanup_vpc_peerings(
        neo4j_session,
        {
            "UPDATE_TAG": TEST_UPDATE_TAG + 1,
            "AWS_ID": TEST_ACCOUNT_ID,
        },
        TEST_ACCOUNT_ID,
    )

    remaining = {
        r["id"] for r in neo4j_session.run("MATCH (v:AWSVpc) RETURN v.id AS id")
    }
    assert remaining == {"vpc-theirs-stale"}


def test_peering_cleanup_deletes_placeholder_carrying_a_higher_tag(neo4j_session):
    """UPDATE_TAG is not monotonic, so staleness cannot be expressed with `<`.

    A placeholder whose tag is higher than this run's still has to be deleted;
    comparing with `<` would leak it forever.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        CREATE (a)-[:RESOURCE]->(:AWSVpc {
            id: 'vpc-future-tag',
            _created_by_peering_sync: true,
            lastupdated: $future_tag
        })
        """,
        account_id=TEST_ACCOUNT_ID,
        future_tag=TEST_UPDATE_TAG + 1000,
    )

    cartography.intel.aws.ec2.vpc_peerings.cleanup_vpc_peerings(
        neo4j_session,
        {
            "UPDATE_TAG": TEST_UPDATE_TAG,
            "AWS_ID": TEST_ACCOUNT_ID,
        },
        TEST_ACCOUNT_ID,
    )

    remaining = {
        r["id"] for r in neo4j_session.run("MATCH (v:AWSVpc) RETURN v.id AS id")
    }
    assert remaining == set()


def test_load_vpc_nodes_flags_the_placeholders_it_creates(neo4j_session):
    """The cleanup deletes on the flag, so the loader has to set it.

    Nothing else asserts this: the cleanup tests write the flag into their own
    fixtures, so a regression that dropped the SET would leave every test green.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )
    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        [{"VpcId": "vpc-peer-only", "AccountId": TEST_ACCOUNT_ID}],
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    record = neo4j_session.run(
        "MATCH (v:AWSVpc {id: 'vpc-peer-only'}) "
        "RETURN v._created_by_peering_sync AS flagged, v.lastupdated AS lastupdated"
    ).single()
    assert record["flagged"] is True
    assert record["lastupdated"] == TEST_UPDATE_TAG


def test_load_vpc_nodes_links_an_existing_unlinked_vpc_without_reloading_it(
    neo4j_session,
):
    """A VPC present without the account edge only gains the edge.

    The same peering appears in both accounts' scans and whichever is synced
    first records the owner it can see, leaving the other account unlinked.
    Reloading the node would overwrite the real values with the peering
    payload's nulls, so only the relationship may be written.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )
    # Written by the EC2 VPC sync for a different account, with real data and no
    # edge to the account being synced here.
    neo4j_session.run(
        """
        CREATE (:AWSVpc {
            id: 'vpc-unlinked',
            primary_cidr_block: '10.9.0.0/16',
            state: 'available',
            lastupdated: 1
        })
        """,
    )

    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        [{"VpcId": "vpc-unlinked", "AccountId": TEST_ACCOUNT_ID}],
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    record = neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})-[r:RESOURCE]->(v:AWSVpc {id: 'vpc-unlinked'})
        RETURN v.primary_cidr_block AS cidr, v.state AS state,
               v.lastupdated AS lastupdated, r.lastupdated AS rel_lastupdated
        """,
        account_id=TEST_ACCOUNT_ID,
    ).single()
    assert record is not None, "the account edge must be created"
    assert record["cidr"] == "10.9.0.0/16", "real values must survive"
    assert record["state"] == "available"
    assert record["lastupdated"] == 1, "the node itself must not be reloaded"
    assert record["rel_lastupdated"] == TEST_UPDATE_TAG


def test_load_vpc_nodes_refreshes_the_tag_on_placeholders_it_keeps(neo4j_session):
    """A placeholder that is not reloaded keeps its old tag and would be deleted."""
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )
    # Created by an earlier cycle: flagged, empty, stale.
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        CREATE (a)-[:RESOURCE]->(:AWSVpc {
            id: 'vpc-peer-only',
            _created_by_peering_sync: true,
            lastupdated: 1
        })
        """,
        account_id=TEST_ACCOUNT_ID,
    )

    cartography.intel.aws.ec2.vpc_peerings.load_vpc_nodes(
        neo4j_session,
        [{"VpcId": "vpc-peer-only", "AccountId": TEST_ACCOUNT_ID}],
        TEST_REGION,
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
    )

    record = neo4j_session.run(
        "MATCH (v:AWSVpc {id: 'vpc-peer-only'}) RETURN v.lastupdated AS lastupdated"
    ).single()
    assert record["lastupdated"] == TEST_UPDATE_TAG


def test_sync_skips_cleanup_when_a_region_cannot_be_read(neo4j_session):
    """A region that denies access must not cost that region its placeholders.

    ``aws_handle_regions`` turns an access denial into an empty list, which is
    indistinguishable from a region with no peerings. Cleaning up on that
    would delete placeholders that are still valid, so the sync has to skip
    cleanup whenever any region could not be read.
    """
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AWSAccount {id: $account_id})",
        account_id=TEST_ACCOUNT_ID,
    )
    neo4j_session.run(
        """
        MATCH (a:AWSAccount {id: $account_id})
        CREATE (a)-[:RESOURCE]->(:AWSVpc {
            id: 'vpc-in-unreadable-region',
            _created_by_peering_sync: true,
            lastupdated: 1
        })
        """,
        account_id=TEST_ACCOUNT_ID,
    )

    session = MagicMock()
    paginator = session.client.return_value.get_paginator.return_value
    paginator.paginate.side_effect = [
        ClientError(
            {"Error": {"Code": "UnauthorizedOperation", "Message": "denied"}},
            "DescribeVpcPeeringConnections",
        ),
        [
            {"VpcPeeringConnections": []},
            {
                "VpcPeeringConnections": tests.data.aws.ec2.vpc_peerings.DESCRIBE_VPC_PEERINGS
            },
        ],
    ]

    # Act
    cartography.intel.aws.ec2.vpc_peerings.sync_vpc_peerings(
        neo4j_session,
        session,
        ["eu-north-1", "eu-west-1"],
        TEST_ACCOUNT_ID,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG, "AWS_ID": TEST_ACCOUNT_ID},
    )

    remaining = {
        r["id"] for r in neo4j_session.run("MATCH (v:AWSVpc) RETURN v.id AS id")
    }
    # Assert
    assert "vpc-in-unreadable-region" in remaining
    assert (
        tests.data.aws.ec2.vpc_peerings.DESCRIBE_VPC_PEERINGS[0]["RequesterVpcInfo"][
            "VpcId"
        ]
        in remaining
    )
    assert paginator.paginate.call_count == 2
