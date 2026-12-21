import datetime

GET_LOAD_BALANCER_V2_DATA = [
    {
        "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/test-alb/1234567890123456",
        "DNSName": "test-alb-1234567890.us-east-1.elb.amazonaws.com",
        "CanonicalHostedZoneId": "Z35SXDOTRQ7X7K",
        "CreatedTime": datetime.datetime(2021, 1, 1, 12, 0, 0),
        "LoadBalancerName": "test-alb",
        "Scheme": "internet-facing",
        "VpcId": "vpc-12345678",
        "State": {"Code": "active"},
        "Type": "application",
        "AvailabilityZones": [
            {
                "ZoneName": "us-east-1a",
                "SubnetId": "subnet-11111111",
            },
            {
                "ZoneName": "us-east-1b",
                "SubnetId": "subnet-22222222",
            },
        ],
        "SecurityGroups": ["sg-12345678", "sg-87654321"],
        "IpAddressType": "ipv4",
        "Listeners": [
            {
                "ListenerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/abcdef1234567890",
                "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/test-alb/1234567890123456",
                "Port": 443,
                "Protocol": "HTTPS",
                "SslPolicy": "ELBSecurityPolicy-2016-08",
                "MutualAuthentication": {
                    "Mode": "verify",
                    "TrustStoreArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:truststore/test-ts/1111222233334444",
                    "IgnoreClientCertificateExpiry": False,
                    "TrustStoreAssociationStatus": "active",
                    "AdvertiseTrustStoreCaNames": "on",
                },
            },
            {
                "ListenerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-alb/1234567890123456/1234567890abcdef",
                "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/test-alb/1234567890123456",
                "Port": 80,
                "Protocol": "HTTP",
            },
        ],
        "TargetGroups": [
            {
                "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/test-tg/1234567890123456",
                "TargetGroupName": "test-tg",
                "Protocol": "HTTP",
                "Port": 80,
                "TargetType": "instance",
                "Targets": ["i-1234567890abcdef0", "i-0987654321fedcba0"],
            },
            {
                "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/test-ip-tg/abcdef1234567890",
                "TargetGroupName": "test-ip-tg",
                "Protocol": "HTTP",
                "Port": 8080,
                "TargetType": "ip",
                "VpcId": "vpc-12345678",
                "Targets": ["10.0.0.50", "10.0.0.51"],
            },
        ],
    },
    {
        "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/net/test-nlb/abcdef0123456789",
        "DNSName": "test-nlb-abcdef0123.us-east-1.elb.amazonaws.com",
        "CanonicalHostedZoneId": "Z26RNL4JYFTOTI",
        "CreatedTime": datetime.datetime(2021, 6, 15, 9, 30, 0),
        "LoadBalancerName": "test-nlb",
        "Scheme": "internal",
        "VpcId": "vpc-12345678",
        "State": {"Code": "active"},
        "Type": "network",
        "AvailabilityZones": [
            {
                "ZoneName": "us-east-1a",
                "SubnetId": "subnet-33333333",
            },
        ],
        # NLBs don't have security groups
        "IpAddressType": "ipv4",
        "Listeners": [
            {
                "ListenerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/net/test-nlb/abcdef0123456789/fedcba9876543210",
                "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/net/test-nlb/abcdef0123456789",
                "Port": 443,
                "Protocol": "TLS",
            },
        ],
        "TargetGroups": [],
    },
]

# AWS preserves the load balancer name's case in DNSName, while Route53 alias targets and
# Kubernetes load balancer status hostnames are lowercase.
MIXED_CASE_LB_DNS_NAME = "My-Mixed-ALB-1234567890.us-east-1.elb.amazonaws.com"

MIXED_CASE_LOAD_BALANCER_V2_DATA = [
    {
        "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/My-Mixed-ALB/9999999999999999",
        "DNSName": MIXED_CASE_LB_DNS_NAME,
        "CanonicalHostedZoneId": "Z35SXDOTRQ7X7K",
        "CreatedTime": datetime.datetime(2021, 1, 1, 12, 0, 0),
        "LoadBalancerName": "My-Mixed-ALB",
        "Scheme": "internet-facing",
        "VpcId": "vpc-12345678",
        "State": {"Code": "active"},
        "Type": "application",
        "AvailabilityZones": [
            {
                "ZoneName": "us-east-1a",
                "SubnetId": "subnet-11111111",
            },
        ],
        "SecurityGroups": [],
        "IpAddressType": "ipv4",
        "Listeners": [
            {
                "ListenerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/My-Mixed-ALB/9999999999999999/1111111111111111",
                "LoadBalancerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/My-Mixed-ALB/9999999999999999",
                "Port": 443,
                "Protocol": "HTTPS",
            },
        ],
        "TargetGroups": [],
    },
]


# Separate AWS responses for IP-target identity and exposure regression tests.
IP_TARGET_API_PAGES = {
    "describe_load_balancers": {
        "LoadBalancers": [
            {
                "LoadBalancerArn": "synthetic-load-balancer",
                "DNSName": "lb.example.invalid",
                "LoadBalancerName": "synthetic-lb",
                "CreatedTime": datetime.datetime(2026, 1, 1),
                "Type": "network",
                "Scheme": "internet-facing",
            }
        ]
    },
    "describe_listeners": {
        "Listeners": [{"ListenerArn": "synthetic-listener", "Port": 443}]
    },
    "describe_target_groups": {
        "TargetGroups": [
            {
                "TargetGroupArn": "synthetic-target-group",
                "TargetType": "ip",
                "VpcId": "vpc-local",
                "Port": 443,
                "Protocol": "TCP",
                "LoadBalancerArns": ["synthetic-load-balancer"],
            }
        ]
    },
}
IP_TARGET_HEALTH = {
    "TargetHealthDescriptions": [{"Target": {"Id": "10.0.0.10", "Port": 443}}]
}


# DescribeTargetGroups for a region where one target group has no load balancer.
# AWS returns it only when the call has no LoadBalancerArn filter.
REGION_LB_ARN = (
    "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/region-alb/1"
)
REGION_LB_DNS_NAME = "region-alb-1.us-east-1.elb.amazonaws.com"
REGION_SECOND_LB_ARN = (
    "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/region-alb2/2"
)
REGION_SECOND_LB_DNS_NAME = "region-alb2-2.us-east-1.elb.amazonaws.com"
REGION_ATTACHED_TG_ARN = (
    "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/attached/1"
)
REGION_SHARED_TG_ARN = (
    "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/shared/2"
)
REGION_UNATTACHED_TG_ARN = (
    "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/unattached/3"
)

REGION_LOAD_BALANCERS = [
    {
        "LoadBalancerArn": REGION_LB_ARN,
        "DNSName": REGION_LB_DNS_NAME,
        "LoadBalancerName": "region-alb",
        "CreatedTime": datetime.datetime(2026, 1, 1),
        "Type": "application",
        "Scheme": "internet-facing",
    },
    {
        "LoadBalancerArn": REGION_SECOND_LB_ARN,
        "DNSName": REGION_SECOND_LB_DNS_NAME,
        "LoadBalancerName": "region-alb2",
        "CreatedTime": datetime.datetime(2026, 1, 1),
        "Type": "application",
        "Scheme": "internal",
    },
]

REGION_TARGET_GROUPS = [
    {
        "TargetGroupArn": REGION_ATTACHED_TG_ARN,
        "TargetGroupName": "attached",
        "TargetType": "instance",
        "Protocol": "HTTP",
        "Port": 80,
        "VpcId": "vpc-12345678",
        "LoadBalancerArns": [REGION_LB_ARN],
    },
    {
        "TargetGroupArn": REGION_SHARED_TG_ARN,
        "TargetGroupName": "shared",
        "TargetType": "instance",
        "Protocol": "HTTP",
        "Port": 8080,
        "VpcId": "vpc-12345678",
        "LoadBalancerArns": [REGION_LB_ARN, REGION_SECOND_LB_ARN],
    },
    {
        "TargetGroupArn": REGION_UNATTACHED_TG_ARN,
        "TargetGroupName": "unattached",
        "TargetType": "ip",
        "Protocol": "HTTPS",
        "Port": 443,
        "VpcId": "vpc-12345678",
        "LoadBalancerArns": [],
    },
]

REGION_TARGET_HEALTH = {
    REGION_ATTACHED_TG_ARN: [{"Target": {"Id": "i-0000000000000000a", "Port": 80}}],
    REGION_SHARED_TG_ARN: [{"Target": {"Id": "i-0000000000000000b", "Port": 8080}}],
    REGION_UNATTACHED_TG_ARN: [{"Target": {"Id": "10.0.0.20", "Port": 443}}],
}


# DescribeRules for one Application Load Balancer listener, in the shape AWS returns:
# host-header and path-pattern conditions repeat their values in a top-level `Values`,
# and actions are not sorted by `Order`. Each rule stays within the AWS limit of five
# condition values.
RULES_LISTENER_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2"
RULES_API_TG_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/api/73e2d6bc24d8a067"
RULES_CANARY_TG_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/canary/8e4bd4bf01a1c8a2"
RULES_LEGACY_TG_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/legacy/09e0f2b9c63b9e9f"
RULES_ADMIN_RULE_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener-rule/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2/1a2b3c4d5e6f7a8b"
RULES_CANARY_RULE_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener-rule/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2/2b3c4d5e6f7a8b9c"
RULES_LEGACY_RULE_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener-rule/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2/3c4d5e6f7a8b9c0d"
RULES_PUBLIC_RULE_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener-rule/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2/5e6f7a8b9c0d1e2f"
RULES_DEFAULT_RULE_ARN = "arn:aws:elasticloadbalancing:us-east-1:123456789012:listener-rule/app/web/50dc6c495c0c9188/f2f7dc8efc522ab2/4d5e6f7a8b9c0d1e"

DESCRIBE_RULES = [
    {
        "RuleArn": RULES_ADMIN_RULE_ARN,
        "Priority": "10",
        "Conditions": [
            {
                "Field": "host-header",
                "Values": ["admin.example.com"],
                "HostHeaderConfig": {
                    "Values": ["admin.example.com"],
                    "RegexValues": ["^admin-[0-9]+\\.example\\.com$"],
                },
            },
            {
                "Field": "path-pattern",
                "Values": ["/admin/*", "/console/*"],
                "PathPatternConfig": {"Values": ["/admin/*", "/console/*"]},
            },
        ],
        "Actions": [
            {
                "Type": "forward",
                "TargetGroupArn": RULES_API_TG_ARN,
                "Order": 2,
                "ForwardConfig": {
                    "TargetGroups": [{"TargetGroupArn": RULES_API_TG_ARN, "Weight": 1}],
                    "TargetGroupStickinessConfig": {"Enabled": False},
                },
            },
            {
                "Type": "authenticate-oidc",
                "AuthenticateOidcConfig": {
                    "Issuer": "https://idp.example.com",
                    "AuthorizationEndpoint": "https://idp.example.com/authorize",
                    "TokenEndpoint": "https://idp.example.com/token",
                    "UserInfoEndpoint": "https://idp.example.com/userinfo",
                    "ClientId": "example-client",
                },
                "Order": 1,
            },
        ],
        "IsDefault": False,
        "Transforms": [],
    },
    {
        "RuleArn": RULES_CANARY_RULE_ARN,
        "Priority": "20",
        "Conditions": [
            {
                "Field": "http-header",
                "HttpHeaderConfig": {
                    "HttpHeaderName": "X-Release",
                    "Values": ["canary", "beta"],
                },
            },
            {
                "Field": "query-string",
                "QueryStringConfig": {
                    "Values": [{"Key": "version", "Value": "2"}, {"Value": "preview"}],
                },
            },
            {
                "Field": "query-string",
                "QueryStringConfig": {"Values": [{"Key": "lang", "Value": "en"}]},
            },
        ],
        "Actions": [
            {
                "Type": "forward",
                "Order": 1,
                "ForwardConfig": {
                    "TargetGroups": [
                        {"TargetGroupArn": RULES_API_TG_ARN, "Weight": 80},
                        {"TargetGroupArn": RULES_CANARY_TG_ARN, "Weight": 0},
                        {"TargetGroupArn": RULES_LEGACY_TG_ARN, "Weight": 20},
                    ],
                },
            },
        ],
        "IsDefault": False,
        "Transforms": [],
    },
    {
        "RuleArn": RULES_LEGACY_RULE_ARN,
        "Priority": "30",
        "Conditions": [
            {
                "Field": "path-pattern",
                "PathPatternConfig": {"RegexValues": ["^/v1/.*$"]},
            },
            {
                "Field": "http-request-method",
                "HttpRequestMethodConfig": {"Values": ["GET", "HEAD"]},
            },
            {
                "Field": "source-ip",
                "SourceIpConfig": {"Values": ["10.0.0.0/8"]},
            },
        ],
        "Actions": [
            {"Type": "forward", "TargetGroupArn": RULES_LEGACY_TG_ARN, "Order": 2},
            {"Type": "jwt-validation", "Order": 1},
        ],
        "IsDefault": False,
        "Transforms": [],
    },
    {
        "RuleArn": RULES_PUBLIC_RULE_ARN,
        "Priority": "40",
        "Conditions": [
            {
                "Field": "path-pattern",
                "Values": ["/public/*"],
                "PathPatternConfig": {"Values": ["/public/*"]},
            },
            {
                "Field": "http-header",
                "HttpHeaderConfig": {
                    "HttpHeaderName": "User-Agent",
                    "RegexValues": ["^curl/.*$"],
                },
            },
        ],
        "Actions": [
            {
                "Type": "authenticate-cognito",
                "AuthenticateCognitoConfig": {
                    "UserPoolArn": "arn:aws:cognito-idp:us-east-1:123456789012:userpool/us-east-1_example",
                    "UserPoolClientId": "example-client",
                    "UserPoolDomain": "example",
                    "OnUnauthenticatedRequest": "allow",
                },
                "Order": 1,
            },
            {
                "Type": "forward",
                "TargetGroupArn": RULES_API_TG_ARN,
                "Order": 2,
                "ForwardConfig": {
                    "TargetGroups": [{"TargetGroupArn": RULES_API_TG_ARN, "Weight": 1}],
                },
            },
        ],
        "IsDefault": False,
        "Transforms": [],
    },
    {
        "RuleArn": RULES_DEFAULT_RULE_ARN,
        "Priority": "default",
        "Conditions": [],
        "Actions": [
            {
                "Type": "redirect",
                "Order": 1,
                "RedirectConfig": {
                    "Protocol": "HTTPS",
                    "Port": "443",
                    "Host": "#{host}",
                    "Path": "/#{path}",
                    "Query": "#{query}",
                    "StatusCode": "HTTP_301",
                },
            },
        ],
        "IsDefault": True,
        "Transforms": [],
    },
]
