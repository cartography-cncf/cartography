from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.devin.relationships import DevinEnterpriseResourceRel
from cartography.models.devin.relationships import DevinHasRoleRel
from cartography.models.devin.relationships import DevinOrganizationResourceRel
from cartography.models.devin.relationships import DevinRelProperties


@dataclass(frozen=True)
class DevinMembershipNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    principal_id: PropertyRef = PropertyRef(
        "principal_id",
        extra_index=True,
        description="Devin user or service user ID.",
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization ID; absent for enterprise membership."
    )
    source: PropertyRef = PropertyRef(
        "source",
        description="Membership source: `direct`, `idp`, or `service_user`.",
    )
    group_name: PropertyRef = PropertyRef(
        "group_name",
        description="Name of the group that supplied this IdP membership.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinUserToMembershipRel(CartographyRelSchema):
    """The user holds this membership."""

    target_node_label: str = "DevinUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("user_key")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_MEMBERSHIP"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinServiceUserToMembershipRel(CartographyRelSchema):
    """The service user holds this membership."""

    target_node_label: str = "DevinServiceUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("service_user_key")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_MEMBERSHIP"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinMembershipToIdpGroupRel(CartographyRelSchema):
    """The IdP group that supplied this inherited membership."""

    target_node_label: str = "DevinIdpGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("group_key")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "VIA_IDP_GROUP"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinMembershipSchema(CartographyNodeSchema):
    """Membership per principal, scope, and source, split by group for IdP roles."""

    label: str = "DevinMembership"
    properties: DevinMembershipNodeProperties = DevinMembershipNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DevinOrganizationResourceRel(),
            DevinHasRoleRel(),
            DevinMembershipToIdpGroupRel(),
            DevinUserToMembershipRel(),
            DevinServiceUserToMembershipRel(),
        ],
    )
