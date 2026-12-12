from collections import OrderedDict
from typing import Callable

from cartography.intel.aws.ec2.route_tables import sync_route_tables

from . import acm
from . import apigateway
from . import apigatewayv2
from . import bedrock
from . import cloudformation
from . import cloudfront
from . import cloudtrail
from . import cloudtrail_management_events
from . import cloudwatch
from . import codebuild
from . import cognito
from . import config
from . import dynamodb
from . import ecr
from . import ecr_image_layers
from . import ecr_pull_through_cache_rules
from . import ecs
from . import efs
from . import eks
from . import elasticache
from . import elasticsearch
from . import emr
from . import eventbridge
from . import glue
from . import guardduty
from . import iam
from . import identitycenter
from . import inspector
from . import kms
from . import lambda_function
from . import permission_relationships
from . import rds
from . import redshift
from . import resourcegroupstaggingapi
from . import route53
from . import s3
from . import s3accountpublicaccessblock
from . import sagemaker
from . import secretsmanager
from . import securityhub
from . import ses
from . import sns
from . import sqs
from . import ssm
from . import wafv2
from .ec2.auto_scaling_groups import sync_ec2_auto_scaling_groups
from .ec2.elastic_ip_addresses import sync_elastic_ip_addresses
from .ec2.images import sync_ec2_images
from .ec2.instances import sync_ec2_instances
from .ec2.internet_gateways import sync_internet_gateways
from .ec2.key_pairs import sync_ec2_key_pairs
from .ec2.launch_templates import sync_ec2_launch_templates
from .ec2.load_balancer_v2s import sync_load_balancer_v2_expose
from .ec2.load_balancer_v2s import sync_load_balancer_v2s
from .ec2.load_balancers import sync_load_balancers
from .ec2.network_acls import sync_network_acls
from .ec2.network_interfaces import sync_network_interfaces
from .ec2.reserved_instances import sync_ec2_reserved_instances
from .ec2.security_groups import sync_ec2_security_groupinfo
from .ec2.snapshots import sync_ebs_snapshots
from .ec2.subnets import sync_subnets
from .ec2.tgw import sync_transit_gateways
from .ec2.tgw_route_tables import sync_transit_gateway_route_tables
from .ec2.volumes import sync_ebs_volumes
from .ec2.vpc import sync_vpc
from .ec2.vpc_endpoint import sync_vpc_endpoints
from .ec2.vpc_peerings import sync_vpc_peerings
from .iam_instance_profiles import sync_iam_instance_profiles

# IMPORTANT: The order of this OrderedDict defines the sync execution order.
# Module dependencies are enforced by iterating over this dict in order,
# even when users request a subset of modules.
# See comments inline for specific dependency requirements.
RESOURCE_FUNCTIONS: OrderedDict[str, Callable[..., None]] = OrderedDict(
    {
        "iam": iam.sync,
        "iaminstanceprofiles": sync_iam_instance_profiles,
        # `kms` must run before the resources that create canonical ENCRYPTED_BY
        # edges to existing AWSKMSKey nodes by matching on the key ARN: `s3`, `rds`,
        # `efs`, `dynamodb`, and the Secrets Manager / SSM secret syncs.
        "kms": kms.sync,
        "s3": s3.sync,
        "dynamodb": dynamodb.sync,
        "ec2:launch_templates": sync_ec2_launch_templates,
        # `ec2:instance` must be included before `ssm` and `ec2:images`,
        # they rely on AWSEC2Instance data provided by this module.
        "ec2:instance": sync_ec2_instances,
        "ec2:images": sync_ec2_images,
        # `ec2:security_group` must run before load balancers and network interfaces
        # so that AWSEC2SecurityGroup nodes exist for MEMBER_OF_EC2_SECURITY_GROUP edges.
        "ec2:security_group": sync_ec2_security_groupinfo,
        # `ec2:subnet` and `ec2:instance` must be synced before `ec2:load_balancer` and `ec2:load_balancer_v2`
        # so that AWSEC2Subnet and AWSEC2Instance nodes exist when load balancers create relationships.
        "ec2:subnet": sync_subnets,
        "ec2:load_balancer": sync_load_balancers,
        "ec2:load_balancer_v2": sync_load_balancer_v2s,
        "ec2:network_acls": sync_network_acls,
        "ec2:network_interface": sync_network_interfaces,
        "ec2:tgw": sync_transit_gateways,
        "ec2:tgw_route_table": sync_transit_gateway_route_tables,
        "ec2:vpc": sync_vpc,
        # `ec2:vpc_endpoint` must be synced before `ec2:route_table` so that
        # ROUTES_TO_VPC_ENDPOINT relationships can be created when routes sync.
        "ec2:vpc_endpoint": sync_vpc_endpoints,
        "ec2:route_table": sync_route_tables,
        "ec2:vpc_peering": sync_vpc_peerings,
        "ec2:internet_gateway": sync_internet_gateways,
        "ec2:reserved_instances": sync_ec2_reserved_instances,
        "ec2:volumes": sync_ebs_volumes,
        "ec2:snapshots": sync_ebs_snapshots,
        "ecr": ecr.sync,
        "ecr:image_layers": ecr_image_layers.sync,
        "elasticache": elasticache.sync,
        "elastic_ip_addresses": sync_elastic_ip_addresses,
        "emr": emr.sync,
        "lambda_function": lambda_function.sync,
        "rds": rds.sync,
        "redshift": redshift.sync,
        # `acm:certificate` links certificates to AWSELBV2Listener nodes, so it must follow
        # ec2:load_balancer_v2. It must precede `cloudfront`, which matches
        # AWSACMCertificate nodes for its viewer-certificate edge.
        "acm:certificate": acm.sync,
        # `cloudfront` must precede `route53`: route53 matches AWSCloudFrontDistribution
        # nodes on domain_name to create DNS_POINTS_TO edges, so running it first leaves a
        # first scan with no CloudFront edges. It stays after the modules that supply the
        # nodes its own edges target: s3 (AWSS3Bucket), lambda_function (AWSLambda) and
        # acm:certificate (AWSACMCertificate); the AWSAccount edge needs no producer.
        "cloudfront": cloudfront.sync,
        # `route53` matches already-existing nodes to create DNS_POINTS_TO edges, so it must
        # run after `ec2:load_balancer`, `ec2:load_balancer_v2`, `ec2:instance` and
        # `elastic_ip_addresses`. It runs before `elasticsearch` on purpose: `elasticsearch`
        # ingests its endpoint's DNS record with raw Cypher and its cleanup DETACH DELETEs
        # any stale DNSRecord pointing at an AWSESDomain, which would churn the route53-owned
        # record node if route53 had already attached one.
        "route53": route53.sync,
        "elasticsearch": elasticsearch.sync,
        # `cloudformation` must run before `permission_relationships` so that AWSCloudFormationStack
        # nodes exist when CAN_EXEC edges are evaluated.
        "cloudformation": cloudformation.sync,
        "permission_relationships": permission_relationships.sync,
        "resourcegroupstaggingapi": resourcegroupstaggingapi.sync,
        "apigateway": apigateway.sync,
        "apigatewayv2": apigatewayv2.sync,
        "bedrock": bedrock.sync,
        "secretsmanager": secretsmanager.sync,
        "ecr:pull_through_cache_rules": ecr_pull_through_cache_rules.sync,
        "securityhub": securityhub.sync,
        "s3accountpublicaccessblock": s3accountpublicaccessblock.sync,
        "sagemaker": sagemaker.sync,
        "ses": ses.sync,
        "sns": sns.sync,
        "sqs": sqs.sync,
        "ssm": ssm.sync,
        "inspector": inspector.sync,
        "config": config.sync,
        "identitycenter": identitycenter.sync_identity_center_instances,
        "cloudtrail": cloudtrail.sync,
        "cloudtrail_management_events": cloudtrail_management_events.sync,
        "cloudwatch": cloudwatch.sync,
        "efs": efs.sync,
        # GuardDuty findings match existing EKS clusters.
        "eks": eks.sync,
        "guardduty": guardduty.sync,
        "codebuild": codebuild.sync,
        "cognito": cognito.sync,
        "eventbridge": eventbridge.sync,
        "glue": glue.sync,
        # `wafv2` must run after `ec2:load_balancer_v2`, `apigateway`, and
        # `cloudfront` so that web ACL PROTECTS edges can match those nodes.
        "wafv2": wafv2.sync,
        # These resources feed final AWS analysis jobs and have no remaining
        # regular-resource consumers, so keep them close to that analysis.
        "ec2:autoscalinggroup": sync_ec2_auto_scaling_groups,
        "ec2:keypair": sync_ec2_key_pairs,
        # Keep ECS close to analysis. Its tasks and containers are
        # short-lived, so syncing them close to AWS analysis minimizes the period
        # in which replacements lack analysis-derived relationships. EC2 instances
        # and load balancers must already exist for ECS relationships.
        "ecs": ecs.sync,
        # Resolve IP targets after ENIs and ECS service target-group registrations.
        "ec2:load_balancer_v2:expose": sync_load_balancer_v2_expose,
    }
)

# These syncs call AWS through aioboto3, so they take an aioboto3_session in place
# of boto3_session.
AIOBOTO3_RESOURCE_FUNCTIONS = frozenset({"ecr:image_layers", "inspector"})
