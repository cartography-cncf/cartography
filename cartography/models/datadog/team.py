from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import MatchLinkSubResource
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class DatadogTeamNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Organization-scoped team ID.")
    provider_id: PropertyRef = PropertyRef(
        "provider_id",
        extra_index=True,
        description="Team ID returned by Datadog.",
    )
    name: PropertyRef = PropertyRef("name", extra_index=True, description="Team name.")
    handle: PropertyRef = PropertyRef(
        "handle",
        extra_index=True,
        description="Team handle, for example `example-team`.",
    )
    user_count: PropertyRef = PropertyRef(
        "user_count",
        description="Number of team members that Datadog reports.",
    )
    is_managed: PropertyRef = PropertyRef(
        "is_managed",
        description="Whether the team is managed outside Datadog, for example through SAML or SCIM.",
    )
    is_open_membership: PropertyRef = PropertyRef(
        "is_open_membership",
        description="Whether any user can join the team without an invitation.",
    )
    provisioned_by: PropertyRef = PropertyRef(
        "provisioned_by",
        description="How the team was created, for example `teams_api`, `teams_terraform`, or `teams_ui`.",
    )
    created_at: PropertyRef = PropertyRef(
        "created_at",
        description="Time that the team was created.",
    )
    modified_at: PropertyRef = PropertyRef(
        "modified_at",
        description="Time that the team was last modified.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DatadogTeamRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogOrganization)-[:RESOURCE]->(:DatadogTeam)
class DatadogTeamToOrganizationRel(CartographyRelSchema):
    """The organization contains the team."""

    target_node_label: str = "DatadogOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ORG_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DatadogTeamRelProperties = DatadogTeamRelProperties()


@dataclass(frozen=True)
# (:DatadogUser)-[:MEMBER_OF]->(:DatadogTeam)
class DatadogUserMemberOfTeamRel(CartographyRelSchema):
    """The user is a member of the team, including as a team admin."""

    target_node_label: str = "DatadogUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("member_node_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER_OF"
    properties: DatadogTeamRelProperties = DatadogTeamRelProperties()


@dataclass(frozen=True)
# (:DatadogServiceAccount)-[:MEMBER_OF]->(:DatadogTeam)
class DatadogServiceAccountMemberOfTeamRel(CartographyRelSchema):
    """The service account is a member of the team."""

    target_node_label: str = "DatadogServiceAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("member_node_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "MEMBER_OF"
    properties: DatadogTeamRelProperties = DatadogTeamRelProperties()


@dataclass(frozen=True)
# (:DatadogUser)-[:ADMIN_OF]->(:DatadogTeam)
class DatadogUserAdminOfTeamRel(CartographyRelSchema):
    """The user has the team admin role, which manages the team and its members."""

    target_node_label: str = "DatadogUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("admin_node_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "ADMIN_OF"
    properties: DatadogTeamRelProperties = DatadogTeamRelProperties()


@dataclass(frozen=True)
# (:DatadogServiceAccount)-[:ADMIN_OF]->(:DatadogTeam)
class DatadogServiceAccountAdminOfTeamRel(CartographyRelSchema):
    """The service account has the team admin role."""

    target_node_label: str = "DatadogServiceAccount"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("admin_node_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "ADMIN_OF"
    properties: DatadogTeamRelProperties = DatadogTeamRelProperties()


@dataclass(frozen=True)
class DatadogTeamSchema(CartographyNodeSchema):
    """A Datadog team, read from `GET /api/v2/team` and its memberships.

    Members link to the team with `MEMBER_OF`, and members with the team admin
    role also link with `ADMIN_OF`. Teams can own resources and receive
    access through restriction policies, which Cartography doesn't read.
    `HAS_SUBTEAM` represents a direct hierarchy link, not inherited membership.
    """

    label: str = "DatadogTeam"
    properties: DatadogTeamNodeProperties = DatadogTeamNodeProperties()
    sub_resource_relationship: DatadogTeamToOrganizationRel = (
        DatadogTeamToOrganizationRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DatadogUserMemberOfTeamRel(),
            DatadogServiceAccountMemberOfTeamRel(),
            DatadogUserAdminOfTeamRel(),
            DatadogServiceAccountAdminOfTeamRel(),
        ],
    )


@dataclass(frozen=True)
class DatadogTeamHasSubteamRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label",
        set_in_kwargs=True,
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)


@dataclass(frozen=True)
# (:DatadogTeam)-[:HAS_SUBTEAM]->(:DatadogTeam)
class DatadogTeamHasSubteamMatchLink(CartographyRelSchema):
    """The parent team directly contains the subteam.

    Read from `GET /api/v2/team-hierarchy-links`. The link is a direct
    hierarchy link, not inherited membership or effective access. Both teams
    must belong to the synced organization.
    """

    source_node_label: str = "DatadogTeam"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("parent_node_id")},
    )
    target_node_label: str = "DatadogTeam"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("child_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_SUBTEAM"
    properties: DatadogTeamHasSubteamRelProperties = (
        DatadogTeamHasSubteamRelProperties()
    )
    source_node_sub_resource: MatchLinkSubResource = MatchLinkSubResource(
        target_node_label="DatadogOrganization",
        target_node_matcher=make_target_node_matcher(
            {"id": PropertyRef("_sub_resource_id", set_in_kwargs=True)},
        ),
        direction=LinkDirection.INWARD,
        rel_label="RESOURCE",
    )
    target_node_sub_resource: MatchLinkSubResource = MatchLinkSubResource(
        target_node_label="DatadogOrganization",
        target_node_matcher=make_target_node_matcher(
            {"id": PropertyRef("_sub_resource_id", set_in_kwargs=True)},
        ),
        direction=LinkDirection.INWARD,
        rel_label="RESOURCE",
    )
