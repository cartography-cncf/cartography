import logging
from functools import wraps
from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Set
from typing import Tuple

import boto3
import neo4j
from botocore.exceptions import ClientError
from botocore.exceptions import ConnectionClosedError
from botocore.exceptions import ConnectTimeoutError
from botocore.exceptions import EndpointConnectionError
from botocore.exceptions import ReadTimeoutError
from botocore.parsers import ResponseParserError

from cartography.client.core.tx import load
from cartography.graph.job import GraphJob
from cartography.graph.statement import GraphStatement
from cartography.intel.aws.util.botocore_config import create_boto3_client
from cartography.intel.aws.util.botocore_config import get_botocore_config
from cartography.models.aws.ec2.vpc import AWSVpcSchema
from cartography.models.aws.ec2.vpc_cidr import AWSIPv4CidrBlockSchema
from cartography.models.aws.ec2.vpc_peering import AWSAccountVPCPeeringSchema
from cartography.models.aws.ec2.vpc_peering import AWSPeeringConnectionSchema
from cartography.util import is_aws_region_skippable_client_error
from cartography.util import timeit

logger = logging.getLogger(__name__)


class VpcPeeringRegionSkipped(Exception):
    """A region could not be read, so its absence from this cycle proves nothing."""


def vpc_peerings_handle_regions(
    func: Callable[..., List[Dict]],
) -> Callable[..., List[Dict]]:
    """
    Get VPC peering data for one region, distinguishing a region that is empty
    from a region that could not be read.

    ``aws_handle_regions`` returns ``[]`` for a region that denies access or does
    not support the call, which is indistinguishable from a region with no
    peering connections. The cleanup below deletes placeholders the fetch did not
    return, so that ambiguity would delete real data for a region that was
    merely unreadable. Raise instead, and let the caller decide.
    """

    @wraps(func)
    def inner_function(*args: Any, **kwargs: Any) -> List[Dict]:
        try:
            return func(*args, **kwargs)
        except ClientError as error:
            if is_aws_region_skippable_client_error(error):
                raise VpcPeeringRegionSkipped(
                    f"VPC peering data unavailable in this region: "
                    f"{error.response.get('Error', {}).get('Message')}"
                ) from error
            raise
        except (
            ConnectionClosedError,
            ConnectTimeoutError,
            EndpointConnectionError,
            ReadTimeoutError,
            ResponseParserError,
        ) as error:
            raise VpcPeeringRegionSkipped(
                f"Transient VPC peering endpoint failure: {type(error).__name__}"
            ) from error

    return inner_function


@timeit
@vpc_peerings_handle_regions
def get_vpc_peerings_data(
    boto3_session: boto3.session.Session,
    region: str,
) -> List[Dict]:
    client = create_boto3_client(
        boto3_session,
        "ec2",
        region_name=region,
        config=get_botocore_config(),
    )
    paginator = client.get_paginator("describe_vpc_peering_connections")
    return [
        peering
        for page in paginator.paginate()
        for peering in page["VpcPeeringConnections"]
    ]


@timeit
def transform_vpc_peering_data(
    vpc_peerings: List[Dict],
) -> Tuple[
    List[Dict[str, Any]],
    List[Dict[str, Any]],
    List[Dict[str, Any]],
    List[Dict[str, Any]],
]:
    transformed_peerings: List[Dict[str, Any]] = []
    accepter_cidr_blocks: List[Dict[str, Any]] = []
    requester_cidr_blocks: List[Dict[str, Any]] = []
    vpc_nodes: List[Dict[str, Any]] = []

    for peering in vpc_peerings:
        accepter_cidr_ids: List[str] = []
        for c_b in peering.get("AccepterVpcInfo", {}).get("CidrBlockSet", []):
            block_id = f"{peering.get('AccepterVpcInfo', {}).get('VpcId')}|{c_b.get('CidrBlock')}"
            accepter_cidr_blocks.append(
                {
                    "Id": block_id,
                    "VpcId": peering.get("AccepterVpcInfo", {}).get("VpcId"),
                    "AssociationId": c_b.get("AssociationId"),
                    "CidrBlock": c_b.get("CidrBlock"),
                    "BlockState": c_b.get("CidrBlockState", {}).get("State"),
                    "BlockStateMessage": c_b.get("CidrBlockState", {}).get(
                        "StatusMessage",
                    ),
                },
            )
            accepter_cidr_ids.append(block_id)

        requester_cidr_ids: List[str] = []
        for c_b in peering.get("RequesterVpcInfo", {}).get("CidrBlockSet", []):
            block_id = f"{peering.get('RequesterVpcInfo', {}).get('VpcId')}|{c_b.get('CidrBlock')}"
            requester_cidr_blocks.append(
                {
                    "Id": block_id,
                    "VpcId": peering.get("RequesterVpcInfo", {}).get("VpcId"),
                    "AssociationId": c_b.get("AssociationId"),
                    "CidrBlock": c_b.get("CidrBlock"),
                    "BlockState": c_b.get("CidrBlockState", {}).get("State"),
                    "BlockStateMessage": c_b.get("CidrBlockState", {}).get(
                        "StatusMessage",
                    ),
                },
            )
            requester_cidr_ids.append(block_id)

        # Create VPC nodes for accepter and requester VPCs
        accepter_vpc_id = peering.get("AccepterVpcInfo", {}).get("VpcId")
        accepter_owner_id = peering.get("AccepterVpcInfo", {}).get("OwnerId")
        if accepter_vpc_id:
            vpc_nodes.append(
                {
                    "VpcId": accepter_vpc_id,
                    "PrimaryCIDRBlock": None,  # VPCs from peering data don't have complete info
                    "InstanceTenancy": None,
                    "State": None,
                    "IsDefault": None,
                    "DhcpOptionsId": None,
                    "AccountId": accepter_owner_id,  # Account that owns this VPC
                }
            )

        requester_vpc_id = peering.get("RequesterVpcInfo", {}).get("VpcId")
        requester_owner_id = peering.get("RequesterVpcInfo", {}).get("OwnerId")
        if requester_vpc_id:
            vpc_nodes.append(
                {
                    "VpcId": requester_vpc_id,
                    "PrimaryCIDRBlock": None,  # VPCs from peering data don't have complete info
                    "InstanceTenancy": None,
                    "State": None,
                    "IsDefault": None,
                    "DhcpOptionsId": None,
                    "AccountId": requester_owner_id,  # Account that owns this VPC
                }
            )

        transformed_peerings.append(
            {
                "VpcPeeringConnectionId": peering.get("VpcPeeringConnectionId"),
                "AllowDnsResolutionFromRemoteVpc": peering.get(
                    "RequesterVpcInfo",
                    {},
                )
                .get("PeeringOptions", {})
                .get(
                    "AllowDnsResolutionFromRemoteVpc",
                ),
                "AllowEgressFromLocalClassicLinkToRemoteVpc": peering.get(
                    "RequesterVpcInfo",
                    {},
                )
                .get("PeeringOptions", {})
                .get(
                    "AllowEgressFromLocalClassicLinkToRemoteVpc",
                ),
                "AllowEgressFromLocalVpcToRemoteClassicLink": peering.get(
                    "RequesterVpcInfo",
                    {},
                )
                .get("PeeringOptions", {})
                .get(
                    "AllowEgressFromLocalVpcToRemoteClassicLink",
                ),
                "RequesterRegion": peering.get("RequesterVpcInfo", {}).get(
                    "Region",
                ),
                "AccepterRegion": peering.get("AccepterVpcInfo", {}).get(
                    "Region",
                ),
                "StatusCode": peering.get("Status", {}).get("Code"),
                "StatusMessage": peering.get("Status", {}).get("Message"),
                "AccepterVpcId": peering.get("AccepterVpcInfo", {}).get("VpcId"),
                "RequesterVpcId": peering.get("RequesterVpcInfo", {}).get(
                    "VpcId",
                ),
                "ACCEPTER_CIDR_BLOCK_IDS": accepter_cidr_ids,
                "REQUESTER_CIDR_BLOCK_IDS": requester_cidr_ids,
            },
        )

    return transformed_peerings, accepter_cidr_blocks, requester_cidr_blocks, vpc_nodes


@timeit
def transform_aws_accounts_from_vpc_peering(
    vpc_peerings: List[Dict],
) -> List[Dict[str, Any]]:
    """
    Transform VPC peering data to extract AWS account information.
    Creates composite AWS account nodes with context from VPC peering.
    """
    account_data: Dict[str, Dict[str, Any]] = {}

    for peering in vpc_peerings:
        # Extract accepter account
        accepter_owner_id = peering.get("AccepterVpcInfo", {}).get("OwnerId")
        if accepter_owner_id:
            account_data[accepter_owner_id] = {
                "id": accepter_owner_id,
            }

        # Extract requester account
        requester_owner_id = peering.get("RequesterVpcInfo", {}).get("OwnerId")
        if requester_owner_id:
            account_data[requester_owner_id] = {
                "id": requester_owner_id,
            }

    return list(account_data.values())


@timeit
def load_accepter_cidrs(
    neo4j_session: neo4j.Session,
    accepter_cidrs: List[Dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AWSIPv4CidrBlockSchema(),
        accepter_cidrs,
        lastupdated=update_tag,
    )


@timeit
def load_requester_cidrs(
    neo4j_session: neo4j.Session,
    requester_cidrs: List[Dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AWSIPv4CidrBlockSchema(),
        requester_cidrs,
        lastupdated=update_tag,
    )


@timeit
def load_aws_accounts_from_vpc_peering(
    neo4j_session: neo4j.Session,
    aws_accounts: List[Dict[str, Any]],
    update_tag: int,
) -> None:
    """
    Load AWS account nodes using the composite schema.
    This allows VPC peering data to provide additional context about AWS accounts.
    """
    load(
        neo4j_session,
        AWSAccountVPCPeeringSchema(),
        aws_accounts,
        lastupdated=update_tag,
    )


@timeit
def load_vpc_nodes(
    neo4j_session: neo4j.Session,
    vpc_nodes: List[Dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    # Group VPC nodes by their actual account ID
    vpc_nodes_by_account: Dict[str, List[Dict[str, Any]]] = {}
    for vpc in vpc_nodes:
        account_id = vpc.get(
            "AccountId", aws_account_id
        )  # Use VPC's own account or fallback
        if account_id not in vpc_nodes_by_account:
            vpc_nodes_by_account[account_id] = []
        vpc_nodes_by_account[account_id].append(vpc)

    # Load VPCs for each account separately
    for account_id, account_vpc_nodes in vpc_nodes_by_account.items():
        # Remove the AccountId field as it's not part of the VPC schema
        for vpc in account_vpc_nodes:
            vpc.pop("AccountId", None)

        # These nodes carry only what the peering API returns: PrimaryCIDRBlock and State are
        # None because peering data has no VPC detail. The ingestion query sets every property
        # unconditionally, so loading them all would overwrite the real values already written by
        # the EC2 VPC sync for any VPC appearing in both. Only the ids not already in the graph are
        # loaded, through the schema so they still get lastupdated, the ontology label and the
        # RESOURCE edge; existing nodes are left exactly as the VPC sync wrote them.
        vpc_ids = [vpc["VpcId"] for vpc in account_vpc_nodes if vpc.get("VpcId")]
        if not vpc_ids:
            continue

        # A VPC can already be in the graph without being linked to the account that owns it:
        # the same peering appears in both accounts' scans, and the side that is scanned first
        # records the owner it can see. Keying the skip on node existence alone would therefore
        # leave that account unlinked forever, so the two cases are separated - a node with no
        # edge to this account only gains the edge, a missing node is loaded through the schema.
        linked_vpc_ids = {
            record["id"]
            for record in neo4j_session.run(
                "UNWIND $vpc_ids AS vpc_id "
                "MATCH (:AWSAccount {id: $account_id})-[:RESOURCE]->(vpc:AWSVpc {id: vpc_id}) "
                "RETURN vpc.id AS id",
                vpc_ids=vpc_ids,
                account_id=account_id,
            )
        }
        existing_vpc_ids = linked_vpc_ids | {
            record["id"]
            for record in neo4j_session.run(
                "UNWIND $vpc_ids AS vpc_id "
                "MATCH (vpc:AWSVpc {id: vpc_id}) RETURN vpc.id AS id",
                vpc_ids=vpc_ids,
            )
        }

        unlinked_existing_ids = existing_vpc_ids - linked_vpc_ids
        if unlinked_existing_ids:
            neo4j_session.run(
                """
                UNWIND $vpc_ids AS vpc_id
                MATCH (account:AWSAccount {id: $account_id}), (vpc:AWSVpc {id: vpc_id})
                MERGE (account)-[r:RESOURCE]->(vpc)
                ON CREATE SET r.firstseen = timestamp()
                SET r.lastupdated = $lastupdated
                """,
                vpc_ids=sorted(unlinked_existing_ids),
                account_id=account_id,
                lastupdated=update_tag,
            )

        new_vpc_nodes = [
            vpc for vpc in account_vpc_nodes if vpc.get("VpcId") not in existing_vpc_ids
        ]
        if new_vpc_nodes:
            load(
                neo4j_session,
                AWSVpcSchema(),
                new_vpc_nodes,
                lastupdated=update_tag,
                AWS_ID=account_id,
                Region=region,
            )
            # Tag them so cleanup can tell a node this sync created from a real VPC the EC2
            # VPC sync owns. Without the flag, cleaning up placeholders would mean deleting
            # every AWSVpc the sync happened not to touch this cycle, real ones included.
            neo4j_session.run(
                "UNWIND $vpc_ids AS vpc_id "
                "MATCH (vpc:AWSVpc {id: vpc_id}) "
                "SET vpc._created_by_peering_sync = true",
                vpc_ids=[vpc["VpcId"] for vpc in new_vpc_nodes],
            )

        # A placeholder that already existed is not reloaded, so its lastupdated would stay at
        # the tag that first created it and cleanup would delete a VPC whose peering is still
        # present. Refresh the marker for flagged nodes the sync saw this cycle; real VPCs are
        # left alone so their own freshness is not disturbed.
        neo4j_session.run(
            "UNWIND $vpc_ids AS vpc_id "
            "MATCH (vpc:AWSVpc {id: vpc_id}) "
            "WHERE vpc._created_by_peering_sync = true "
            "SET vpc.lastupdated = $lastupdated",
            vpc_ids=vpc_ids,
            lastupdated=update_tag,
        )


@timeit
def load_vpc_peerings(
    neo4j_session: neo4j.Session,
    vpc_peerings: List[Dict[str, Any]],
    region: str,
    aws_account_id: str,
    update_tag: int,
) -> None:
    load(
        neo4j_session,
        AWSPeeringConnectionSchema(),
        vpc_peerings,
        lastupdated=update_tag,
        AWS_ID=aws_account_id,
    )


@timeit
def cleanup_vpc_peerings(
    neo4j_session: neo4j.Session,
    common_job_parameters: Dict,
    aws_account_id: str,
) -> None:
    GraphJob.from_node_schema(
        AWSPeeringConnectionSchema(),
        common_job_parameters,
    ).run(neo4j_session)

    # Placeholders created by this sync go stale when the peering that introduced them
    # disappears. The delete is bounded the way GraphJob cleanups are, since placeholders and
    # their relationships accumulate across accounts.
    #
    # Only nodes with no real VPC data are deleted. The flag alone is not sufficient: a node can
    # gain it while it is a placeholder and later be written by the EC2 VPC sync, and the two
    # syncs are independent jobs, so correctness here cannot depend on the other one clearing it.
    #
    # Scoped to the account being synced. The sync runs per account and a placeholder is owned by
    # whichever account saw the peering first, so an unscoped delete lets one account's run remove
    # nodes belonging to another account that simply was not synced this cycle. The ownership edge
    # is what makes a node this account's to delete.
    #
    # ``<>`` rather than ``<``: UPDATE_TAG is unique but not monotonic, so a placeholder whose tag
    # is higher than this run's would never compare as stale and would be leaked instead.
    GraphStatement(
        """
        MATCH (:AWSAccount {id: $AWS_ID})-[:RESOURCE]->(vpc:AWSVpc)
        WHERE vpc._created_by_peering_sync = true
          AND vpc.lastupdated <> $UPDATE_TAG
          AND vpc.primary_cidr_block IS NULL
        WITH vpc LIMIT $SCAN_LIMIT_SIZE
        CALL (vpc) {
            DETACH DELETE vpc
        } IN TRANSACTIONS OF $LIMIT_SIZE ROWS
        """,
        parameters={
            "UPDATE_TAG": common_job_parameters["UPDATE_TAG"],
            "AWS_ID": aws_account_id,
        },
        iterative=False,
        iterationsize=1000,
        batched_transactions=True,
        parent_job_name="cleanup_vpc_peerings",
    ).run(neo4j_session)


@timeit
def sync_vpc_peerings(
    neo4j_session: neo4j.Session,
    boto3_session: boto3.session.Session,
    regions: List[str],
    current_aws_account_id: str,
    update_tag: int,
    common_job_parameters: Dict,
) -> None:
    skipped_regions: Set[str] = set()
    for region in regions:
        logger.debug(
            "Syncing EC2 VPC peering for region '%s' in account '%s'.",
            region,
            current_aws_account_id,
        )
        try:
            raw_data = get_vpc_peerings_data(boto3_session, region)
        except VpcPeeringRegionSkipped as error:
            # The region's data is unknown, not empty. Loading nothing is correct; the cleanup
            # below must not run, or it would delete the region's still-valid placeholders.
            skipped_regions.add(region)
            logger.warning(
                "Skipping VPC peering sync for account '%s' in region '%s': %s",
                current_aws_account_id,
                region,
                error,
            )
            continue
        vpc_peerings, accepter_cidrs, requester_cidrs, vpc_nodes = (
            transform_vpc_peering_data(
                raw_data,
            )
        )
        aws_accounts = transform_aws_accounts_from_vpc_peering(raw_data)

        # Load AWS accounts first (composite pattern)
        load_aws_accounts_from_vpc_peering(
            neo4j_session,
            aws_accounts,
            update_tag,
        )

        load_vpc_nodes(
            neo4j_session,
            vpc_nodes,
            region,
            current_aws_account_id,
            update_tag,
        )
        load_accepter_cidrs(
            neo4j_session,
            accepter_cidrs,
            region,
            current_aws_account_id,
            update_tag,
        )
        load_requester_cidrs(
            neo4j_session,
            requester_cidrs,
            region,
            current_aws_account_id,
            update_tag,
        )
        load_vpc_peerings(
            neo4j_session,
            vpc_peerings,
            region,
            current_aws_account_id,
            update_tag,
        )

    if skipped_regions:
        logger.warning(
            "Skipping VPC peering cleanup for account '%s' because %d region(s) could not be "
            "read: %s. Preserving last-known-good data.",
            current_aws_account_id,
            len(skipped_regions),
            ", ".join(sorted(skipped_regions)),
        )
        return

    cleanup_vpc_peerings(
        neo4j_session,
        common_job_parameters,
        current_aws_account_id,
    )
