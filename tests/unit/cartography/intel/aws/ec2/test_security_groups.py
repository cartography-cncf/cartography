from unittest.mock import MagicMock

from cartography.intel.aws.ec2 import security_groups
from cartography.models.aws.ec2.security_group_rules import EC2PrefixListSchema
from tests.data.aws.ec2.security_groups import IPV6_AND_PREFIX_LIST_SGS

HTTPS_RULE = "sg-dualstack0000001/IpPermissions/443/443/tcp"
SSH_RULE = "sg-dualstack0000001/IpPermissions/22/22/tcp"
EGRESS_RULE = "sg-dualstack0000001/IpPermissionsEgress/None/None/-1"


def _prefix_list_rows(load):
    return [
        call.args[2]
        for call in load.call_args_list
        if isinstance(call.args[1], EC2PrefixListSchema)
    ]


def test_transform_ec2_security_group_data_keeps_four_fields():
    # Act
    data = security_groups.transform_ec2_security_group_data(IPV6_AND_PREFIX_LIST_SGS)

    # Assert - a caller that unpacks the four fields still works
    groups, inbound_rules, egress_rules, ranges = data
    assert data._fields == ("groups", "inbound_rules", "egress_rules", "ranges")
    assert [group["GroupId"] for group in groups] == ["sg-dualstack0000001"]
    assert [rule["RuleId"] for rule in inbound_rules] == [HTTPS_RULE, SSH_RULE]
    assert [rule["RuleId"] for rule in egress_rules] == [EGRESS_RULE]
    assert ranges == [
        {"RangeId": "::/0", "RuleId": HTTPS_RULE, "Family": "ipv6"},
        {"RangeId": "10.0.0.0/8", "RuleId": SSH_RULE, "Family": "ipv4"},
        {"RangeId": "2001:db8::/32", "RuleId": SSH_RULE, "Family": "ipv6"},
        {"RangeId": "0.0.0.0/0", "RuleId": EGRESS_RULE, "Family": "ipv4"},
        {"RangeId": "::/0", "RuleId": EGRESS_RULE, "Family": "ipv6"},
    ]


def test_transform_ec2_security_group_prefix_lists():
    # Act
    prefix_lists = security_groups.transform_ec2_security_group_prefix_lists(
        IPV6_AND_PREFIX_LIST_SGS
    )

    # Assert - inbound and egress rules, with the rule IDs of the rule transform
    assert prefix_lists == [
        {"PrefixListId": "pl-00000000000000001", "RuleId": SSH_RULE},
        {"PrefixListId": "pl-00000000000000002", "RuleId": EGRESS_RULE},
    ]


def test_load_ec2_security_groupinfo_prefix_lists_are_optional(mocker):
    # Arrange
    load = mocker.patch("cartography.intel.aws.ec2.security_groups.load")
    mocker.patch("cartography.intel.aws.ec2.security_groups.load_ip_rules")
    mocker.patch("cartography.intel.aws.ec2.security_groups.load_ip_ranges")
    data = security_groups.Ec2SecurityGroupData([], [], [], [])
    prefix_lists = [{"PrefixListId": "pl-00000000000000001", "RuleId": SSH_RULE}]

    # Act - first the call shape from before the prefix_lists argument existed
    security_groups.load_ec2_security_groupinfo(
        MagicMock(), data, "us-east-1", "000000000000", 1
    )
    security_groups.load_ec2_security_groupinfo(
        MagicMock(), data, "us-east-1", "000000000000", 1, prefix_lists
    )

    # Assert
    assert _prefix_list_rows(load) == [[], prefix_lists]


def test_sync_ec2_security_groupinfo_loads_prefix_lists(mocker):
    # Arrange
    mocker.patch(
        "cartography.intel.aws.ec2.security_groups.get_ec2_security_group_data",
        return_value=IPV6_AND_PREFIX_LIST_SGS,
    )
    load_groupinfo = mocker.patch(
        "cartography.intel.aws.ec2.security_groups.load_ec2_security_groupinfo"
    )
    mocker.patch(
        "cartography.intel.aws.ec2.security_groups.cleanup_ec2_security_groupinfo"
    )

    # Act
    security_groups.sync_ec2_security_groupinfo(
        MagicMock(),
        MagicMock(),
        ["us-east-1"],
        "000000000000",
        1,
        {"UPDATE_TAG": 1, "AWS_ID": "000000000000"},
    )

    # Assert - the sync passes the prefix lists of the region to the load
    assert load_groupinfo.call_args.args[5] == [
        {"PrefixListId": "pl-00000000000000001", "RuleId": SSH_RULE},
        {"PrefixListId": "pl-00000000000000002", "RuleId": EGRESS_RULE},
    ]
