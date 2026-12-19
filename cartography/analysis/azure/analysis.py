from cartography.graph.analysis import AddRelationship
from cartography.graph.analysis import AddToSet
from cartography.graph.analysis import AnalysisJob
from cartography.graph.analysis import AnalysisStatement
from cartography.graph.analysis import ScopeById
from cartography.graph.analysis import SetProperties
from cartography.graph.analysis import SetProperty

# The security groups that filter a network interface (nic): its own and its subnet's.
_NIC_NSGS = (
    "[(nic)-[:ASSOCIATED_WITH]->(nsg:AzureNetworkSecurityGroup) | nsg]"
    " + [(nic)-[:ATTACHED_TO]->(:AzureSubnet)-[:ASSOCIATED_WITH]->(nsg:AzureNetworkSecurityGroup) | nsg]"
)
# The backend ports that a load balancer (lb) forwards to a pool. Inbound NAT rules
# aren't linked to a pool in the graph, so they count for every pool of the balancer.
_LB_FORWARDED_PORTS = (
    "[(lb)-[:CONTAINS]->(rule:AzureLoadBalancerRule)-[:ROUTES_TO]->(pool)"
    " | {protocol: toLower(coalesce(rule.protocol, 'all')), port: coalesce(rule.backend_port, 0)}]"
    " + [(lb)-[:CONTAINS]->(rule:AzureLoadBalancerInboundNatRule)"
    " | {protocol: toLower(coalesce(rule.protocol, 'all')), port: coalesce(rule.backend_port, 0)}]"
)


def _where_nsgs_admit_internet(*carried: str) -> str:
    """
    Keep the rows whose security groups let the internet reach a TCP or UDP port.

    The preceding clause must define `nsgs`, the security groups that traffic passes
    through, and `forwarded`, the `{protocol, port}` pairs that can receive traffic.
    An empty `forwarded` means any port, as do protocol `all` and port 0.

    Azure applies the matching rule with the lowest priority number, and every
    security group on the path must allow the traffic. The set of admitted ports can
    only start where an allowed range starts or just after a denied range ends, so
    testing those ports is enough to find out whether any port is open.

    The check favors reporting exposure when the graph can't settle it:
    - Rows with no security group are kept.
    - A security group without inbound rules is ignored. Azure always returns the
      default rules, so their absence means that the rules weren't synced.
    - A deny rule counts only if it covers every source and destination.

    IPv4 and IPv6 are evaluated separately, because a rule for `0.0.0.0/0` doesn't
    apply to IPv6 traffic, nor a rule for `::/0` to IPv4 traffic. Each rule's
    `internet` lists the address families for which it covers the whole internet.
    """
    variables = ", ".join(carried)
    return f"""
        WITH {variables}, forwarded, [nsg IN nsgs |
            [(nsg)<-[:MEMBER_OF_AZURE_NSG]-(rule:AzureNetworkSecurityRule)
                WHERE toLower(rule.direction) = 'inbound' | rule]
        ] AS nsg_rules
        WITH {variables}, forwarded, [rules IN nsg_rules WHERE size(rules) > 0 |
            [rule IN rules
                | {{
                    internet: [
                        family IN ['0.0.0.0/0', '::/0']
                        WHERE any(
                            source IN coalesce(rule.source_address_prefixes, [])
                                + coalesce(rule.source_address_prefix, [])
                            WHERE toLower(source) IN ['*', 'internet', family]
                        )
                        AND (
                            toLower(rule.access) = 'allow'
                            OR (
                                any(
                                    destination IN coalesce(rule.destination_address_prefixes, [])
                                        + coalesce(rule.destination_address_prefix, [])
                                    WHERE destination IN ['*', family]
                                )
                                AND any(
                                    ports IN coalesce(rule.source_port_ranges, [])
                                        + coalesce(rule.source_port_range, [])
                                    WHERE ports IN ['*', '0-65535']
                                )
                            )
                        )
                    ],
                    allow: toLower(rule.access) = 'allow',
                    priority: rule.priority,
                    protocol: toLower(rule.protocol),
                    ranges: [
                        ports IN coalesce(rule.destination_port_ranges, [])
                            + coalesce(rule.destination_port_range, [])
                        WHERE ports <> ''
                        | CASE ports
                            WHEN '*' THEN [0, 65535]
                            ELSE [
                                toInteger(split(ports, '-')[0]),
                                toInteger(split(ports, '-')[-1])
                            ]
                        END
                    ]
                }}
            ]
        ] AS nsg_rules
        WITH {variables}, forwarded, nsg_rules,
            reduce(starts = [], rule IN reduce(all_rules = [], rules IN nsg_rules | all_rules + rules) |
                starts + [
                    range IN rule.ranges
                    WHERE size(rule.internet) > 0
                    | CASE WHEN rule.allow THEN range[0] ELSE range[1] + 1 END
                ]
            ) AS range_starts
        WITH {variables}, nsg_rules,
            CASE WHEN size(forwarded) = 0 THEN [{{protocol: 'all', port: 0}}] ELSE forwarded END AS targets,
            [port IN range_starts WHERE port <= 65535] AS range_starts
        WHERE size(nsg_rules) = 0 OR any(
            target IN targets WHERE any(
                protocol IN CASE target.protocol WHEN 'all' THEN ['tcp', 'udp'] ELSE [target.protocol] END
                WHERE any(
                    port IN CASE target.port WHEN 0 THEN range_starts ELSE [target.port] END
                    WHERE any(
                        family IN ['0.0.0.0/0', '::/0']
                        WHERE all(
                            rules IN nsg_rules WHERE any(
                                allowed IN rules
                                WHERE allowed.allow
                                AND family IN allowed.internet
                                AND allowed.protocol IN ['*', protocol]
                                AND any(range IN allowed.ranges WHERE range[0] <= port <= range[1])
                                AND none(
                                    denied IN rules
                                    WHERE NOT denied.allow
                                    AND family IN denied.internet
                                    AND denied.priority < allowed.priority
                                    AND denied.protocol IN ['*', protocol]
                                    AND any(range IN denied.ranges WHERE range[0] <= port <= range[1])
                                )
                            )
                        )
                    )
                )
            )
        )
    """


# Virtual machines often share the same security groups, so both matches group the
# machines first and evaluate each combination of security groups once.
_DIRECTLY_EXPOSED_VMS = (
    "MATCH (vm:AzureVirtualMachine)<-[:ATTACHED_TO]-(nic:AzureNetworkInterface)-[:ASSOCIATED_WITH]->(pip:AzurePublicIPAddress) WHERE pip.ip_address IS NOT NULL"
    f" WITH DISTINCT vm, nic WITH vm, {_NIC_NSGS} AS nsgs"
    " WITH nsgs, [] AS forwarded, collect(DISTINCT vm) AS vms"
    f"{_where_nsgs_admit_internet('vms')}"
    "UNWIND vms AS vm WITH DISTINCT vm"
)


def _lb_exposed_vms(nic_filter: str = "") -> str:
    return (
        "MATCH (lb:AzureLoadBalancer{exposed_internet: true})-[:CONTAINS]->(pool:AzureLoadBalancerBackendPool)-[:ROUTES_TO]->(nic:AzureNetworkInterface)-[:ATTACHED_TO]->(vm:AzureVirtualMachine)"
        f"{nic_filter}"
        f" WITH lb, pool, vm, {_NIC_NSGS} AS nsgs"
        " WITH lb, pool, nsgs, collect(DISTINCT vm) AS vms"
        f" WITH lb, nsgs, vms, {_LB_FORWARDED_PORTS} AS forwarded"
        f"{_where_nsgs_admit_internet('lb', 'vms')}"
        "UNWIND vms AS vm WITH DISTINCT lb, vm"
    )


AZURE_COMPUTE_ASSET_EXPOSURE_VM = AnalysisJob(
    name="Azure VM internet exposure",
    short_name="azure_compute_asset_exposure_vm",
    cleanup_iterationsize=1000,
    statements=(
        AnalysisStatement(
            match=_DIRECTLY_EXPOSED_VMS,
            effects=(
                SetProperty(
                    "vm", "exposed_internet", True, label="AzureVirtualMachine"
                ),
                AddToSet(
                    "vm", "exposed_internet_type", "direct", label="AzureVirtualMachine"
                ),
            ),
        ),
        AnalysisStatement(
            match=_lb_exposed_vms(),
            effects=(
                SetProperty(
                    "vm", "exposed_internet", True, label="AzureVirtualMachine"
                ),
                AddToSet(
                    "vm", "exposed_internet_type", "lb", label="AzureVirtualMachine"
                ),
            ),
        ),
        AnalysisStatement(
            match="MATCH (vm:AzureVirtualMachine) WHERE vm.exposed_internet IS NULL",
            effects=(
                SetProperty(
                    "vm", "exposed_internet", False, label="AzureVirtualMachine"
                ),
            ),
        ),
    ),
)
AZURE_COMPUTE_ASSET_EXPOSURE_LB = AnalysisJob(
    name="Azure LoadBalancer internet exposure",
    short_name="azure_compute_asset_exposure_lb",
    cleanup_iterationsize=1000,
    statements=(
        AnalysisStatement(
            match="MATCH (lb:AzureLoadBalancer)-[:CONTAINS]->(fip:AzureLoadBalancerFrontendIPConfiguration)-[:ASSOCIATED_WITH]->(pip:AzurePublicIPAddress) WHERE pip.ip_address IS NOT NULL",
            effects=(
                SetProperty("lb", "exposed_internet", True, label="AzureLoadBalancer"),
            ),
        ),
        AnalysisStatement(
            match="MATCH (lb:AzureLoadBalancer) WHERE lb.exposed_internet IS NULL",
            effects=(
                SetProperty("lb", "exposed_internet", False, label="AzureLoadBalancer"),
            ),
        ),
        AnalysisStatement(
            match="MATCH (ag:AzureApplicationGateway)-[:CONTAINS]->(:AzureApplicationGatewayFrontendIPConfiguration)-[:ASSOCIATED_WITH]->(pip:AzurePublicIPAddress) WHERE pip.ip_address IS NOT NULL WITH DISTINCT ag",
            effects=(
                SetProperty(
                    "ag", "exposed_internet", True, label="AzureApplicationGateway"
                ),
            ),
        ),
        AnalysisStatement(
            match="MATCH (ag:AzureApplicationGateway) WHERE ag.exposed_internet IS NULL",
            effects=(
                SetProperty(
                    "ag", "exposed_internet", False, label="AzureApplicationGateway"
                ),
            ),
        ),
    ),
)
AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER = AnalysisJob(
    name="Azure container instance internet exposure",
    short_name="azure_compute_asset_exposure_container",
    cleanup_iterationsize=1000,
    statements=(
        AnalysisStatement(
            match="MATCH (c:AzureGroupContainer) WHERE c.ip_address IS NOT NULL AND (c.ip_address_type = 'Public' OR (c.ip_address_type IS NULL AND NOT (c)-[:ATTACHED_TO]->(:AzureSubnet)))",
            effects=(
                SetProperties(
                    "c",
                    {"exposed_internet": True, "exposed_internet_type": ["direct"]},
                    label="AzureGroupContainer",
                ),
            ),
        ),
        AnalysisStatement(
            match="MATCH (c:AzureGroupContainer) WHERE c.exposed_internet IS NULL",
            effects=(
                SetProperty(
                    "c", "exposed_internet", False, label="AzureGroupContainer"
                ),
            ),
        ),
    ),
)
AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP = AnalysisJob(
    name="Azure container app internet exposure",
    short_name="azure_compute_asset_exposure_container_app",
    cleanup_iterationsize=1000,
    statements=(
        AnalysisStatement(
            match="MATCH (app:AzureContainerApp) WHERE app.ingress_external = true AND app.environment_internal = false",
            effects=(
                SetProperties(
                    "app",
                    {"exposed_internet": True, "exposed_internet_type": ["direct"]},
                    label="AzureContainerApp",
                ),
            ),
        ),
        AnalysisStatement(
            match="MATCH (app:AzureContainerApp) WHERE app.exposed_internet IS NULL",
            effects=(
                SetProperty(
                    "app", "exposed_internet", False, label="AzureContainerApp"
                ),
            ),
        ),
    ),
)
AZURE_COMPUTE_ASSET_EXPOSURE_JOBS = (
    AZURE_COMPUTE_ASSET_EXPOSURE_LB,
    AZURE_COMPUTE_ASSET_EXPOSURE_VM,
    AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER,
    AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP,
)


def _tag_referenced_image_statement(workload_label: str) -> AnalysisStatement:
    return AnalysisStatement(
        match=(
            f"MATCH (w:{workload_label}) WHERE w.image_tag_uri IS NOT NULL "
            "MATCH (:AzureContainerRegistryImageTag {id: w.image_tag_uri})"
            "-[:IMAGE]->(img:AzureContainerRegistryImage)"
        ),
        effects=(
            AddRelationship(
                "w",
                "HAS_IMAGE",
                "img",
                properties={"match_method": "tag"},
                source_label=workload_label,
                target_label="AzureContainerRegistryImage",
                cleanup_where="r.match_method = 'tag'",
            ),
        ),
    )


# Links workloads that name their image by tag to the Azure Container Registry
# image the tag points to. Run per subscription once every subscription has
# synced: the tag can sit in a registry of any subscription, and matching the
# tags in the graph keeps the links of a registry a sync couldn't read.
AZURE_TAG_REFERENCED_IMAGES = AnalysisJob(
    name="Azure tag-referenced container images",
    short_name="azure_tag_referenced_images",
    scope=ScopeById("AzureSubscription", "AZURE_SUBSCRIPTION_ID", scope_on="w"),
    statements=(
        _tag_referenced_image_statement("AzureContainerAppContainer"),
        _tag_referenced_image_statement("AzureContainerInstance"),
        _tag_referenced_image_statement("AzureFunctionApp"),
    ),
)
AZURE_LB_EXPOSURE = AnalysisJob(
    name="Azure LB EXPOSE relationships",
    short_name="azure_lb_exposure",
    scope=ScopeById(
        "AzureSubscription",
        "AZURE_SUBSCRIPTION_ID",
        scope_on="lb",
    ),
    statements=(
        AnalysisStatement(
            match=_lb_exposed_vms(
                " WHERE NOT (nic)-[:ASSOCIATED_WITH]->(:AzurePublicIPAddress)"
            ),
            effects=(
                AddRelationship(
                    "lb",
                    "EXPOSE",
                    "vm",
                    properties={"exposure_type": "via_lb_only"},
                    source_label="AzureLoadBalancer",
                    target_label="AzureVirtualMachine",
                ),
            ),
        ),
    ),
)
AZURE_FIREWALL_LB_PROTECTION = AnalysisJob(
    name="Azure Firewall PROTECTS LB relationships",
    short_name="azure_firewall_lb_protection",
    scope=ScopeById(
        "AzureSubscription",
        "AZURE_SUBSCRIPTION_ID",
        scope_on="fw",
    ),
    statements=(
        AnalysisStatement(
            match="MATCH (fw:AzureFirewall)-[:MEMBER_OF]->(vnet:AzureVirtualNetwork)-[:CONTAINS]->(subnet:AzureSubnet)<-[:ATTACHED_TO]-(nic:AzureNetworkInterface)<-[:ROUTES_TO]-(:AzureLoadBalancerBackendPool)<-[:CONTAINS]-(lb:AzureLoadBalancer)",
            effects=(
                AddRelationship(
                    "fw",
                    "PROTECTS",
                    "lb",
                    source_label="AzureFirewall",
                    target_label="AzureLoadBalancer",
                ),
            ),
        ),
    ),
)
