from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# VirtualNetwork fields:
# _ont_name - The name/identifier of the virtual network
# _ont_cidr - The IP range (CIDR) of the virtual network, when the provider
#             exposes it at the network level
# _ont_region - The region where the virtual network lives, when applicable

aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSVpc",
            fields=[
                # AWS VPCs have no display name; the VpcId (`id`) is the
                # canonical identifier.
                OntologyFieldMapping(
                    ontology_field="name", node_field="id", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="cidr", node_field="primary_cidr_block"
                ),
                OntologyFieldMapping(ontology_field="region", node_field="region"),
            ],
        ),
    ],
)

gcp_mapping = OntologyMapping(
    module_name="gcp",
    nodes=[
        OntologyNodeMapping(
            node_label="GCPVpc",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # _ont_cidr: not mapped. GCP VPCs do not carry a CIDR block; the IP
                # ranges live on the member subnetworks (GCPSubnet.ip_cidr_range).
                # _ont_region: not mapped. GCP VPCs are global, not regional.
            ],
        ),
    ],
)

azure_mapping = OntologyMapping(
    module_name="azure",
    nodes=[
        OntologyNodeMapping(
            node_label="AzureVirtualNetwork",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # _ont_cidr: not mapped. The address space is not captured on the
                # AzureVirtualNetwork node; CIDRs live on the member AzureSubnet
                # (address_prefix).
                OntologyFieldMapping(ontology_field="region", node_field="location"),
            ],
        ),
    ],
)

scaleway_mapping = OntologyMapping(
    module_name="scaleway",
    nodes=[
        OntologyNodeMapping(
            node_label="ScalewayVpc",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # _ont_cidr: not mapped. Scaleway VPCs carry no CIDR; the IP ranges
                # live on the member subnets (ScalewaySubnet.subnet).
                OntologyFieldMapping(ontology_field="region", node_field="region"),
            ],
        ),
    ],
)

vultr_mapping = OntologyMapping(
    module_name="vultr",
    nodes=[
        OntologyNodeMapping(
            node_label="VultrVPC",
            fields=[
                # The description is Vultr's display name and is optional.
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="description",
                    required=True,
                    special_handling="coalesce",
                    extra={"fields": ["id"]},
                ),
                OntologyFieldMapping(ontology_field="cidr", node_field="cidr"),
                OntologyFieldMapping(ontology_field="region", node_field="region"),
            ],
        ),
    ],
)


VPCS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "vultr": vultr_mapping,
    "aws": aws_mapping,
    "gcp": gcp_mapping,
    "azure": azure_mapping,
    "scaleway": scaleway_mapping,
}
