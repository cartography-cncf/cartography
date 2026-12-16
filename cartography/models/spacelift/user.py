from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class SpaceliftUserNodeProperties(CartographyNodeProperties):
    """
    Properties for a Spacelift User node.
    """

    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Spacelift account ID and `username`, joined by a slash. A user who "
            "triggers runs in several accounts has one node per account."
        ),
    )
    username: PropertyRef = PropertyRef(
        "username",
        extra_index=True,
        description="Value of the run's `triggeredBy` field: an email address or a system name.",
    )
    email: PropertyRef = PropertyRef(
        "email", extra_index=True, description="User email address."
    )
    name: PropertyRef = PropertyRef("name", description="User display name.")
    user_type: PropertyRef = PropertyRef(
        "user_type",
        description=(
            "Type of Spacelift user: `human` when the run's `triggeredBy` field is an "
            "email address, otherwise `system`."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftUserToAccountRelProperties(CartographyRelProperties):
    """
    Properties for the RESOURCE relationship between a User and its Account.
    """

    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class SpaceliftUserToAccountRel(CartographyRelSchema):
    """A Spacelift account contains a user."""

    target_node_label: str = "SpaceliftAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("spacelift_account_id", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: SpaceliftUserToAccountRelProperties = (
        SpaceliftUserToAccountRelProperties()
    )


@dataclass(frozen=True)
class SpaceliftUserSchema(CartographyNodeSchema):
    """A Spacelift identity that triggered runs in one Spacelift account, with the UserAccount label."""

    label: str = "SpaceliftUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels(
        [USER_ACCOUNT]
    )  # UserAccount label is used for ontology mapping
    properties: SpaceliftUserNodeProperties = SpaceliftUserNodeProperties()
    sub_resource_relationship: SpaceliftUserToAccountRel = SpaceliftUserToAccountRel()
    other_relationships = None
