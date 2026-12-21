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
class ZitadelOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Node ID, built from the instance ID and organization ID."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id", extra_index=True, description="ZITADEL organization ID."
    )
    name: PropertyRef = PropertyRef("name", description="Organization name.")
    state: PropertyRef = PropertyRef(
        "state", description="Organization state, such as ORGANIZATION_STATE_ACTIVE."
    )
    primary_domain: PropertyRef = PropertyRef(
        "primary_domain", description="Primary domain of the organization."
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the organization was created.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date",
        description="RFC 3339 timestamp when the organization last changed.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelOrganizationToInstanceRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelInstance)-[:RESOURCE]->(:ZitadelOrganization)
class ZitadelOrganizationToInstanceRel(CartographyRelSchema):
    """The ZITADEL instance contains this organization."""

    target_node_label: str = "ZitadelInstance"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("INSTANCE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: ZitadelOrganizationToInstanceRelProperties = (
        ZitadelOrganizationToInstanceRelProperties()
    )


@dataclass(frozen=True)
class ZitadelOrganizationSchema(CartographyNodeSchema):
    """A ZITADEL organization, which owns users, projects, and applications."""

    label: str = "ZitadelOrganization"
    properties: ZitadelOrganizationNodeProperties = ZitadelOrganizationNodeProperties()
    sub_resource_relationship: ZitadelOrganizationToInstanceRel = (
        ZitadelOrganizationToInstanceRel()
    )
