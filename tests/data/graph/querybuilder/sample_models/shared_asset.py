from dataclasses import dataclass
from typing import Optional

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from tests.data.graph.querybuilder.sample_models.interesting_asset import (
    InterestingAssetSchema,
)
from tests.data.graph.querybuilder.sample_models.interesting_asset import (
    InterestingAssetToHelloAssetRelProps,
)
from tests.data.graph.querybuilder.sample_models.interesting_asset import (
    InterestingAssetToWorldAssetRel,
)


@dataclass(frozen=True)
class SharedAssetMemberOfSubResourceRel(CartographyRelSchema):
    """
    (:InterestingAsset)-[:MEMBER_OF]->(:SubResource)
    """

    target_node_label: str = "SubResource"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("member_of_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "MEMBER_OF"
    properties: InterestingAssetToHelloAssetRelProps = (
        InterestingAssetToHelloAssetRelProps()
    )


@dataclass(frozen=True)
class SharedAssetSchema(InterestingAssetSchema):
    """An InterestingAsset that several SubResources can hold at once."""

    other_relationships: Optional[OtherRelationships] = OtherRelationships(
        [
            SharedAssetMemberOfSubResourceRel(),
            InterestingAssetToWorldAssetRel(),
        ],
    )
    shared_across_sub_resources: bool = True
