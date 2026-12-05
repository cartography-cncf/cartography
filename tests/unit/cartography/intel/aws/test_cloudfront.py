"""
Unit tests for AWS CloudFront intel module.
"""

import copy
import re

from cartography.intel.aws import cloudfront
from tests.data.aws import cloudfront as test_data
from tests.data.aws.ec2.load_balancers import LOAD_BALANCER_DATA


def test_extract_s3_bucket_name_standard():
    """Test extracting S3 bucket name from standard S3 domain."""
    assert (
        cloudfront._extract_s3_bucket_name("my-bucket.s3.amazonaws.com") == "my-bucket"
    )


def test_extract_s3_bucket_name_regional():
    """Test extracting S3 bucket name from regional S3 domain."""
    assert (
        cloudfront._extract_s3_bucket_name("my-bucket.s3.us-east-1.amazonaws.com")
        == "my-bucket"
    )


def test_extract_s3_bucket_name_website():
    """Test extracting S3 bucket name from S3 website domain."""
    assert (
        cloudfront._extract_s3_bucket_name(
            "my-bucket.s3-website-us-east-1.amazonaws.com"
        )
        == "my-bucket"
    )


def test_extract_s3_bucket_name_non_s3():
    """Test that non-S3 domains return None."""
    assert cloudfront._extract_s3_bucket_name("origin.backend.example.com") is None
    assert cloudfront._extract_s3_bucket_name("api.example.com") is None


def test_transform_cloudfront_distributions_basic():
    """Test basic transformation of CloudFront distributions."""
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS,
    )

    assert len(result) == 1
    dist = result[0]

    # Verify core identifiers
    assert dist["Id"] == "E1A2B3C4D5E6F7"
    assert (
        dist["ARN"]
        == f"arn:aws:cloudfront::{test_data.TEST_ACCOUNT_ID}:distribution/E1A2B3C4D5E6F7"
    )
    assert dist["ETag"] == "ABCDEF123456"

    # Verify domain and naming
    assert dist["DomainName"] == "d1234567890abc.cloudfront.net"
    assert dist["Aliases"] == ["www.example.com", "example.com"]
    assert dist["Comment"] == "Test distribution with S3 origin"

    # Verify status and configuration
    assert dist["Status"] == "Deployed"
    assert dist["Enabled"] is True
    assert dist["PriceClass"] == "PriceClass_100"
    assert dist["HttpVersion"] == "http2"
    assert dist["IsIPV6Enabled"] is True
    assert dist["Staging"] is False

    # Verify cache behavior
    assert dist["ViewerProtocolPolicy"] == "redirect-to-https"

    # Verify SSL/TLS configuration
    assert (
        dist["ACMCertificateArn"]
        == f"arn:aws:acm:us-east-1:{test_data.TEST_ACCOUNT_ID}:certificate/test-cert-1"
    )
    assert dist["CloudFrontDefaultCertificate"] is False
    assert dist["MinimumProtocolVersion"] == "TLSv1.2_2021"
    assert dist["SSLSupportMethod"] == "sni-only"

    # Verify geo restrictions
    assert dist["GeoRestrictionType"] == "whitelist"
    assert dist["GeoRestrictionLocations"] == ["US", "CA"]

    # Verify S3 origin extraction
    assert dist["s3_origin_bucket_names"] == ["my-test-bucket"]

    # Verify no Lambda associations
    assert "lambda_function_arns" not in dist


def test_transform_cloudfront_distributions_with_lambda():
    """Test transformation of CloudFront distributions with Lambda@Edge."""
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_WITH_LAMBDA,
    )

    assert len(result) == 1
    dist = result[0]

    # Verify Lambda function ARNs extracted
    assert "lambda_function_arns" in dist
    lambda_arns = dist["lambda_function_arns"]
    assert len(lambda_arns) == 2
    assert (
        f"arn:aws:lambda:us-east-1:{test_data.TEST_ACCOUNT_ID}:function:auth-at-edge:1"
        in lambda_arns
    )
    assert (
        f"arn:aws:lambda:us-east-1:{test_data.TEST_ACCOUNT_ID}:function:response-headers:2"
        in lambda_arns
    )

    # Verify S3 origin extracted (regional domain format)
    assert dist["s3_origin_bucket_names"] == ["api-bucket"]

    # Verify WebACL is captured
    assert (
        dist["WebACLId"]
        == f"arn:aws:wafv2:us-east-1:{test_data.TEST_ACCOUNT_ID}:global/webacl/test-acl/abc123"
    )


def test_transform_cloudfront_distributions_custom_origin():
    """Test transformation of CloudFront distributions with custom (non-S3) origin."""
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_CUSTOM_ORIGIN,
    )

    assert len(result) == 1
    dist = result[0]

    # Verify no S3 origins extracted (custom origin)
    assert "s3_origin_bucket_names" not in dist

    # Verify CloudFront default certificate
    assert dist["CloudFrontDefaultCertificate"] is True
    assert dist["ACMCertificateArn"] is None

    # Verify geo restriction
    assert dist["GeoRestrictionType"] == "blacklist"
    assert dist["GeoRestrictionLocations"] == ["RU"]

    # Verify empty aliases
    assert dist["Aliases"] is None


def test_transform_cloudfront_distributions_multi_origin():
    """Test transformation of CloudFront distributions with multiple S3 origins."""
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_MULTI_ORIGIN,
    )

    assert len(result) == 1
    dist = result[0]

    # Verify multiple S3 origins extracted
    assert "s3_origin_bucket_names" in dist
    bucket_names = dist["s3_origin_bucket_names"]
    assert len(bucket_names) == 2
    assert "primary-bucket" in bucket_names
    assert "backup-bucket" in bucket_names

    # Verify Lambda from cache behaviors extracted
    assert "lambda_function_arns" in dist
    lambda_arns = dist["lambda_function_arns"]
    assert len(lambda_arns) == 1
    assert (
        f"arn:aws:lambda:us-east-1:{test_data.TEST_ACCOUNT_ID}:function:backup-handler:1"
        in lambda_arns
    )


def test_transform_cloudfront_distributions_vpc_origin():
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_VPC_ORIGIN
        + test_data.CLOUDFRONT_DISTRIBUTIONS_CUSTOM_ORIGIN,
    )

    assert [dist["vpc_origin_ids"] for dist in result] == [
        ["vo_EXAMPLE0000000000001"],
        None,
    ]


def test_transform_cloudfront_distributions_empty():
    """Test transformation with empty input."""
    result = cloudfront.transform_cloudfront_distributions([])
    assert result == []


def test_transform_origin_domain_names_alb():
    """Test that custom origin DomainNames are collected, including an ALB origin."""
    # Act
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_ALB_ORIGIN,
    )

    # Assert
    assert len(result) == 1
    dist = result[0]
    assert dist["origin_domain_names"] == sorted(
        [LOAD_BALANCER_DATA[0]["DNSName"], "origin.backend.example.com"],
    )
    # S3 extraction is unchanged: this distribution has no S3 origins.
    assert "s3_origin_bucket_names" not in dist


def test_transform_origin_domain_names_s3_only():
    """Test that S3 origin endpoint domains are collected alongside bucket names."""
    # Act
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS,
    )

    # Assert
    dist = result[0]
    assert dist["origin_domain_names"] == ["my-test-bucket.s3.amazonaws.com"]
    assert dist["s3_origin_bucket_names"] == ["my-test-bucket"]


def test_transform_origin_domain_names_empty():
    """Test that a distribution with no origins gets an empty domain name list."""
    # Arrange
    dist = copy.deepcopy(test_data.CLOUDFRONT_DISTRIBUTIONS_CUSTOM_ORIGIN[0])
    dist["Origins"] = {"Quantity": 0, "Items": []}

    # Act
    result = cloudfront.transform_cloudfront_distributions([dist])

    # Assert
    assert result[0]["origin_domain_names"] == []


def test_transform_origin_domain_names_deduplicated_and_sorted():
    """Test that duplicate origin DomainNames are deduplicated and sorted."""
    # Act
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS_VPC_ORIGIN,
    )

    # Assert
    assert result[0]["origin_domain_names"] == [
        "internal-app-1234567890.us-east-1.elb.amazonaws.com",
        "www.example.com",
    ]


def test_transform_origin_domain_names_lowercased_for_matcher_compatibility():
    """Origin domain names are lowercased to match AWSLoadBalancerV2.dnsname.

    `dnsname` is lowercased at ingestion (DNSNameLower), and relationship matchers
    compare by equality. AWS preserves the load balancer name's case in CloudFront's
    origin DomainName, so an origin written as `My-ALB-1234...eu-west-1.elb.amazonaws.com`
    would never match unless the origin list is lowercased too.
    """
    # Arrange: an origin whose DomainName carries uppercase, as AWS can return it.
    dist = copy.deepcopy(test_data.CLOUDFRONT_DISTRIBUTIONS_ALB_ORIGIN[0])
    dist["Origins"]["Items"][0][
        "DomainName"
    ] = "My-ALB-1234567890.eu-west-1.elb.amazonaws.com"

    # Act
    result = cloudfront.transform_cloudfront_distributions([dist])

    # Assert: lowercased, and therefore equal to the LB node's `dnsname`.
    assert result[0]["origin_domain_names"] == [
        "my-alb-1234567890.eu-west-1.elb.amazonaws.com",
        "origin.backend.example.com",
    ]


def test_extract_lambda_arns_from_cache_behavior():
    """Test extracting Lambda ARNs from cache behavior."""
    cache_behavior = {
        "LambdaFunctionAssociations": {
            "Quantity": 2,
            "Items": [
                {
                    "LambdaFunctionARN": "arn:aws:lambda:us-east-1:123456789012:function:test1:1",
                    "EventType": "viewer-request",
                },
                {
                    "LambdaFunctionARN": "arn:aws:lambda:us-east-1:123456789012:function:test2:2",
                    "EventType": "origin-response",
                },
            ],
        },
    }

    arns = cloudfront._extract_lambda_arns_from_cache_behavior(cache_behavior)
    assert len(arns) == 2
    assert "arn:aws:lambda:us-east-1:123456789012:function:test1:1" in arns
    assert "arn:aws:lambda:us-east-1:123456789012:function:test2:2" in arns


def test_extract_lambda_arns_from_cache_behavior_empty():
    """Test extracting Lambda ARNs when there are none."""
    cache_behavior = {
        "LambdaFunctionAssociations": {"Quantity": 0},
    }

    arns = cloudfront._extract_lambda_arns_from_cache_behavior(cache_behavior)
    assert arns == []


def test_extract_lambda_arns_from_cache_behavior_missing():
    """Test extracting Lambda ARNs when key is missing."""
    cache_behavior = {}

    arns = cloudfront._extract_lambda_arns_from_cache_behavior(cache_behavior)
    assert arns == []


def test_path_pattern_to_regex():
    """CloudFront glob semantics: '*' crosses '/', '?' is one char, rest literal."""
    rx = cloudfront._path_pattern_to_regex("/basket*")
    assert re.match(rx, "/basket")
    assert re.match(rx, "/basket/items/1")
    assert not re.match(rx, "/Basket")  # case-sensitive
    assert not re.match(rx, "/shop/basket")  # anchored

    rx = cloudfront._path_pattern_to_regex("/api/v?/users")
    assert re.match(rx, "/api/v2/users")
    assert not re.match(rx, "/api/v22/users")

    assert cloudfront._path_pattern_to_regex(
        "images/*.jpg"
    ) == cloudfront._path_pattern_to_regex("/images/*.jpg")
    rx = cloudfront._path_pattern_to_regex("*.jpg")
    assert re.match(rx, "/img/a.jpg")
    assert not re.match(rx, "/img/a.jpeg")

    # Regex metacharacters in patterns stay literal
    rx = cloudfront._path_pattern_to_regex("/a.b+c")
    assert re.match(rx, "/a.b+c")
    assert not re.match(rx, "/axbbc")


def test_transform_cloudfront_distributions_behaviors():
    """Behaviors keep evaluation order, with aligned regexes and origin ids."""
    dist = copy.deepcopy(test_data.CLOUDFRONT_DISTRIBUTIONS_MULTI_ORIGIN[0])
    # Prepend a behavior to prove list order is preserved, not sorted.
    dist["CacheBehaviors"]["Items"].insert(
        0,
        {
            "PathPattern": "/api/*",
            "TargetOriginId": "S3-primary",
            "ViewerProtocolPolicy": "redirect-to-https",
        },
    )

    result = cloudfront.transform_cloudfront_distributions([dist])
    d = result[0]

    assert d["behavior_path_patterns"] == ["/api/*", "/backup/*"]
    assert d["behavior_target_origin_ids"] == ["S3-primary", "S3-backup"]
    assert d["behavior_path_regexes"] == [
        cloudfront._path_pattern_to_regex("/api/*"),
        cloudfront._path_pattern_to_regex("/backup/*"),
    ]
    assert d["default_target_origin_id"] == "S3-primary"
    assert d["origin_id_domain_pairs"] == [
        "S3-backup|backup-bucket.s3-website-us-west-2.amazonaws.com",
        "S3-primary|primary-bucket.s3.amazonaws.com",
    ]
    # The domain|path contract: the backup origin carries an OriginPath, so the
    # endpoint records which path each origin serves.
    assert d["origin_endpoints"] == [
        "backup-bucket.s3-website-us-west-2.amazonaws.com|/backup",
        "primary-bucket.s3.amazonaws.com|",
    ]


def test_transform_cloudfront_distributions_no_behaviors():
    """Default-only distributions get null behavior lists but keep the default origin."""
    result = cloudfront.transform_cloudfront_distributions(
        test_data.CLOUDFRONT_DISTRIBUTIONS,
    )
    d = result[0]

    assert d["behavior_path_patterns"] is None
    assert d["behavior_path_regexes"] is None
    assert d["behavior_target_origin_ids"] is None
    assert d["default_target_origin_id"] == "S3-my-bucket"
    assert d["origin_id_domain_pairs"] == [
        "S3-my-bucket|my-test-bucket.s3.amazonaws.com",
    ]


def test_origin_ids_distinguish_paths_on_the_same_domain():
    dist = copy.deepcopy(test_data.CLOUDFRONT_DISTRIBUTIONS_MULTI_ORIGIN[0])
    for origin in dist["Origins"]["Items"]:
        origin["DomainName"] = "Example.COM"
        origin["OriginPath"] = "/" + origin["Id"]
    item = cloudfront.transform_cloudfront_distributions([dist])[0]
    assert list(
        zip(item["origin_ids"], item["origin_domains"], item["origin_paths"])
    ) == [
        ("S3-backup", "example.com", "/S3-backup"),
        ("S3-primary", "example.com", "/S3-primary"),
    ]
