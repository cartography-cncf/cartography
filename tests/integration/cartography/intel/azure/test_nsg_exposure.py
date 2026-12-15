"""
Tests that network security group rules gate the internet exposure of Azure VMs.

Each case loads one VM, its network interface, and its security groups through the
module's own transform and load functions, and then runs the exposure jobs.
"""

import pytest

from cartography.analysis.azure.analysis import AZURE_COMPUTE_ASSET_EXPOSURE_JOBS
from cartography.analysis.azure.analysis import AZURE_LB_EXPOSURE
from cartography.intel.azure import load_balancers
from cartography.intel.azure import network
from cartography.intel.azure.compute import load_vms
from cartography.util import run_typed_analysis_job
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_SUBSCRIPTION_ID = "00-00-00-00"
TEST_UPDATE_TAG = 123456789
COMMON_JOB_PARAMETERS = {
    "UPDATE_TAG": TEST_UPDATE_TAG,
    "AZURE_SUBSCRIPTION_ID": TEST_SUBSCRIPTION_ID,
}
VM_ID = "vm"
NIC_ID = "/networkInterfaces/nic"
VNET_ID = "vnet"
SUBNET_ID = "subnet"
LB_ID = "lb"
POOL_ID = "lb/pool"


def _rule(access, priority, ports="*", *, source="*", **overrides):
    return {
        "name": f"{access}-{priority}",
        "protocol": "Tcp",
        "direction": "Inbound",
        "access": access,
        "priority": priority,
        "source_port_range": "*",
        "destination_port_range": ports,
        "source_address_prefix": source,
        "destination_address_prefix": "*",
        **overrides,
    }


# The inbound rules that Azure adds to every network security group.
DEFAULT_RULES = [
    _rule("Allow", 65000, source="VirtualNetwork", protocol="*"),
    _rule("Allow", 65001, source="AzureLoadBalancer", protocol="*"),
    _rule("Deny", 65500, protocol="*"),
]
ALLOW_HTTPS = _rule("Allow", 100, "443")


def _load_nsgs(neo4j_session, nsgs):
    raw = [
        {
            "id": nsg_id,
            "name": nsg_id,
            "security_rules": [
                {**rule, "id": f"{nsg_id}/rules/{i}"} for i, rule in enumerate(rules)
            ],
            "default_security_rules": [
                {**rule, "id": f"{nsg_id}/defaults/{i}"}
                for i, rule in enumerate(DEFAULT_RULES)
            ],
        }
        for nsg_id, rules in nsgs.items()
    ]
    network.load_network_security_groups(
        neo4j_session,
        network.transform_network_security_groups(raw),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
    )
    network.load_network_security_rules(
        neo4j_session,
        network.transform_network_security_rules(raw),
        TEST_SUBSCRIPTION_ID,
        TEST_UPDATE_TAG,
    )


def _load_vm(neo4j_session, *, nic_rules=None, subnet_rules=None, public_ip=True):
    """Load a VM. A rule list of None means no security group at that level."""
    neo4j_session.run("MATCH (n) DETACH DELETE n")
    neo4j_session.run(
        "CREATE (:AzureSubscription{id: $id, lastupdated: $tag})",
        id=TEST_SUBSCRIPTION_ID,
        tag=TEST_UPDATE_TAG,
    )
    args = (TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    nsgs = {
        nsg_id: rules
        for nsg_id, rules in (("nic-nsg", nic_rules), ("subnet-nsg", subnet_rules))
        if rules is not None
    }
    _load_nsgs(neo4j_session, nsgs)
    load_vms(
        neo4j_session,
        TEST_SUBSCRIPTION_ID,
        [{"id": VM_ID, "name": VM_ID}],
        TEST_UPDATE_TAG,
    )
    network.load_virtual_networks(
        neo4j_session, [{"id": VNET_ID, "name": VNET_ID}], *args
    )
    network.load_subnets(
        neo4j_session, [{"id": SUBNET_ID, "name": SUBNET_ID}], VNET_ID, *args
    )
    if subnet_rules is not None:
        network.load_subnet_nsg_relationships(
            neo4j_session,
            [{"NODE_ID": SUBNET_ID, "NSG_ID": "subnet-nsg"}],
            VNET_ID,
            TEST_UPDATE_TAG,
        )
    network.load_public_ip_addresses(
        neo4j_session, [{"id": "pip", "ip_address": "52.1.2.3"}], *args
    )
    nic = {
        "id": NIC_ID,
        "virtual_machine": {"id": VM_ID},
        "ip_configurations": [
            {
                "subnet": {"id": SUBNET_ID},
                "public_ip_address": {"id": "pip"} if public_ip else None,
            }
        ],
    }
    if nic_rules is not None:
        nic["network_security_group"] = {"id": "nic-nsg"}
    network.load_network_interfaces(
        neo4j_session, network.transform_network_interfaces([nic]), *args
    )


def _load_lb(neo4j_session, *, rules=(), nat_rules=()):
    """Load an internet-facing load balancer in front of the VM's network interface."""
    lb = {
        "id": LB_ID,
        "name": LB_ID,
        "frontend_ip_configurations": [
            {"id": "lb/frontend", "public_ip_address": {"id": "pip"}}
        ],
        "backend_address_pools": [
            {
                "id": POOL_ID,
                "backend_ip_configurations": [
                    {"id": f"{NIC_ID}/ipConfigurations/ipconfig1"}
                ],
            }
        ],
        "load_balancing_rules": [
            {
                "id": f"lb/rules/{i}",
                "protocol": protocol,
                "frontend_port": 80,
                "backend_port": port,
                "backend_address_pool": {"id": POOL_ID},
            }
            for i, (protocol, port) in enumerate(rules)
        ],
        "inbound_nat_rules": [
            {"id": f"lb/nat/{i}", "protocol": protocol, "backend_port": port}
            for i, (protocol, port) in enumerate(nat_rules)
        ],
    }
    args = (TEST_SUBSCRIPTION_ID, TEST_UPDATE_TAG)
    load_balancers.load_load_balancers(
        neo4j_session, load_balancers.transform_load_balancers([lb]), *args
    )
    for transform, load in (
        (load_balancers.transform_frontend_ips, load_balancers.load_frontend_ips),
        (load_balancers.transform_backend_pools, load_balancers.load_backend_pools),
        (load_balancers.transform_rules, load_balancers.load_rules),
        (
            load_balancers.transform_inbound_nat_rules,
            load_balancers.load_inbound_nat_rules,
        ),
    ):
        load(neo4j_session, transform(lb), LB_ID, *args)


def _run_exposure_jobs(neo4j_session):
    for job in (*AZURE_COMPUTE_ASSET_EXPOSURE_JOBS, AZURE_LB_EXPOSURE):
        run_typed_analysis_job(job, neo4j_session, COMMON_JOB_PARAMETERS)


def _vm_exposure(neo4j_session):
    vm = neo4j_session.run(
        "MATCH (vm:AzureVirtualMachine) "
        "RETURN vm.exposed_internet AS exposed, vm.exposed_internet_type AS type",
    ).single(strict=True)
    return vm["exposed"], vm["type"]


@pytest.mark.parametrize(
    "nic_rules, subnet_rules, exposed",
    [
        pytest.param(None, None, True, id="no-security-group"),
        pytest.param([], None, False, id="nic-default-deny"),
        pytest.param(None, [], False, id="subnet-default-deny"),
        pytest.param([ALLOW_HTTPS], None, True, id="nic-allows"),
        pytest.param(None, [ALLOW_HTTPS], True, id="subnet-allows"),
        pytest.param([ALLOW_HTTPS], [], False, id="subnet-blocks-what-nic-allows"),
        pytest.param([], [ALLOW_HTTPS], False, id="nic-blocks-what-subnet-allows"),
        pytest.param([ALLOW_HTTPS], [ALLOW_HTTPS], True, id="both-allow-same-port"),
        pytest.param(
            [ALLOW_HTTPS],
            [_rule("Allow", 100, "22")],
            False,
            id="levels-allow-different-ports",
        ),
        pytest.param(
            [_rule("Allow", 100, "20-30")],
            [_rule("Allow", 100, "25-40")],
            True,
            id="levels-allow-overlapping-ranges",
        ),
        pytest.param(
            [_rule("Allow", 100, "443")],
            [_rule("Allow", 100, "443", protocol="Udp")],
            False,
            id="levels-allow-different-protocols",
        ),
        pytest.param(
            [_rule("Deny", 90, "443"), ALLOW_HTTPS],
            None,
            False,
            id="deny-evaluated-before-allow",
        ),
        pytest.param(
            [ALLOW_HTTPS, _rule("Deny", 200)],
            None,
            True,
            id="deny-evaluated-after-allow",
        ),
        pytest.param(
            [_rule("Deny", 90, "0-1000"), _rule("Allow", 100, "22-2000")],
            None,
            True,
            id="deny-covers-part-of-allowed-range",
        ),
        pytest.param(
            [
                _rule("Deny", 80, "0-100"),
                _rule("Deny", 90, "101-65535"),
                _rule("Allow", 100),
            ],
            None,
            False,
            id="denies-cover-allowed-range-together",
        ),
        pytest.param(
            [_rule("Deny", 90, protocol="Udp"), ALLOW_HTTPS],
            None,
            True,
            id="deny-for-other-protocol",
        ),
        pytest.param(
            [_rule("Deny", 90, source="203.0.113.0/24"), ALLOW_HTTPS],
            None,
            True,
            id="deny-for-some-sources",
        ),
        pytest.param(
            [_rule("Deny", 90, destination_address_prefix="10.0.0.9"), ALLOW_HTTPS],
            None,
            True,
            id="deny-for-some-destinations",
        ),
        pytest.param(
            [_rule("Deny", 90, source_port_range="1024"), ALLOW_HTTPS],
            None,
            True,
            id="deny-for-some-source-ports",
        ),
        pytest.param(
            [_rule("Allow", 100, "22", source="203.0.113.7")],
            None,
            False,
            id="allow-for-one-address",
        ),
        pytest.param(
            [_rule("Allow", 100, "22", source="Internet")],
            None,
            True,
            id="allow-internet-service-tag",
        ),
        pytest.param(
            [_rule("Allow", 100, "22", source="::/0")],
            None,
            True,
            id="allow-all-ipv6",
        ),
        pytest.param(
            [
                _rule("Deny", 90, source="::/0"),
                _rule("Allow", 100, "22", source="::/0"),
            ],
            None,
            False,
            id="ipv6-deny-blocks-ipv6-allow",
        ),
        pytest.param(
            [_rule("Deny", 90, source="::/0"), ALLOW_HTTPS],
            None,
            True,
            id="ipv6-deny-leaves-ipv4-open",
        ),
        pytest.param(
            [_rule("Deny", 90, source="0.0.0.0/0"), ALLOW_HTTPS],
            None,
            True,
            id="ipv4-deny-leaves-ipv6-open",
        ),
        pytest.param(
            [
                _rule("Deny", 80, source="0.0.0.0/0"),
                _rule("Deny", 90, source="::/0"),
                ALLOW_HTTPS,
            ],
            None,
            False,
            id="ipv4-and-ipv6-denies-together",
        ),
        pytest.param(
            [_rule("Deny", 90, destination_address_prefix="::/0"), ALLOW_HTTPS],
            None,
            True,
            id="deny-for-ipv6-destinations",
        ),
        pytest.param(
            [_rule("Allow", 100, "443", source="0.0.0.0/0")],
            [_rule("Allow", 100, "443", source="::/0")],
            False,
            id="levels-allow-different-address-families",
        ),
        pytest.param(
            [
                _rule(
                    "Allow",
                    100,
                    None,
                    source=None,
                    destination_port_ranges=["22", "8000-8100"],
                    source_address_prefixes=["203.0.113.7", "0.0.0.0/0"],
                )
            ],
            None,
            True,
            id="allow-with-plural-fields",
        ),
        pytest.param(
            [_rule("Allow", 100, direction="Outbound")],
            None,
            False,
            id="outbound-allow",
        ),
        pytest.param(
            [_rule("Allow", 100, protocol="Icmp")],
            None,
            False,
            id="allow-ping-only",
        ),
    ],
)
def test_nsg_rules_gate_direct_exposure(
    neo4j_session, nic_rules, subnet_rules, exposed
):
    # Arrange
    _load_vm(neo4j_session, nic_rules=nic_rules, subnet_rules=subnet_rules)

    # Act
    _run_exposure_jobs(neo4j_session)

    # Assert
    assert _vm_exposure(neo4j_session) == (exposed, ["direct"] if exposed else None)


def test_nsg_without_synced_rules_does_not_hide_exposure(neo4j_session):
    # Arrange: Azure always returns default rules, so none means missing data.
    _load_vm(neo4j_session, nic_rules=[])
    neo4j_session.run("MATCH (rule:AzureNetworkSecurityRule) DETACH DELETE rule")

    # Act
    _run_exposure_jobs(neo4j_session)

    # Assert
    assert _vm_exposure(neo4j_session) == (True, ["direct"])


@pytest.mark.parametrize(
    "nic_rules, lb_rules, nat_rules, exposed",
    [
        pytest.param(None, [("Tcp", 443)], [], True, id="no-security-group"),
        pytest.param([], [("Tcp", 443)], [], False, id="default-deny"),
        pytest.param([ALLOW_HTTPS], [("Tcp", 443)], [], True, id="port-allowed"),
        pytest.param([ALLOW_HTTPS], [("Tcp", 8080)], [], False, id="port-blocked"),
        pytest.param([ALLOW_HTTPS], [("Udp", 443)], [], False, id="protocol-blocked"),
        pytest.param(
            [ALLOW_HTTPS],
            [("Tcp", 8080), ("Tcp", 443)],
            [],
            True,
            id="one-of-two-ports-allowed",
        ),
        pytest.param([ALLOW_HTTPS], [("All", 0)], [], True, id="all-ports-rule"),
        pytest.param([], [("All", 0)], [], False, id="all-ports-rule-default-deny"),
        pytest.param(
            [ALLOW_HTTPS],
            [("Tcp", 8080)],
            [("Tcp", 443)],
            True,
            id="nat-rule-port-allowed",
        ),
        pytest.param([ALLOW_HTTPS], [], [], True, id="no-rules-synced"),
        pytest.param([], [], [], False, id="no-rules-synced-default-deny"),
    ],
)
def test_nsg_rules_gate_load_balancer_exposure(
    neo4j_session, nic_rules, lb_rules, nat_rules, exposed
):
    # Arrange
    _load_vm(neo4j_session, nic_rules=nic_rules, public_ip=False)
    _load_lb(neo4j_session, rules=lb_rules, nat_rules=nat_rules)

    # Act
    _run_exposure_jobs(neo4j_session)

    # Assert
    assert _vm_exposure(neo4j_session) == (exposed, ["lb"] if exposed else None)
    assert check_rels(
        neo4j_session,
        "AzureLoadBalancer",
        "id",
        "AzureVirtualMachine",
        "id",
        "EXPOSE",
        rel_direction_right=True,
    ) == ({(LB_ID, VM_ID)} if exposed else set())
    # The security group filters the VM, so the load balancer itself stays exposed.
    assert check_nodes(
        neo4j_session, "AzureLoadBalancer", ["id", "exposed_internet"]
    ) == {(LB_ID, True)}


def test_exposure_is_withdrawn_when_a_deny_rule_appears(neo4j_session):
    # Arrange
    _load_vm(neo4j_session, nic_rules=[ALLOW_HTTPS], public_ip=False)
    _load_lb(neo4j_session, rules=[("Tcp", 443)])
    _run_exposure_jobs(neo4j_session)
    assert _vm_exposure(neo4j_session) == (True, ["lb"])

    # Act
    _load_nsgs(neo4j_session, {"nic-nsg": [ALLOW_HTTPS, _rule("Deny", 90)]})
    next_sync = {**COMMON_JOB_PARAMETERS, "UPDATE_TAG": TEST_UPDATE_TAG + 1}
    for job in (*AZURE_COMPUTE_ASSET_EXPOSURE_JOBS, AZURE_LB_EXPOSURE):
        run_typed_analysis_job(job, neo4j_session, next_sync)

    # Assert
    assert _vm_exposure(neo4j_session) == (False, None)
    assert not check_rels(
        neo4j_session,
        "AzureLoadBalancer",
        "id",
        "AzureVirtualMachine",
        "id",
        "EXPOSE",
        rel_direction_right=True,
    )
