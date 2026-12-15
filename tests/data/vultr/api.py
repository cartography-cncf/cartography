# Vultr API v2 responses, shaped like https://www.vultr.com/api/.
# Addresses come from the documentation ranges (RFC 5737, RFC 3849).

ACCOUNT_EMAIL = "owner@example.com"

ACCOUNT_RESPONSE = {
    "account": {
        "name": "Example Owner",
        "email": ACCOUNT_EMAIL,
        "acls": ["subscriptions_view"],
        "balance": -10.5,
        "pending_charges": 3.25,
        "last_payment_date": "2026-11-01T00:00:00+00:00",
        "last_payment_amount": -5,
    },
}

VPC_ID = "4b6e7a3c-0a5c-4e1f-9b0e-2f0a1d9c7e10"

VPCS_RESPONSE = {
    "vpcs": [
        {
            "id": VPC_ID,
            "region": "dfw",
            "description": "edge-private",
            "v4_subnet": "10.40.96.0",
            "v4_subnet_mask": 20,
            "date_created": "2026-01-10T12:00:00+00:00",
        },
    ],
    "meta": {"total": 1, "links": {"next": "", "prev": ""}},
}

FIREWALL_GROUP_ID = "1a2b3c4d-1111-2222-3333-444455556666"

FIREWALL_GROUPS_RESPONSE = {
    "firewall_groups": [
        {
            "id": FIREWALL_GROUP_ID,
            "description": "edge",
            "date_created": "2026-01-10T12:00:00+00:00",
            "date_modified": "2026-02-01T08:00:00+00:00",
            "instance_count": 1,
            "rule_count": 4,
            "max_rule_count": 50,
        },
    ],
    "meta": {"total": 1, "links": {"next": "", "prev": ""}},
}

FIREWALL_RULES_RESPONSE = {
    "firewall_rules": [
        {
            "id": 1,
            "ip_type": "v4",
            "action": "accept",
            "protocol": "tcp",
            "port": "22",
            "subnet": "0.0.0.0",
            "subnet_size": 0,
            # The live API echoes a subnet rule's CIDR here.
            "source": "0.0.0.0/0",
            "notes": "ssh from anywhere",
        },
        {
            "id": 2,
            "ip_type": "v4",
            "action": "accept",
            "protocol": "tcp",
            "port": "2222",
            "subnet": "198.51.100.7",
            "subnet_size": 32,
            "source": "198.51.100.7/32",
            "notes": "",
        },
        {
            "id": 3,
            "ip_type": "v4",
            "action": "accept",
            "protocol": "tcp",
            "port": "8000:8100",
            "subnet": "",
            "subnet_size": 0,
            "source": "cloudflare",
            "notes": "",
        },
        {
            "id": 4,
            "ip_type": "v6",
            "action": "accept",
            "protocol": "icmp",
            "port": "",
            "subnet": "::",
            "subnet_size": 0,
            "source": "",
            "notes": "",
        },
    ],
    "meta": {"total": 4, "links": {"next": "", "prev": ""}},
}

INSTANCE_ID = "cb676a46-66fd-4dfb-b839-443f2e6c0b60"
INSTANCE_ID_2 = "a8a0b9b3-2d6c-4f63-8a1e-5f0e6c7d8e9f"

INSTANCES_PAGE_1 = {
    "instances": [
        {
            "id": INSTANCE_ID,
            "os": "Debian 12 x64 (bookworm)",
            "ram": 1024,
            "disk": 25,
            "main_ip": "192.0.2.10",
            "vcpu_count": 1,
            "region": "dfw",
            "plan": "vc2-1c-1gb",
            "date_created": "2026-01-10T12:05:00+00:00",
            "status": "active",
            "allowed_bandwidth": 1000,
            "netmask_v4": "255.255.254.0",
            "gateway_v4": "192.0.2.1",
            "power_status": "running",
            "server_status": "ok",
            "v6_network": "2001:db8:1::",
            "v6_main_ip": "2001:db8:1::10",
            "v6_network_size": 64,
            "label": "edge-mini",
            "internal_ip": "10.40.96.3",
            "kvm": "https://my.vultr.com/subs/vps/novnc/api.php?data=SECRET",
            "default_password": "do-not-ingest",
            "hostname": "edge-mini.example.com",
            "os_id": 2136,
            "app_id": 0,
            "image_id": "",
            "snapshot_id": "",
            "firewall_group_id": FIREWALL_GROUP_ID,
            "features": ["ipv6"],
            "tags": ["edge"],
            "user_scheme": "root",
            "is_os_eol": False,
            "vke_cluster_id": "",
            "vpcs": [
                {
                    "id": VPC_ID,
                    "mac_address": "5a:01:04:aa:bb:cc",
                    "ip_address": "10.40.96.3",
                },
            ],
        },
    ],
    "meta": {"total": 2, "links": {"next": "cursor-page-2", "prev": ""}},
}

INSTANCES_PAGE_2 = {
    "instances": [
        {
            "id": INSTANCE_ID_2,
            "os": "Ubuntu 24.04 LTS x64",
            "ram": 2048,
            "disk": 55,
            "main_ip": "0.0.0.0",
            "vcpu_count": 1,
            "region": "ewr",
            "plan": "vc2-1c-2gb",
            "date_created": "2026-12-01T09:00:00+00:00",
            "status": "pending",
            "allowed_bandwidth": 2000,
            "netmask_v4": "",
            "gateway_v4": "0.0.0.0",
            "power_status": "stopped",
            "server_status": "none",
            "v6_network": "",
            "v6_main_ip": "",
            "v6_network_size": 0,
            "label": "",
            "internal_ip": "",
            "kvm": "",
            "default_password": "do-not-ingest-either",
            "hostname": "builder",
            "os_id": 2284,
            "app_id": 0,
            "image_id": "",
            "snapshot_id": "",
            "firewall_group_id": "",
            "features": [],
            "tags": [],
            "user_scheme": "limited",
            "is_os_eol": False,
            "vke_cluster_id": "",
        },
    ],
    "meta": {"total": 2, "links": {"next": "", "prev": "cursor-page-1"}},
}

RESERVED_IP_ID = "0ab1c2d3-aaaa-bbbb-cccc-ddddeeeeffff"
RESERVED_IP_V6_ID = "1bc2d3e4-aaaa-bbbb-cccc-ddddeeeeffff"

RESERVED_IPS_RESPONSE = {
    "reserved_ips": [
        {
            "id": RESERVED_IP_ID,
            "region": "dfw",
            "ip_type": "v4",
            "subnet": "203.0.113.25",
            "subnet_size": 32,
            "label": "edge-static",
            "instance_id": INSTANCE_ID,
        },
        {
            "id": RESERVED_IP_V6_ID,
            "region": "dfw",
            "ip_type": "v6",
            "subnet": "2001:db8:2::",
            "subnet_size": 64,
            "label": "",
            "instance_id": "",
        },
    ],
    "meta": {"total": 2, "links": {"next": "", "prev": ""}},
}

BLOCK_ID = "c9d0e1f2-1234-5678-9abc-def012345678"

BLOCKS_RESPONSE = {
    "blocks": [
        {
            "id": BLOCK_ID,
            "date_created": "2026-01-11T00:00:00+00:00",
            "cost": 5,
            "pending_charges": 0.5,
            "status": "active",
            "size_gb": 50,
            "region": "dfw",
            "attached_to_instance": INSTANCE_ID,
            "attached_to_instance_ip": "192.0.2.10",
            "attached_to_instance_label": "edge-mini",
            "label": "edge-data",
            "mount_id": "dfw-abc123",
            "block_type": "high_perf",
            "os_id": 0,
            "snapshot_id": "",
            "bootable": False,
        },
    ],
    "meta": {"total": 1, "links": {"next": "", "prev": ""}},
}

SSH_KEY_ID = "3e4f5a6b-7c8d-9e0f-1a2b-3c4d5e6f7a8b"
# Ed25519 public key generated for this fixture only; its private half was
# discarded. `ssh-keygen -l` prints SSH_KEY_FINGERPRINT for it.
SSH_PUBLIC_KEY = (
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAINKzPP8rM64h/w7bK9r+NCQCPHNgGMbXRlfqklzFSoHY "
    "fixture@example"
)
SSH_KEY_FINGERPRINT = "SHA256:PGvQjnGeRu4JMm2IqBvk69RIxFENfiVnvHCJPXn/hZY"

SSH_KEYS_RESPONSE = {
    "ssh_keys": [
        {
            "id": SSH_KEY_ID,
            "date_created": "2026-01-01T00:00:00+00:00",
            "name": "operator",
            "ssh_key": SSH_PUBLIC_KEY,
        },
    ],
    "meta": {"total": 1, "links": {"next": "", "prev": ""}},
}

USER_ID = "f1e2d3c4-b5a6-9788-6950-4a3b2c1d0e9f"

USERS_RESPONSE = {
    "users": [
        {
            "id": USER_ID,
            "name": "cartography",
            "email": "cartography@example.com",
            "api_enabled": True,
            "service_user": True,
            "acls": ["subscriptions_view"],
        },
    ],
    "meta": {"total": 1, "links": {"next": "", "prev": ""}},
}

# Path -> responses, one per page in order. A page is keyed by the cursor that
# requests it (None for the first page).
API_RESPONSES = {
    "/account": {None: ACCOUNT_RESPONSE},
    "/vpcs": {None: VPCS_RESPONSE},
    "/firewalls": {None: FIREWALL_GROUPS_RESPONSE},
    f"/firewalls/{FIREWALL_GROUP_ID}/rules": {None: FIREWALL_RULES_RESPONSE},
    "/instances": {None: INSTANCES_PAGE_1, "cursor-page-2": INSTANCES_PAGE_2},
    "/reserved-ips": {None: RESERVED_IPS_RESPONSE},
    "/blocks": {None: BLOCKS_RESPONSE},
    "/ssh-keys": {None: SSH_KEYS_RESPONSE},
    "/users": {None: USERS_RESPONSE},
}
