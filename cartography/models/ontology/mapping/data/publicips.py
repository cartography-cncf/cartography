from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# =============================================================================
# Node Mappings - Create PublicIP nodes from provider-specific IP resources
# =============================================================================

# AWS - AWSElasticIPAddress
aws_eip_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSElasticIPAddress",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address", node_field="public_ip", required=True
                ),
            ],
        ),
    ],
)


# Azure - AzurePublicIPAddress
azure_pip_mapping = OntologyMapping(
    module_name="azure",
    nodes=[
        OntologyNodeMapping(
            node_label="AzurePublicIPAddress",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address", node_field="ip_address", required=True
                ),
            ],
        ),
    ],
)


# Scaleway - ScalewayFlexibleIp (instances) and ScalewayElasticMetalFlexibleIp (bare metal)
scaleway_fip_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayFlexibleIp",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address", node_field="address", required=True
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="ScalewayElasticMetalFlexibleIp",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address", node_field="ip_address", required=True
                ),
            ],
        ),
    ],
)


# GCP - GCPNicAccessConfig
gcp_mapping = OntologyMapping(
    module_name="gcp",
    nodes=[
        OntologyNodeMapping(
            node_label="GCPNicAccessConfig",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address", node_field="public_ip", required=True
                ),
            ],
        ),
    ],
)


# BBOT - only globally routable addresses populate public_ip_address.
bbot_mapping = OntologyMapping(
    module_name="bbot",
    nodes=[
        OntologyNodeMapping(
            node_label="BbotIPAddress",
            fields=[
                OntologyFieldMapping(
                    ontology_field="ip_address",
                    node_field="public_ip_address",
                    required=True,
                ),
            ],
        ),
    ],
)


# =============================================================================
# Relation Mappings - Link PublicIP to ontology abstract nodes via provider nodes
# Note: Relations to semantic labels (ComputeInstance, LoadBalancer) are defined
# directly in the PublicIP schema model (publicip.py)
# =============================================================================

# Vultr - VultrReservedIP
vultr_reserved_ip_mapping = OntologyMapping(
    module_name="vultr",
    nodes=[
        OntologyNodeMapping(
            node_label="VultrReservedIP",
            fields=[
                # ip_address is set only for single-address reservations, so
                # reserved IPv6 subnets do not become PublicIP nodes.
                OntologyFieldMapping(
                    ontology_field="ip_address",
                    node_field="ip_address",
                    required=True,
                ),
            ],
        ),
    ],
)


PUBLIC_IPS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "vultr": vultr_reserved_ip_mapping,
    "aws": aws_eip_mapping,
    "azure": azure_pip_mapping,
    "bbot": bbot_mapping,
    "gcp": gcp_mapping,
    "scaleway": scaleway_fip_mapping,
}
