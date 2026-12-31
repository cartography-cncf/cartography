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
class DatadogAuthNMappingNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Organization-scoped AuthN mapping ID.",
    )
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="AuthN mapping ID returned by Datadog.",
    )
    resource_type: PropertyRef = PropertyRef(
        "resource_type",
        description="What the mapping assigns: `role` or `team`.",
    )
    attribute_key: PropertyRef = PropertyRef(
        "attribute_key",
        description="Identity provider attribute that the mapping matches, for example `member-of`.",
    )
    attribute_value: PropertyRef = PropertyRef(
        "attribute_value",
        extra_index=True,
        description="Attribute value that the mapping matches, for example an identity provider group name.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that the mapping was created.",
    )
    modified_at: PropertyRef = PropertyRef(
        "modified_at",
        description="Time that the mapping was last modified.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogAuthNMappingRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogOrganization)-[:RESOURCE]->(:DatadogAuthNMapping)
class DatadogAuthNMappingToOrganizationRel(CartographyRelSchema):
    """The organization contains the mapping."""

    target_node_label: str = "DatadogOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DatadogAuthNMappingRelProperties = DatadogAuthNMappingRelProperties()


@dataclass(frozen=True)
# (:DatadogAuthNMapping)-[:ASSIGNS]->(:DatadogRole)
class DatadogAuthNMappingToRoleRel(CartographyRelSchema):
    """Users whose identity provider attribute matches the mapping get the role."""

    target_node_label: str = "DatadogRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ASSIGNS"
    properties: DatadogAuthNMappingRelProperties = DatadogAuthNMappingRelProperties()


@dataclass(frozen=True)
# (:DatadogAuthNMapping)-[:ASSIGNS]->(:DatadogTeam)
class DatadogAuthNMappingToTeamRel(CartographyRelSchema):
    """Users whose identity provider attribute matches the mapping join the team."""

    target_node_label: str = "DatadogTeam"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("team_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "ASSIGNS"
    properties: DatadogAuthNMappingRelProperties = DatadogAuthNMappingRelProperties()


@dataclass(frozen=True)
class DatadogAuthNMappingSchema(CartographyNodeSchema):
    """A SAML AuthN mapping, read from `GET /api/v2/authn_mappings`.

    A mapping assigns a role or a team to users whose identity provider
    assertion carries a matching attribute. Cartography reads both role and
    team mappings.
    """

    label: str = "DatadogAuthNMapping"
    properties: DatadogAuthNMappingNodeProperties = DatadogAuthNMappingNodeProperties()
    sub_resource_relationship: DatadogAuthNMappingToOrganizationRel = (
        DatadogAuthNMappingToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [DatadogAuthNMappingToRoleRel(), DatadogAuthNMappingToTeamRel()],
    )
