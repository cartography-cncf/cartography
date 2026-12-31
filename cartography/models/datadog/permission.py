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
class DatadogPermissionNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped permission ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="Permission ID returned by Datadog.",
    )
    name: PropertyRef = PropertyRef(
        "name",
        extra_index=True,
        description="Permission name, for example `user_access_read`.",
    )
    display_name: PropertyRef = PropertyRef(
        "display_name",
        description="Permission name as shown in the Datadog UI.",
    )
    description: PropertyRef = PropertyRef(
        "description",
        description="What the permission allows.",
    )
    group_name: PropertyRef = PropertyRef(
        "group_name",
        description="Product area of the permission, for example `Access Management`.",
    )
    display_type: PropertyRef = PropertyRef(
        "display_type",
        description=(
            "Kind of access as Datadog displays it, such as `read` or `write`. "
            "Datadog doesn't document the full list of values."
        ),
    )
    restricted: PropertyRef = PropertyRef(
        "restricted",
        description="Whether Datadog marks the permission as restricted.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that Datadog created the permission.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogPermissionToOrganizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogOrganization)-[:RESOURCE]->(:DatadogPermission)
class DatadogPermissionToOrganizationRel(CartographyRelSchema):
    """The organization offers the permission to its roles."""

    target_node_label: str = "DatadogOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DatadogPermissionToOrganizationRelProperties = (
        DatadogPermissionToOrganizationRelProperties()
    )


@dataclass(frozen=True)
class DatadogPermissionSchema(CartographyNodeSchema):
    """A permission that Datadog roles can grant, read from `GET /api/v2/permissions`.

    Datadog uses the same permission catalog in every organization.
    Cartography still keys each permission by organization so that one
    organization's cleanup never removes another's nodes.
    """

    label: str = "DatadogPermission"
    properties: DatadogPermissionNodeProperties = DatadogPermissionNodeProperties()
    sub_resource_relationship: DatadogPermissionToOrganizationRel = (
        DatadogPermissionToOrganizationRel()
    )
