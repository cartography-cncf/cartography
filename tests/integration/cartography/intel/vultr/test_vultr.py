import copy
from unittest.mock import patch

import pytest
import requests

import cartography.intel.ontology.publicips
import cartography.intel.vultr
import tests.data.vultr.api as api
from cartography.config import Config
from tests.integration.cartography.intel.vultr.fake_api import FakeVultrSession
from tests.integration.util import check_nodes
from tests.integration.util import check_rels

TEST_UPDATE_TAG = 123456789
ACCOUNT_ID = api.ACCOUNT_EMAIL


def _run_sync(neo4j_session, session, update_tag=TEST_UPDATE_TAG, account_id=None):
    config = Config(
        neo4j_uri="bolt://localhost:7687",
        update_tag=update_tag,
        vultr_api_key="fake-api-key",
        vultr_account_id=account_id,
    )
    with patch.object(
        cartography.intel.vultr,
        "build_session",
        return_value=session,
    ):
        cartography.intel.vultr.start_vultr_ingestion(neo4j_session, config)


def test_sync_vultr(neo4j_session):
    _run_sync(neo4j_session, FakeVultrSession(api.API_RESPONSES))

    assert check_nodes(neo4j_session, "VultrAccount", ["id", "name"]) == {
        (ACCOUNT_ID, "Example Owner"),
    }

    # Both pages of instances are ingested; credentials are not.
    assert check_nodes(
        neo4j_session,
        "VultrInstance",
        ["id", "label", "hostname", "main_ip", "power_status"],
    ) == {
        (
            api.INSTANCE_ID,
            "edge-mini",
            "edge-mini.example.com",
            "192.0.2.10",
            "running",
        ),
        (api.INSTANCE_ID_2, None, "builder", None, "stopped"),
    }
    leaked = neo4j_session.run(
        "MATCH (i:VultrInstance) "
        "WHERE i.default_password IS NOT NULL OR i.kvm IS NOT NULL "
        "RETURN count(i) AS n",
    ).single()["n"]
    assert leaked == 0

    assert check_rels(
        neo4j_session,
        "VultrAccount",
        "id",
        "VultrInstance",
        "id",
        "RESOURCE",
    ) == {(ACCOUNT_ID, api.INSTANCE_ID), (ACCOUNT_ID, api.INSTANCE_ID_2)}
    assert check_rels(
        neo4j_session,
        "VultrFirewallGroup",
        "id",
        "VultrInstance",
        "id",
        "PROTECTS",
    ) == {(api.FIREWALL_GROUP_ID, api.INSTANCE_ID)}
    assert check_rels(
        neo4j_session,
        "VultrInstance",
        "id",
        "VultrVPC",
        "id",
        "MEMBER_OF_VULTR_VPC",
    ) == {(api.INSTANCE_ID, api.VPC_ID)}

    assert check_nodes(neo4j_session, "VultrVPC", ["id", "cidr"]) == {
        (api.VPC_ID, "10.40.96.0/20"),
    }

    # Firewall rules: one node per rule, keyed by group, with port bounds.
    assert check_nodes(
        neo4j_session,
        "VultrFirewallRule",
        ["id", "protocol", "fromport", "toport", "source"],
    ) == {
        (f"{api.FIREWALL_GROUP_ID}/1", "tcp", 22, 22, None),
        (f"{api.FIREWALL_GROUP_ID}/2", "tcp", 2222, 2222, None),
        (f"{api.FIREWALL_GROUP_ID}/3", "tcp", 8000, 8100, "cloudflare"),
        (f"{api.FIREWALL_GROUP_ID}/4", "icmp", None, None, None),
    }
    assert check_rels(
        neo4j_session,
        "VultrFirewallRule",
        "id",
        "VultrFirewallGroup",
        "id",
        "MEMBER_OF_VULTR_FIREWALL_GROUP",
    ) == {(f"{api.FIREWALL_GROUP_ID}/{n}", api.FIREWALL_GROUP_ID) for n in range(1, 5)}
    # The `cloudflare` rule names no subnet, so it has no IP range.
    assert check_rels(
        neo4j_session,
        "VultrFirewallRule",
        "id",
        "VultrIpRange",
        "range",
        "HAS_SOURCE",
    ) == {
        (f"{api.FIREWALL_GROUP_ID}/1", "0.0.0.0/0"),
        (f"{api.FIREWALL_GROUP_ID}/2", "198.51.100.7/32"),
        (f"{api.FIREWALL_GROUP_ID}/4", "::/0"),
    }
    inbound = check_nodes(neo4j_session, "IpPermissionInbound", ["id"])
    assert (f"{api.FIREWALL_GROUP_ID}/1",) in inbound

    assert check_nodes(
        neo4j_session,
        "VultrReservedIP",
        ["id", "subnet", "ip_address"],
    ) == {
        (api.RESERVED_IP_ID, "203.0.113.25", "203.0.113.25"),
        (api.RESERVED_IP_V6_ID, "2001:db8:2::", None),
    }
    assert check_rels(
        neo4j_session,
        "VultrReservedIP",
        "id",
        "VultrInstance",
        "id",
        "ATTACHED_TO",
    ) == {(api.RESERVED_IP_ID, api.INSTANCE_ID)}

    assert check_rels(
        neo4j_session,
        "VultrBlockStorage",
        "id",
        "VultrInstance",
        "id",
        "ATTACHED_TO",
    ) == {(api.BLOCK_ID, api.INSTANCE_ID)}

    assert check_nodes(neo4j_session, "VultrSSHKey", ["id", "fingerprint"]) == {
        (api.SSH_KEY_ID, api.SSH_KEY_FINGERPRINT),
    }
    assert check_nodes(neo4j_session, "VultrUser", ["id", "email"]) == {
        (api.USER_ID, "cartography@example.com"),
    }


def test_sync_vultr_ontology(neo4j_session):
    _run_sync(neo4j_session, FakeVultrSession(api.API_RESPONSES))

    # The unlabeled instance falls back to its hostname for the ontology name.
    assert check_nodes(
        neo4j_session,
        "ComputeInstance",
        ["id", "_ont_name", "_ont_state", "_ont_public_ip_address", "_ont_source"],
    ) >= {
        (api.INSTANCE_ID, "edge-mini", "running", "192.0.2.10", "vultr"),
        (api.INSTANCE_ID_2, "builder", "stopped", None, "vultr"),
    }
    assert (ACCOUNT_ID, "Example Owner") in check_nodes(
        neo4j_session,
        "Tenant",
        ["id", "_ont_name"],
    )
    assert (api.VPC_ID, "edge-private", "10.40.96.0/20") in check_nodes(
        neo4j_session,
        "VirtualNetwork",
        ["id", "_ont_name", "_ont_cidr"],
    )
    assert (api.FIREWALL_GROUP_ID, "edge") in check_nodes(
        neo4j_session,
        "NetworkAccessControl",
        ["id", "_ont_name"],
    )
    assert (api.BLOCK_ID, "edge-data", 50) in check_nodes(
        neo4j_session,
        "BlockStorage",
        ["id", "_ont_name", "_ont_size_gb"],
    )
    assert (api.USER_ID, "cartography@example.com") in check_nodes(
        neo4j_session,
        "UserAccount",
        ["id", "_ont_email"],
    )


def test_sync_vultr_skips_denied_resources_and_keeps_their_data(neo4j_session):
    _run_sync(neo4j_session, FakeVultrSession(api.API_RESPONSES), update_tag=1)

    # The key loses the firewall and user ACLs, and an instance is deleted.
    responses = copy.deepcopy(api.API_RESPONSES)
    responses["/instances"] = {
        None: {
            "instances": api.INSTANCES_PAGE_1["instances"],
            "meta": {"total": 1, "links": {"next": "", "prev": ""}},
        },
    }
    _run_sync(
        neo4j_session,
        FakeVultrSession(responses, denied=frozenset({"/firewalls", "/users"})),
        update_tag=2,
    )

    # Denied resources keep their nodes from the earlier sync.
    assert check_nodes(
        neo4j_session,
        "VultrFirewallGroup",
        ["id", "lastupdated"],
    ) == {(api.FIREWALL_GROUP_ID, 1)}
    assert check_nodes(neo4j_session, "VultrUser", ["id", "lastupdated"]) == {
        (api.USER_ID, 1),
    }
    assert len(check_nodes(neo4j_session, "VultrFirewallRule", ["id"])) == 4

    # Readable resources are refreshed and their stale nodes removed.
    assert check_nodes(neo4j_session, "VultrInstance", ["id", "lastupdated"]) == {
        (api.INSTANCE_ID, 2),
    }


def test_each_account_holds_its_own_ip_range_node(neo4j_session):
    other_account = "other@example.com"
    other_group = "9f8e7d6c-1111-2222-3333-444455556666"
    other_responses = copy.deepcopy(api.API_RESPONSES)
    other_responses["/account"][None]["account"]["email"] = other_account
    other_responses["/firewalls"][None]["firewall_groups"][0]["id"] = other_group
    other_responses[f"/firewalls/{other_group}/rules"] = other_responses.pop(
        f"/firewalls/{api.FIREWALL_GROUP_ID}/rules",
    )
    for key in (
        "/instances",
        "/reserved-ips",
        "/blocks",
        "/ssh-keys",
        "/users",
        "/vpcs",
    ):
        for page in other_responses[key].values():
            for field, value in page.items():
                if isinstance(value, list):
                    page[field] = []

    _run_sync(neo4j_session, FakeVultrSession(api.API_RESPONSES), update_tag=1)
    _run_sync(neo4j_session, FakeVultrSession(other_responses), update_tag=2)

    # Both accounts accept 0.0.0.0/0, and each has its own node for it.
    assert {
        row
        for row in check_rels(
            neo4j_session,
            "VultrAccount",
            "id",
            "VultrIpRange",
            "range",
            "RESOURCE",
        )
        if row[1] == "0.0.0.0/0"
    } == {(ACCOUNT_ID, "0.0.0.0/0"), (other_account, "0.0.0.0/0")}

    # The other account drops its rules; the first account keeps its range.
    other_responses[f"/firewalls/{other_group}/rules"][None]["firewall_rules"] = []
    _run_sync(neo4j_session, FakeVultrSession(other_responses), update_tag=3)

    assert (ACCOUNT_ID, "0.0.0.0/0") in check_rels(
        neo4j_session,
        "VultrAccount",
        "id",
        "VultrIpRange",
        "range",
        "RESOURCE",
    )
    assert (other_account, "0.0.0.0/0") not in check_rels(
        neo4j_session,
        "VultrAccount",
        "id",
        "VultrIpRange",
        "range",
        "RESOURCE",
    )


def test_sync_vultr_with_read_only_key_uses_configured_account_id(neo4j_session):
    # A key with only `subscriptions_view` may not read the account, firewall
    # groups or users.
    read_only = FakeVultrSession(
        api.API_RESPONSES,
        denied=frozenset({"/account", "/firewalls", "/users"}),
    )
    _run_sync(neo4j_session, read_only, update_tag=7, account_id="gallis")

    assert check_nodes(
        neo4j_session,
        "VultrAccount",
        ["id", "email", "lastupdated"],
    ) >= {("gallis", None, 7)}
    assert (api.INSTANCE_ID,) in {
        (row[1],)
        for row in check_rels(
            neo4j_session,
            "VultrAccount",
            "id",
            "VultrInstance",
            "id",
            "RESOURCE",
        )
        if row[0] == "gallis"
    }
    assert ("gallis", "gallis") in check_nodes(
        neo4j_session,
        "Tenant",
        ["id", "_ont_name"],
    )


def test_sync_vultr_without_account_access_or_id_fails_clearly(neo4j_session):
    read_only = FakeVultrSession(api.API_RESPONSES, denied=frozenset({"/account"}))
    with pytest.raises(ValueError, match="--vultr-account-id"):
        _run_sync(neo4j_session, read_only)


def test_reserved_ip_backs_canonical_public_ip(neo4j_session):
    _run_sync(neo4j_session, FakeVultrSession(api.API_RESPONSES))
    cartography.intel.ontology.publicips.sync(
        neo4j_session,
        TEST_UPDATE_TAG,
        {"UPDATE_TAG": TEST_UPDATE_TAG},
    )

    assert ("203.0.113.25", api.RESERVED_IP_ID) in check_rels(
        neo4j_session,
        "PublicIP",
        "id",
        "VultrReservedIP",
        "id",
        "RESERVED_BY",
    )


def test_sync_vultr_fails_on_unauthorized_key(neo4j_session):
    # A 401 (invalid key, or caller IP outside the key's API access control)
    # fails every request: the sync must fail instead of keeping stale data.
    unauthorized = FakeVultrSession(
        api.API_RESPONSES,
        denied=frozenset({"/vpcs"}),
        denied_status=401,
    )
    with pytest.raises(requests.HTTPError, match="401"):
        _run_sync(neo4j_session, unauthorized)


def test_denied_account_read_keeps_earlier_account_details(neo4j_session):
    neo4j_session.run("MATCH (a:VultrAccount) DETACH DELETE a")
    _run_sync(
        neo4j_session,
        FakeVultrSession(api.API_RESPONSES),
        update_tag=1,
        account_id="acct",
    )
    _run_sync(
        neo4j_session,
        FakeVultrSession(api.API_RESPONSES, denied=frozenset({"/account"})),
        update_tag=2,
        account_id="acct",
    )

    assert ("acct", api.ACCOUNT_EMAIL, "Example Owner", 2) in check_nodes(
        neo4j_session,
        "VultrAccount",
        ["id", "email", "name", "lastupdated"],
    )
