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
class WorkdayOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Workday tenant ID and organization name, joined by a slash, such as "
            "`example/Engineering Department`. Organization names repeat across Workday tenants."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Supervisory organization name, unique within one Workday tenant.",
    )


@dataclass(frozen=True)
class WorkdayTenantToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class WorkdayTenantToOrganizationRel(CartographyRelSchema):
    """The Workday tenant contains the organization."""

    target_node_label: str = "WorkdayTenant"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TENANT_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: WorkdayTenantToOrganizationRelProperties = (
        WorkdayTenantToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class WorkdayOrganizationSchema(CartographyNodeSchema):
    """A supervisory organization or department in one Workday tenant."""

    label: str = "WorkdayOrganization"
    properties: WorkdayOrganizationNodeProperties = WorkdayOrganizationNodeProperties()
    sub_resource_relationship: WorkdayTenantToOrganizationRel = (
        WorkdayTenantToOrganizationRel()
    )
