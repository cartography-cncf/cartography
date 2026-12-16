from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class SpaceliftSpaceNodeProperties(CartographyNodeProperties):
    """
    Properties for a Spacelift Space node.
    """

    id: PropertyRef = PropertyRef(
        "id", description="Spacelift account ID and space ID, joined by a slash."
    )
    spacelift_id: PropertyRef = PropertyRef(
        "spacelift_id",
        extra_index=True,
        description="Spacelift space ID, such as `root`, unique only within its account.",
    )
    name: PropertyRef = PropertyRef("name", extra_index=True, description="Space name.")
    description: PropertyRef = PropertyRef(
        "description", description="Space description."
    )
    is_root: PropertyRef = PropertyRef(
        "is_root", description="Whether this is a root space."
    )
    spacelift_account_id: PropertyRef = PropertyRef(
        "spacelift_account_id",
        description="ID of the containing Spacelift account.",
    )  # spacelift_account_id is set for ALL spaces (root and nested) for RESOURCE relationship
    parent_spacelift_account_id: PropertyRef = PropertyRef(
        "parent_spacelift_account_id",
        description="Account ID used to identify a root space.",
    )  # parent_spacelift_account_id is set ONLY for root spaces (identifies hierarchy root)
    parent_space_id: PropertyRef = PropertyRef(
        "parent_space_id",
        description="ID of the parent space for a child space.",
    )  # parent_space_id is set ONLY for child spaces (identifies hierarchy parent)
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftSpaceToAccountRelProperties(CartographyRelProperties):
    """
    Properties for the RESOURCE relationship between a Space and its Account.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftSpaceToAccountRel(CartographyRelSchema):
    """A Spacelift account contains a space."""

    target_node_label: str = "SpaceliftAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("spacelift_account_id", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: SpaceliftSpaceToAccountRelProperties = (
        SpaceliftSpaceToAccountRelProperties()
    )


@dataclass(frozen=True)
class SpaceliftSpaceToSpaceRelProperties(CartographyRelProperties):
    """
    Properties for the CONTAINS relationship between a child Space and its parent Space.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftSpaceToSpaceRel(CartographyRelSchema):
    """A parent Spacelift space contains a child space."""

    target_node_label: str = "SpaceliftSpace"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("_parent_space_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "CONTAINS"
    properties: SpaceliftSpaceToSpaceRelProperties = (
        SpaceliftSpaceToSpaceRelProperties()
    )


@dataclass(frozen=True)
class SpaceliftUserToSpaceRelProperties(CartographyRelProperties):
    """
    Properties for the HAS_ROLE_IN relationship between a User and a Space.
    Includes the role the user has in that space (e.g., "admin", "read", "write").
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    role: PropertyRef = PropertyRef("role")


@dataclass(frozen=True)
class SpaceliftUserToSpaceRel(CartographyRelSchema):
    """A Spacelift space has a role in another Spacelift space."""

    target_node_label: str = "SpaceliftSpace"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("space_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE_IN"
    properties: SpaceliftUserToSpaceRelProperties = SpaceliftUserToSpaceRelProperties()


@dataclass(frozen=True)
class SpaceliftSpaceSchema(CartographyNodeSchema):
    """An organizational container in a Spacelift account."""

    label: str = "SpaceliftSpace"
    properties: SpaceliftSpaceNodeProperties = SpaceliftSpaceNodeProperties()
    sub_resource_relationship: SpaceliftSpaceToAccountRel = SpaceliftSpaceToAccountRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            SpaceliftSpaceToSpaceRel(),
            SpaceliftUserToSpaceRel(),
        ],
    )
