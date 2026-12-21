import datetime

TARGET_GROUPS = [
    {
        "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/instance-tg/1234567890abcdef",
        "TargetGroupName": "instance-tg",
        "TargetType": "instance",
        "Targets": ["i-0f76fade"],
        "Port": 80,
        "Protocol": "HTTP",
        "VpcId": "vpc-12345",
    },
    {
        "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/ip-tg/abcdef1234567890",
        "TargetGroupName": "ip-tg",
        "TargetType": "ip",
        "Targets": ["10.0.0.1"],
        "Port": 443,
        "Protocol": "HTTPS",
        "VpcId": "vpc-12345",
    },
    {
        # Lambda target groups don't have Port (Port is None in AWS API)
        "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/lambda-tg/fedcba0987654321",
        "TargetGroupName": "lambda-tg",
        "TargetType": "lambda",
        "Targets": ["arn:aws:lambda:us-east-1:000000000000:function:example"],
        "Protocol": "HTTPS",
    },
    {
        # ALB targets require TCP/TLS protocol on NLB (not HTTP/HTTPS)
        "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/alb-tg/0123456789abcdef",
        "TargetGroupName": "alb-tg",
        "TargetType": "alb",
        "Targets": [
            "arn:aws:elasticloadbalancing:us-east-1:000000000000:loadbalancer/app/target-alb/1234567890abcdef"
        ],
        "Port": 80,
        "Protocol": "TCP",
        "VpcId": "vpc-12345",
    },
]

# 'TargetGroups': [
#         'TargetGroupArn': 'string',
#         ...
#         'TargetType': 'instance'|'ip'|'lambda'|'alb',
#         'Targets': ["i-0f76fade"]
#     ]

LOAD_BALANCER_LISTENERS = [
    {
        "ListenerArn": "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/myawesomeloadb/LBId/ListId",
        "Port": 443,
        "Protocol": "HTTPS",
        "TargetGroupArn": "arn:aws:ec2:us-east-1:012345678912:targetgroup",
    },
]

# Listener fields
# 'Listeners': [
#     {
#         'ListenerArn': 'string',
#         'LoadBalancerArn': 'string',
#         'Port': 123,
#         'Protocol': 'HTTP''HTTPS''TCP''TLS''UDP''TCP_UDP',
#         'Certificates': [
#             {
#                 'CertificateArn': 'string',
#                 'IsDefault': TrueFalse
#             },
#         ],
#         'SslPolicy': 'string',
#         'DefaultActions': [
#             {
#                 'Type': 'forward''authenticate-oidc''authenticate-cognito''redirect''fixed-response',
#                 'TargetGroupArn': 'string', # Used with forward
#                 'AuthenticateOidcConfig': {
#                     'Issuer': 'string',
#                     'AuthorizationEndpoint': 'string',
#                     'TokenEndpoint': 'string',
#                     'UserInfoEndpoint': 'string',
#                     'ClientId': 'string',
#                     'ClientSecret': 'string',
#                     'SessionCookieName': 'string',
#                     'Scope': 'string',
#                     'SessionTimeout': 123,
#                     'AuthenticationRequestExtraParams': {
#                         'string': 'string'
#                     },
#                     'OnUnauthenticatedRequest': 'deny''allow''authenticate',
#                     'UseExistingClientSecret': TrueFalse
#                 },
#                 'AuthenticateCognitoConfig': {
#                     'UserPoolArn': 'string',
#                     'UserPoolClientId': 'string',
#                     'UserPoolDomain': 'string',
#                     'SessionCookieName': 'string',
#                     'Scope': 'string',
#                     'SessionTimeout': 123,
#                     'AuthenticationRequestExtraParams': {
#                         'string': 'string'
#                     },
#                     'OnUnauthenticatedRequest': 'deny''allow''authenticate'
#                 },
#                 'Order': 123,
#                 'RedirectConfig': {
#                     'Protocol': 'string',
#                     'Port': 'string',
#                     'Host': 'string',
#                     'Path': 'string',
#                     'Query': 'string',
#                     'StatusCode': 'HTTP_301''HTTP_302'
#                 },
#                 'FixedResponseConfig': {
#                     'MessageBody': 'string',
#                     'StatusCode': 'string',
#                     'ContentType': 'string'
#                 }
#             },
#         ]
#     },
# ],

LOAD_BALANCER_DATA = [
    {
        "DNSName": "myawesomeloadbalancer.amazonaws.com",
        "CreatedTime": "10-27-2019 12:35AM",
        "LoadBalancerName": "myawesomeloadbalancer",
        "Type": "application",
        "Scheme": "internet-facing",
        "AvailabilityZones": [
            {
                "ZoneName": "myAZ",
                "SubnetId": "mysubnetIdA",
                "LoadBalancerAddresses": [
                    {
                        "IpAddress": "50.0.1.0",
                        "AllocationId": "someId",
                    },
                ],
            },
        ],
        "SecurityGroups": ["sg-123456", "sg-234567"],
        "Listeners": LOAD_BALANCER_LISTENERS,
        "TargetGroups": TARGET_GROUPS,
    },
    # Entry with missing DNSName to test skip/warning logic
    {
        "CreatedTime": "10-27-2019 12:35AM",
        "LoadBalancerName": "missingdnsnamelb",
        "Type": "application",
        "Scheme": "internet-facing",
        "AvailabilityZones": [
            {
                "ZoneName": "myAZ",
                "SubnetId": "mysubnetIdB",
                "LoadBalancerAddresses": [
                    {
                        "IpAddress": "50.0.2.0",
                        "AllocationId": "someId2",
                    },
                ],
            },
        ],
        "SecurityGroups": ["sg-345678"],
        "Listeners": LOAD_BALANCER_LISTENERS,
        "TargetGroups": TARGET_GROUPS,
    },
]

# 'LoadBalancers': [
#     {
#         'LoadBalancerArn': 'string',
#         'DNSName': 'string',
#         'CanonicalHostedZoneId': 'string',
#         'CreatedTime': datetime(2015, 1, 1),
#         'LoadBalancerName': 'string',
#         'Scheme': 'internet-facing''internal',
#         'VpcId': 'string',
#         'State': {
#             'Code': 'active''provisioning''active_impaired''failed',
#             'Reason': 'string'
#         },
#         'Type': 'application''network',
#         'AvailabilityZones': [
#             {
#                 'ZoneName': 'string',
#                 'SubnetId': 'string',
#                 'LoadBalancerAddresses': [
#                     {
#                         'IpAddress': 'string',
#                         'AllocationId': 'string'
#                     },
#                 ]
#             },
#         ],
#         'SecurityGroups': [
#             'string',
#         ],
#         'IpAddressType': 'ipv4''dualstack'
#         'Listeners': [
#             {
#                 'ListenerArn': 'string',
#                 'LoadBalancerArn': 'string',
#                 'Port': 123,
#                 'Protocol': 'HTTP'|'HTTPS'|'TCP'|'TLS'|'UDP'|'TCP_UDP',
#                 'Certificates': [
#                     {
#                         'CertificateArn': 'string',
#                         'IsDefault': True|False
#                     },
#                 ],
#                 'SslPolicy': 'string',
#                 'DefaultActions': [
#                     {
#                         "TargetGroupArn": "arn:aws:elasticloadbalancing:us-east-1:XXXXXXXXXXXX:targetgroup/Y",
#                         "Type": "forward"
#                     }
#                 ]
#             }
#         ],
#         'TargetGroups': [
#             'TargetGroupArn': 'string',
#             ...
#             'TargetType': 'instance'|'ip'|'lambda',
#             'Targets': ["i-0f76fade"]
#         ]
#     },
# ],

DESCRIBE_LOAD_BALANCERS = {
    "LoadBalancerDescriptions": [
        {
            "LoadBalancerName": "test-lb-1",
            "DNSName": "test-lb-1-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneName": "test-lb-1-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneNameID": "Z35SXDOTRQ7X7K",
            "Scheme": "internet-facing",
            "CreatedTime": "2024-01-01T00:00:00.000Z",
            "VPCId": "vpc-0aaaaaaaaaaaaaaa1",
            "SecurityGroups": ["SOME_GROUP_ID_2", "THIS_IS_A_SG_ID"],
            "Instances": [
                {"InstanceId": "i-01"},
                {"InstanceId": "i-02"},
            ],
            "SourceSecurityGroup": {
                "GroupName": "default",
                "OwnerAlias": "abcdef",
            },
            "ListenerDescriptions": [
                {
                    "Listener": {
                        "LoadBalancerPort": 80,
                        "Protocol": "HTTP",
                        "InstancePort": 8080,
                        "InstanceProtocol": "HTTP",
                    },
                    "PolicyNames": ["test-policy-1"],
                },
                {
                    "Listener": {
                        "LoadBalancerPort": 443,
                        "Protocol": "HTTPS",
                        "InstancePort": 8443,
                        "InstanceProtocol": "HTTPS",
                    },
                    "PolicyNames": ["test-policy-2"],
                },
            ],
        },
        {
            "LoadBalancerName": "test-lb-2",
            "DNSName": "test-lb-2-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneName": "test-lb-2-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneNameID": "Z35SXDOTRQ7X7K",
            "Scheme": "internal",
            "CreatedTime": "2024-01-02T00:00:00.000Z",
            "Instances": [
                {"InstanceId": "i-03"},
            ],
            "ListenerDescriptions": [
                {
                    "Listener": {
                        "LoadBalancerPort": 8080,
                        "Protocol": "TCP",
                        "InstancePort": 8080,
                        "InstanceProtocol": "TCP",
                    },
                    "PolicyNames": ["test-policy-3"],
                },
            ],
        },
    ],
}

# Raw DescribeSecurityGroups and DescribeLoadBalancers responses for Classic Load
# Balancer exposure. AWS reports SourceSecurityGroup by name and owner only, and
# group names are unique only within a VPC:
# - namesake-clb uses the closed group web-lb in vpc-0aaaaaaaaaaaaaaa1. Another
#   group named web-lb in vpc-0aaaaaaaaaaaaaaa2 opens port 80 to the internet.
# - second-group-clb reports its closed group api-lb as SourceSecurityGroup, and
#   also carries public-lb, which opens port 80 to the internet.
CLB_EXPOSURE_DESCRIBE_SECURITY_GROUPS = {
    "SecurityGroups": [
        {
            "GroupId": group_id,
            "GroupName": group_name,
            "Description": f"{group_name} load balancer group",
            "OwnerId": "000000000000",
            "VpcId": vpc_id,
            "SecurityGroupArn": f"arn:aws:ec2:us-east-1:000000000000:security-group/{group_id}",
            "IpPermissions": [
                {
                    "IpProtocol": "tcp",
                    "FromPort": 80,
                    "ToPort": 80,
                    "UserIdGroupPairs": [],
                    "IpRanges": [{"CidrIp": cidr, "Description": "HTTP"}],
                    "Ipv6Ranges": [],
                    "PrefixListIds": [],
                },
            ],
            "IpPermissionsEgress": [
                {
                    "IpProtocol": "-1",
                    "UserIdGroupPairs": [],
                    "IpRanges": [{"CidrIp": "0.0.0.0/0"}],
                    "Ipv6Ranges": [],
                    "PrefixListIds": [],
                },
            ],
        }
        for group_id, group_name, vpc_id, cidr in (
            (
                "sg-0aaaaaaaaaaaaaaa1",
                "web-lb",
                "vpc-0aaaaaaaaaaaaaaa1",
                "203.0.113.0/24",
            ),
            ("sg-0aaaaaaaaaaaaaaa2", "web-lb", "vpc-0aaaaaaaaaaaaaaa2", "0.0.0.0/0"),
            (
                "sg-0aaaaaaaaaaaaaaa3",
                "api-lb",
                "vpc-0aaaaaaaaaaaaaaa1",
                "203.0.113.0/24",
            ),
            ("sg-0aaaaaaaaaaaaaaa4", "public-lb", "vpc-0aaaaaaaaaaaaaaa1", "0.0.0.0/0"),
        )
    ],
}

CLB_EXPOSURE_DESCRIBE_LOAD_BALANCERS = {
    "LoadBalancerDescriptions": [
        {
            "LoadBalancerName": name,
            "DNSName": f"{name}-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneName": f"{name}-1234567890.us-east-1.elb.amazonaws.com",
            "CanonicalHostedZoneNameID": "Z35SXDOTRQ7X7K",
            "ListenerDescriptions": [
                {
                    "Listener": {
                        "Protocol": "HTTP",
                        "LoadBalancerPort": 80,
                        "InstanceProtocol": "HTTP",
                        "InstancePort": 80,
                    },
                    "PolicyNames": [],
                },
            ],
            "Policies": {
                "AppCookieStickinessPolicies": [],
                "LBCookieStickinessPolicies": [],
                "OtherPolicies": [],
            },
            "BackendServerDescriptions": [],
            "AvailabilityZones": ["us-east-1a"],
            "Subnets": ["subnet-0aaaaaaaaaaaaaaa1"],
            "VPCId": "vpc-0aaaaaaaaaaaaaaa1",
            "Instances": [],
            "HealthCheck": {
                "Target": "HTTP:80/",
                "Interval": 30,
                "Timeout": 5,
                "UnhealthyThreshold": 2,
                "HealthyThreshold": 10,
            },
            "SourceSecurityGroup": {
                "OwnerAlias": "000000000000",
                "GroupName": source_group_name,
            },
            "SecurityGroups": security_groups,
            "CreatedTime": datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc),
            "Scheme": "internet-facing",
        }
        for name, source_group_name, security_groups in (
            ("namesake-clb", "web-lb", ["sg-0aaaaaaaaaaaaaaa1"]),
            (
                "second-group-clb",
                "api-lb",
                ["sg-0aaaaaaaaaaaaaaa3", "sg-0aaaaaaaaaaaaaaa4"],
            ),
        )
    ],
}
