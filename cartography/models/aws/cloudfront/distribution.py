"""
CloudFront Distribution data model.

CloudFront is AWS's content delivery network (CDN) service that delivers
data, videos, applications, and APIs globally with low latency.

Based on AWS CloudFront list_distributions API response.
See: https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_ListDistributions.html
"""

from dataclasses import dataclass

from cartography.models.aws.extra_labels import LEGACY_CLOUD_FRONT_DISTRIBUTION
from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class CloudFrontDistributionNodeProperties(CartographyNodeProperties):
    """
    Properties for AWS CloudFront Distribution nodes.

    Based on AWS CloudFront list_distributions API DistributionSummary response.
    """

    # Core identifiers
    id: PropertyRef = PropertyRef(
        "ARN", description="The ARN of the CloudFront distribution"
    )
    arn: PropertyRef = PropertyRef(
        "ARN", extra_index=True, description="The ARN of the CloudFront distribution"
    )
    distribution_id: PropertyRef = PropertyRef(
        "Id",
        extra_index=True,
        description="The unique identifier for the distribution (e.g., E1A2B3C4D5E6F7)",
    )
    etag: PropertyRef = PropertyRef(
        "ETag", description="The entity tag for the distribution configuration"
    )

    # Domain and naming
    domain_name: PropertyRef = PropertyRef(
        "DomainName",
        description="The CloudFront domain name (e.g., d1234567890abc.cloudfront.net)",
    )
    aliases: PropertyRef = PropertyRef(
        "Aliases",
        description="List of CNAMEs (alternate domain names) for the distribution",
    )
    comment: PropertyRef = PropertyRef(
        "Comment", description="Optional comment describing the distribution"
    )

    # Status and configuration
    status: PropertyRef = PropertyRef(
        "Status",
        description="The current status of the distribution (e.g., Deployed, InProgress)",
    )
    enabled: PropertyRef = PropertyRef(
        "Enabled", description="Whether the distribution is enabled"
    )
    price_class: PropertyRef = PropertyRef(
        "PriceClass",
        description="The price class for the distribution (e.g., PriceClass_100, PriceClass_All)",
    )
    http_version: PropertyRef = PropertyRef(
        "HttpVersion", description="The HTTP version supported (e.g., http2, http2and3)"
    )
    is_ipv6_enabled: PropertyRef = PropertyRef(
        "IsIPV6Enabled", description="Whether IPv6 is enabled for the distribution"
    )
    staging: PropertyRef = PropertyRef(
        "Staging", description="Whether this is a staging distribution"
    )
    last_modified_time: PropertyRef = PropertyRef(
        "LastModifiedTime",
        description="Timestamp when the CloudFront distribution configuration was last modified.",
    )

    # Cache behavior configuration
    viewer_protocol_policy: PropertyRef = PropertyRef(
        "ViewerProtocolPolicy",
        description="The viewer protocol policy from the default cache behavior",
    )

    # SSL/TLS configuration (from ViewerCertificate)
    acm_certificate_arn: PropertyRef = PropertyRef(
        "ACMCertificateArn", description="The ARN of the ACM certificate for HTTPS"
    )
    cloudfront_default_certificate: PropertyRef = PropertyRef(
        "CloudFrontDefaultCertificate",
        description="Whether the default CloudFront certificate is used",
    )
    minimum_protocol_version: PropertyRef = PropertyRef(
        "MinimumProtocolVersion",
        description="The minimum TLS protocol version (e.g., TLSv1.2_2021)",
    )
    ssl_support_method: PropertyRef = PropertyRef(
        "SSLSupportMethod", description="The SSL/TLS support method (e.g., sni-only)"
    )
    iam_certificate_id: PropertyRef = PropertyRef(
        "IAMCertificateId",
        description="The IAM certificate ID if using IAM certificates",
    )

    # Geographic restrictions (from Restrictions.GeoRestriction)
    geo_restriction_type: PropertyRef = PropertyRef(
        "GeoRestrictionType",
        description="The type of geo restriction (none, whitelist, blacklist)",
    )
    geo_restriction_locations: PropertyRef = PropertyRef(
        "GeoRestrictionLocations",
        description="List of country codes for geo restrictions",
    )

    vpc_origin_ids: PropertyRef = PropertyRef(
        "vpc_origin_ids",
        description="IDs of the VPC origins the distribution forwards to. A VPC origin lets CloudFront reach an internal load balancer or a private EC2 instance, so a target behind one can be internet-facing without a public address. Unset when the distribution has none.",
    )

    origin_domain_names: PropertyRef = PropertyRef(
        "origin_domain_names",
        extra_index=True,
        description="Domain names of all origins configured on this distribution, including custom origins such as load balancers",
    )

    origin_endpoints: PropertyRef = PropertyRef(
        "origin_endpoints",
        description="Paired 'domain|path' origin endpoints, so a behavior's target origin can be resolved to the path it serves. An empty path segment means requests reach the origin as-is. Unset when the distribution has none.",
    )

    # Request routing: CloudFront picks the origin of the first cache behavior
    # whose path pattern matches the request path (evaluation order), falling
    # back to the default behavior. The three behavior lists are aligned by
    # index so a query can resolve the serving origin for a given path.
    behavior_path_patterns: PropertyRef = PropertyRef(
        "behavior_path_patterns",
        description="Cache behavior path patterns in evaluation order, e.g. '/api/*'. Unset when the distribution has only a default behavior.",
    )
    behavior_path_regexes: PropertyRef = PropertyRef(
        "behavior_path_regexes",
        description="Anchored regex translation of each behavior_path_patterns entry ('*' matches any characters including '/', '?' exactly one), aligned by index, for request-path matching in queries.",
    )
    behavior_target_origin_ids: PropertyRef = PropertyRef(
        "behavior_target_origin_ids",
        description="Origin id each cache behavior forwards to, aligned by index with behavior_path_patterns.",
    )
    default_target_origin_id: PropertyRef = PropertyRef(
        "default_target_origin_id",
        description="Origin id used when no cache behavior path pattern matches the request.",
    )
    origin_ids: PropertyRef = PropertyRef(
        "origin_ids",
        description="Configured origin IDs, aligned with origin_domains and origin_paths.",
    )
    origin_domains: PropertyRef = PropertyRef(
        "origin_domains", description="Origin domain names in origin_ids order."
    )
    origin_paths: PropertyRef = PropertyRef(
        "origin_paths",
        description="Origin paths in origin_ids order, including empty paths.",
    )
    origin_id_domain_pairs: PropertyRef = PropertyRef(
        "origin_id_domain_pairs",
        description="Paired 'origin_id|domain_name' entries mapping behavior target origin ids to origin domains.",
    )

    # WAF integration
    web_acl_id: PropertyRef = PropertyRef(
        "WebACLId",
        description="The AWS WAF Web ACL ID associated with the distribution",
    )

    # Cartography standard fields
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToAWSAccountRelProperties(CartographyRelProperties):
    """Properties for the relationship between AWSCloudFrontDistribution and AWSAccount."""

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToAWSAccountRel(CartographyRelSchema):
    """Indicates that an AWS account contains the CloudFront distribution."""

    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: CloudFrontDistributionToAWSAccountRelProperties = (
        CloudFrontDistributionToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class CloudFrontDistributionToS3BucketRelProperties(CartographyRelProperties):
    """Properties for the relationship between AWSCloudFrontDistribution and AWSS3Bucket."""

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToS3BucketRel(CartographyRelSchema):
    """Indicates that the CloudFront distribution serves content from an S3 bucket origin."""

    target_node_label: str = "AWSS3Bucket"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"name": PropertyRef("s3_origin_bucket_names", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "SERVES_FROM"
    properties: CloudFrontDistributionToS3BucketRelProperties = (
        CloudFrontDistributionToS3BucketRelProperties()
    )


@dataclass(frozen=True)
class CloudFrontDistributionToLoadBalancerV2RelProperties(CartographyRelProperties):
    """Properties for the relationship between AWSCloudFrontDistribution and AWSLoadBalancerV2."""

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToLoadBalancerV2Rel(CartographyRelSchema):
    """Indicates that the CloudFront distribution serves content from an ALB or NLB custom origin."""

    target_node_label: str = "AWSLoadBalancerV2"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"dnsname": PropertyRef("origin_domain_names", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "SERVES_FROM"
    properties: CloudFrontDistributionToLoadBalancerV2RelProperties = (
        CloudFrontDistributionToLoadBalancerV2RelProperties()
    )


@dataclass(frozen=True)
class CloudFrontDistributionToACMCertificateRelProperties(CartographyRelProperties):
    """
    Properties for the relationship between AWSCloudFrontDistribution and AWSACMCertificate.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToACMCertificateRel(CartographyRelSchema):
    """Indicates that the CloudFront distribution uses an ACM certificate for HTTPS."""

    target_node_label: str = "AWSACMCertificate"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("ACMCertificateArn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "USES_CERTIFICATE"
    properties: CloudFrontDistributionToACMCertificateRelProperties = (
        CloudFrontDistributionToACMCertificateRelProperties()
    )


@dataclass(frozen=True)
class CloudFrontDistributionToLambdaRelProperties(CartographyRelProperties):
    """
    Properties for the relationship between AWSCloudFrontDistribution and AWSLambda.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CloudFrontDistributionToLambdaRel(CartographyRelSchema):
    """Indicates that the CloudFront distribution uses a Lambda function for Lambda@Edge processing."""

    target_node_label: str = "AWSLambda"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"arn": PropertyRef("lambda_function_arns", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "USES_LAMBDA_EDGE"
    properties: CloudFrontDistributionToLambdaRelProperties = (
        CloudFrontDistributionToLambdaRelProperties()
    )


@dataclass(frozen=True)
class CloudFrontDistributionSchema(CartographyNodeSchema):
    """Representation of an AWS [CloudFront Distribution](https://docs.aws.amazon.com/cloudfront/latest/APIReference/API_DistributionSummary.html).

    CloudFront is AWS's global content delivery network (CDN) service. CloudFront distributions are the primary resource that defines how content is cached and delivered to end users.
    """

    label: str = "AWSCloudFrontDistribution"
    # DEPRECATED: legacy CloudFrontDistribution node label will be removed in v1.0.0.
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [LEGACY_CLOUD_FRONT_DISTRIBUTION]
    )
    properties: CloudFrontDistributionNodeProperties = (
        CloudFrontDistributionNodeProperties()
    )
    sub_resource_relationship: CloudFrontDistributionToAWSAccountRel = (
        CloudFrontDistributionToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            CloudFrontDistributionToS3BucketRel(),
            CloudFrontDistributionToLoadBalancerV2Rel(),
            CloudFrontDistributionToACMCertificateRel(),
            CloudFrontDistributionToLambdaRel(),
        ],
    )
