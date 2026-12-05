DESCRIBE_SGS = [
    {
        "Description": "security group vpc2-id1",
        "GroupName": "sq-vpc2-id1",
        "IpPermissions": [
            {
                "FromPort": 80,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "203.0.113.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 80,
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 443,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "203.0.113.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 443,
                "UserIdGroupPairs": [],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-028e2522c72719996",
        "IpPermissionsEgress": [
            {
                "FromPort": 80,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 80,
                "UserIdGroupPairs": [],
            },
            {
                "IpProtocol": "-1",
                "IpRanges": [
                    {
                        "CidrIp": "8.8.8.8/32",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 443,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 443,
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-05326141848d1c681",
    },
    {
        "Description": "default VPC security group",
        "GroupName": "default",
        "IpPermissions": [
            {
                "IpProtocol": "-1",
                "IpRanges": [],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [
                    {
                        "GroupId": "sg-053dba35430032a0d",
                        "UserId": "000000000000",
                    },
                ],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-053dba35430032a0d",
        "IpPermissionsEgress": [
            {
                "IpProtocol": "-1",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-025873e026b9e8ee6",
    },
    {
        "Description": "security group vpc1-id1",
        "GroupName": "sq-vpc1-id1",
        "IpPermissions": [
            {
                "FromPort": 80,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "203.0.113.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 80,
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 443,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "203.0.113.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 443,
                "UserIdGroupPairs": [],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-06c795c66be8937be",
        "IpPermissionsEgress": [
            {
                "FromPort": 80,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 80,
                "UserIdGroupPairs": [],
            },
            {
                "IpProtocol": "-1",
                "IpRanges": [
                    {
                        "CidrIp": "8.8.8.8/32",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 443,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 443,
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-025873e026b9e8ee6",
    },
    {
        "Description": "default VPC security group",
        "GroupName": "default",
        "IpPermissions": [
            {
                "IpProtocol": "-1",
                "IpRanges": [],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [
                    {
                        "GroupId": "sg-0fd4fff275d63600f",
                        "UserId": "000000000000",
                    },
                ],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-0fd4fff275d63600f",
        "IpPermissionsEgress": [
            {
                "IpProtocol": "-1",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-05326141848d1c681",
    },
    {
        "Description": "web server security group",
        "GroupName": "web-server-sg",
        "IpPermissions": [
            {
                "FromPort": 22,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "10.0.0.0/8",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 22,
                "UserIdGroupPairs": [
                    {
                        "GroupId": "sg-028e2522c72719996",
                        "UserId": "000000000000",
                    },
                ],
            },
            {
                "FromPort": 80,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 80,
                "UserIdGroupPairs": [],
            },
            # The next two rules differ, yet their ports and protocol read
            # "222222tcp" when written without separators.
            {
                "FromPort": 22,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "192.0.2.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 2222,
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 222,
                "IpProtocol": "tcp",
                "IpRanges": [
                    {
                        "CidrIp": "198.51.100.0/24",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "ToPort": 222,
                "UserIdGroupPairs": [],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-web-server-12345",
        "IpPermissionsEgress": [
            {
                "IpProtocol": "-1",
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0",
                    },
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": [],
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-05326141848d1c681",
    },
]


# Rules that name IPv6 ranges and managed prefix lists, inbound and egress.
IPV6_AND_PREFIX_LIST_SGS = [
    {
        "Description": "IPv6 and prefix list rules",
        "GroupName": "dual-stack",
        "IpPermissions": [
            {
                "FromPort": 443,
                "IpProtocol": "tcp",
                "IpRanges": [],
                "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
                "PrefixListIds": [],
                "ToPort": 443,
                "UserIdGroupPairs": [],
            },
            {
                "FromPort": 22,
                "IpProtocol": "tcp",
                "IpRanges": [{"CidrIp": "10.0.0.0/8"}],
                "Ipv6Ranges": [{"CidrIpv6": "2001:db8::/32"}],
                "PrefixListIds": [{"PrefixListId": "pl-00000000000000001"}],
                "ToPort": 22,
                "UserIdGroupPairs": [],
            },
        ],
        "OwnerId": "000000000000",
        "GroupId": "sg-dualstack0000001",
        "IpPermissionsEgress": [
            {
                "IpProtocol": "-1",
                "IpRanges": [{"CidrIp": "0.0.0.0/0"}],
                "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
                "PrefixListIds": [{"PrefixListId": "pl-00000000000000002"}],
                "UserIdGroupPairs": [],
            },
        ],
        "VpcId": "vpc-00000000000000001",
    },
]
