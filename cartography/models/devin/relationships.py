from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class DevinRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinEnterpriseResourceRel(CartographyRelSchema):
    """The enterprise owns this record and scopes its cleanup."""

    target_node_label: str = "DevinEnterprise"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ENTERPRISE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinOrganizationResourceRel(CartographyRelSchema):
    """The organization is the scope of this membership, IdP group, or grant."""

    target_node_label: str = "DevinOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("organization_key")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinHasRoleRel(CartographyRelSchema):
    """A role reported for this membership or IdP group in its scope."""

    target_node_label: str = "DevinRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_keys", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinUsesGitConnectionRel(CartographyRelSchema):
    """The repository or grant belongs to this Git connection."""

    target_node_label: str = "DevinGitConnection"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("connection_key")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "USES_GIT_CONNECTION"
    properties: DevinRelProperties = DevinRelProperties()
