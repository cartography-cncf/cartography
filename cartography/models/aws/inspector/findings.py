from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class AWSInspectorNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="ARN of the finding.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingToAWSAccountRelRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class InspectorFindingToAWSAccountRel(CartographyRelSchema):
    target_node_label: str = "AWSAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AWS_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: InspectorFindingToAWSAccountRelRelProperties = (
        InspectorFindingToAWSAccountRelRelProperties()
    )


@dataclass(frozen=True)
class AWSInspectorFindingSchema(CartographyNodeSchema):
    """Deprecated: one node per AWS [Inspector Finding](https://docs.aws.amazon.com/inspector/v2/APIReference/API_Finding.html), written by earlier versions.

    The sync no longer writes these nodes: every finding is an `AWSInspectorFindingContent`
    in a resource's `AWSInspectorFindingSet`. Each sync deletes the nodes that earlier
    versions left under the synced account, for a bounded time. This schema remains only
    so that cleanup can find them, and will be removed in v1.0.0.
    """

    label: str = "AWSInspectorFinding"
    properties: AWSInspectorNodeProperties = AWSInspectorNodeProperties()
    sub_resource_relationship: InspectorFindingToAWSAccountRel = (
        InspectorFindingToAWSAccountRel()
    )
