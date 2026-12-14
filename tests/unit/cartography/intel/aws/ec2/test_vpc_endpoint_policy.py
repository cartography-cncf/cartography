from cartography.intel.aws.ec2.vpc_endpoint import transform_vpc_endpoint_data


def test_endpoint_wildcard_belongs_to_the_allow_statement():
    policies = [
        {
            "Statement": [
                {"Effect": "Deny", "Principal": "*"},
                {"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::123:root"}},
            ]
        },
        {
            "Statement": {
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-example"}},
            }
        },
        "invalid JSON",
    ]
    endpoints = [
        {"VpcEndpointId": str(i), "PolicyDocument": policy}
        for i, policy in enumerate(policies)
    ]
    rows = transform_vpc_endpoint_data(endpoints).vpc_endpoint_list
    assert [row["AllowsWildcardPrincipal"] for row in rows] == [False, True, None]
