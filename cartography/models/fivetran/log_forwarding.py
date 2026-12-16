from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.fivetran.relationships import FivetranAccountResourceRel
from cartography.models.fivetran.relationships import FivetranRelProperties


@dataclass(frozen=True)
class FivetranLogServiceProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Account-scoped log service ID.")
    provider_id: PropertyRef = PropertyRef(
        "provider_id", extra_index=True, description="Fivetran log service ID."
    )
    service: PropertyRef = PropertyRef(
        "service", description="External log service type."
    )
    enabled: PropertyRef = PropertyRef(
        "enabled",
        description="Whether forwarding is configured as enabled, not a delivery health check.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class FivetranGroupLogServiceRel(CartographyRelSchema):
    """This external log service is configured for the group."""

    target_node_label: str = "FivetranGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("id")}
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "FORWARDS_LOGS_TO"
    properties: FivetranRelProperties = FivetranRelProperties()


@dataclass(frozen=True)
class FivetranAccountLogServiceSchema(CartographyNodeSchema):
    """The external log service configured for the whole account."""

    label: str = "FivetranAccountLogService"
    properties: FivetranLogServiceProperties = FivetranLogServiceProperties()
    sub_resource_relationship: FivetranAccountResourceRel = FivetranAccountResourceRel()


@dataclass(frozen=True)
class FivetranGroupLogServiceSchema(FivetranAccountLogServiceSchema):
    """An external log service scoped to one destination (Fivetran group)."""

    label: str = "FivetranGroupLogService"
    other_relationships: OtherRelationships = OtherRelationships(
        [FivetranGroupLogServiceRel()]
    )
