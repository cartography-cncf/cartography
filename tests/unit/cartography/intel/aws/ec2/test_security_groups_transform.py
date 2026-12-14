from cartography.intel.aws.ec2.security_groups import transform_ec2_security_group_data


def test_transform_loads_ipv6_ranges():
    """An IPv6-only wildcard rule must still produce an AWSIpRange.

    AWS returns v4 and v6 ranges in two separate lists. Reading only `IpRanges` left
    every IPv6 rule without a range node, so a `::/0` check on the rule could never
    match regardless of what the security group actually allowed.
    """
    data = [
        {
            "GroupId": "sg-1",
            "GroupName": "v6-open",
            "IpPermissions": [
                {
                    "IpProtocol": "tcp",
                    "FromPort": 443,
                    "ToPort": 443,
                    "IpRanges": [],
                    "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
                    "UserIdGroupPairs": [],
                },
            ],
            "IpPermissionsEgress": [],
        },
    ]

    result = transform_ec2_security_group_data(data)

    assert [(r["RuleId"], r["RangeId"]) for r in result.ranges] == [
        ("sg-1/IpPermissions/443/443/tcp", "::/0"),
    ]


def test_transform_loads_both_ip_versions():
    """v4 and v6 ranges on the same rule both survive the transform."""
    data = [
        {
            "GroupId": "sg-2",
            "GroupName": "both",
            "IpPermissions": [
                {
                    "IpProtocol": "-1",
                    "FromPort": None,
                    "ToPort": None,
                    "IpRanges": [{"CidrIp": "0.0.0.0/0"}],
                    "Ipv6Ranges": [{"CidrIpv6": "::/0"}],
                    "UserIdGroupPairs": [],
                },
            ],
            "IpPermissionsEgress": [],
        },
    ]

    result = transform_ec2_security_group_data(data)

    assert {(r["RuleId"], r["RangeId"]) for r in result.ranges} == {
        ("sg-2/IpPermissions/None/None/-1", "0.0.0.0/0"),
        ("sg-2/IpPermissions/None/None/-1", "::/0"),
    }
