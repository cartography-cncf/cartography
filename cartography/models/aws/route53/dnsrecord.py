from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import DNS_RECORD


@dataclass(frozen=True)
class AWSDNSRecordNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "For a Route53 record, the zone id, the record `name` and the record `type` "
            "concatenated together. Not affected by the `value` normalization described below. "
            "For an Elasticsearch domain endpoint record, the endpoint hostname and `A` joined "
            "with `+`."
        ),
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description=(
            "The record name as Route53 returns it, without the trailing root dot. Route53 "
            "returns characters outside a-z, 0-9, `-`, `_` and `.` as `\\ddd` octal escapes, "
            "so a wildcard record's name starts with `\\052.`."
        ),
    )
    name_normalized: PropertyRef = PropertyRef(
        "name_normalized",
        description=(
            "The record name with Route53's octal escapes decoded (so `\\052` becomes `*`), "
            "lowercased and without the trailing root dot. Escapes for `.`, `\\`, whitespace, "
            "control characters and non-ASCII bytes stay escaped. Used for DNS matching across "
            "providers."
        ),
    )
    type: PropertyRef = PropertyRef(
        "type", description="Type of this `AWSDNSRecord` node."
    )
    value: PropertyRef = PropertyRef(
        "value",
        description=(
            "If it is an A or AAAA record, this is the IP address the DNSRecord resolves to. "
            "For CNAME or ALIAS records, this is the target hostname or AWS resource name, "
            "lowercased and with the trailing root dot removed. Alias targets pointing at a "
            "load balancer additionally have Route53's `dualstack.` prefix removed, since the "
            "ELB APIs report the same load balancer without it. Everywhere else a leading "
            "`dualstack.` is kept, because on an ordinary CNAME or an alias to another record "
            "in the same hosted zone it is part of a genuinely different hostname. If it is an "
            "NS record, the `name` is used here. For an Elasticsearch domain endpoint record, "
            "this is the comma-separated list of IP addresses that the endpoint resolved to."
        ),
    )
    target_hostname: PropertyRef = PropertyRef(
        "target_hostname",
        description=(
            "For CNAME and ALIAS records, `value` with Route53's octal escapes decoded the same "
            "way as `name_normalized`. Used for DNS matching across providers."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToZoneRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToZoneRel(CartographyRelSchema):
    target_node_label: str = "AWSDNSZone"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"zoneid": PropertyRef("zoneid")}
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF_DNS_ZONE"
    properties: AWSDNSRecordToZoneRelProperties = AWSDNSRecordToZoneRelProperties()


@dataclass(frozen=True)
class AWSDNSRecordToAWSAccountRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)}
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AWSDNSRecordToAWSAccountRelProperties = (
        AWSDNSRecordToAWSAccountRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToNameServerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToNameServerRel(CartographyRelSchema):
    target_node_label: str = "AWSNameServer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("server_ids", one_to_many=True),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToNameServerRelProperties = (
        AWSDNSRecordToNameServerRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToEC2InstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToEC2InstanceRel(CartographyRelSchema):
    target_node_label: str = "AWSEC2Instance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "publicdnsname": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToEC2InstanceRelProperties = (
        AWSDNSRecordToEC2InstanceRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToLoadBalancerRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToLoadBalancerRel(CartographyRelSchema):
    target_node_label: str = "AWSLoadBalancer"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "dnsname": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToLoadBalancerRelProperties = (
        AWSDNSRecordToLoadBalancerRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToLoadBalancerV2RelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToLoadBalancerV2Rel(CartographyRelSchema):
    target_node_label: str = "AWSLoadBalancerV2"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "dnsname": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToLoadBalancerV2RelProperties = (
        AWSDNSRecordToLoadBalancerV2RelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToESDomainRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToESDomainRel(CartographyRelSchema):
    target_node_label: str = "AWSESDomain"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "endpoint": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToESDomainRelProperties = (
        AWSDNSRecordToESDomainRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToCloudFrontDistributionRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToCloudFrontDistributionRel(CartographyRelSchema):
    target_node_label: str = "AWSCloudFrontDistribution"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "domain_name": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToCloudFrontDistributionRelProperties = (
        AWSDNSRecordToCloudFrontDistributionRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToDNSRecordRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToDNSRecordRel(CartographyRelSchema):
    target_node_label: str = "AWSDNSRecord"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "name": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToDNSRecordRelProperties = (
        AWSDNSRecordToDNSRecordRelProperties()
    )


@dataclass(frozen=True)
class AWSDNSRecordToIpRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToIpRel(CartographyRelSchema):
    target_node_label: str = "Ip"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "id": PropertyRef("ip_addresses", one_to_many=True),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToIpRelProperties = AWSDNSRecordToIpRelProperties()


@dataclass(frozen=True)
class AWSDNSRecordToElasticIPAddressRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSDNSRecordToElasticIPAddressRel(CartographyRelSchema):
    target_node_label: str = "AWSElasticIPAddress"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "public_ip": PropertyRef("value"),
        }
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "DNS_POINTS_TO"
    properties: AWSDNSRecordToElasticIPAddressRelProperties = (
        AWSDNSRecordToElasticIPAddressRelProperties()
    )


class AWSDNSRecordSchema(CartographyNodeSchema):
    """Representation of an AWS DNS [ResourceRecordSet](https://docs.aws.amazon.com/Route53/latest/APIReference/API_ResourceRecordSet.html)."""

    label: str = "AWSDNSRecord"
    properties: AWSDNSRecordNodeProperties = AWSDNSRecordNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([DNS_RECORD])
    sub_resource_relationship: AWSDNSRecordToAWSAccountRel = (
        AWSDNSRecordToAWSAccountRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AWSDNSRecordToNameServerRel(),
            AWSDNSRecordToEC2InstanceRel(),
            AWSDNSRecordToLoadBalancerRel(),
            AWSDNSRecordToLoadBalancerV2Rel(),
            AWSDNSRecordToESDomainRel(),
            AWSDNSRecordToCloudFrontDistributionRel(),
            AWSDNSRecordToDNSRecordRel(),
            AWSDNSRecordToZoneRel(),
            AWSDNSRecordToIpRel(),
            AWSDNSRecordToElasticIPAddressRel(),
        ]
    )
