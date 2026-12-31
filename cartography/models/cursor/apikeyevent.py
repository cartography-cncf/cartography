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
class CursorAPIKeyEventNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Team ID and audit log event ID, joined by a slash.",
    )
    event_id: PropertyRef = PropertyRef(
        "event_id",
        extra_index=True,
        description="Cursor audit log event ID.",
    )
    event_type: PropertyRef = PropertyRef(
        "event_type",
        extra_index=True,
        description=(
            "What the event is about: `user_api_key` (personal key), `team_api_key` "
            "(team key), `api_key` (service account key), or `service_account`."
        ),
    )
    action: PropertyRef = PropertyRef(
        "action",
        description=(
            "What happened. Personal and team keys report `create` and `revoke`, "
            "service account keys `create`, `rotate`, and `update_repo_scope`, and "
            "service accounts `create` and `archive`."
        ),
    )
    timestamp: PropertyRef = PropertyRef(
        "timestamp",
        extra_index=True,
        description="When the event happened, in UTC.",
    )
    actor: PropertyRef = PropertyRef(
        "actor",
        description=(
            "Who performed the action, as recorded at the time: a member's email, or "
            "a value such as `Api Key: <name>` for a key that isn't tied to a user."
        ),
    )
    ip_address: PropertyRef = PropertyRef(
        "ip_address",
        description="Client IP address of the request.",
    )
    application_type: PropertyRef = PropertyRef(
        "application_type",
        description="Product surface: `cursor` or `grok_bot`. Null when Cursor can't determine it.",
    )
    api_key_id: PropertyRef = PropertyRef(
        "api_key_id",
        description="ID of the key. Null for older events of personal and team keys.",
    )
    api_key_name: PropertyRef = PropertyRef(
        "api_key_name",
        description="Name of the key. Null when Cursor doesn't report it, as in older events.",
    )
    api_key_expires_at: PropertyRef = PropertyRef(
        "api_key_expires_at",
        description=(
            "When the key expires, in UTC. Null when Cursor doesn't report it, for "
            "example for a legacy key without an expiry."
        ),
    )
    service_account_id: PropertyRef = PropertyRef(
        "service_account_id",
        description="ID of the service account. Null for personal and team keys.",
    )
    service_account_name: PropertyRef = PropertyRef(
        "service_account_name",
        description="Name of the service account. Null for personal and team keys.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class CursorAPIKeyEventToTeamRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:CursorTeam)-[:RESOURCE]->(:CursorAPIKeyEvent)
class CursorAPIKeyEventToTeamRel(CartographyRelSchema):
    """The event belongs to the team's audit log."""

    target_node_label: str = "CursorTeam"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("TEAM_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: CursorAPIKeyEventToTeamRelProperties = (
        CursorAPIKeyEventToTeamRelProperties()
    )


@dataclass(frozen=True)
class CursorAPIKeyEventToUserRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# (:CursorUser)-[:PERFORMED]->(:CursorAPIKeyEvent)
class CursorAPIKeyEventToUserRel(CartographyRelSchema):
    """
    The user performed the action. Cartography matches the event's actor to the
    team's users by user ID, or by email for an older event without a user ID. An
    older event has no user when two users share that email.
    """

    target_node_label: str = "CursorUser"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("user_node_id")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "PERFORMED"
    properties: CursorAPIKeyEventToUserRelProperties = (
        CursorAPIKeyEventToUserRelProperties()
    )


@dataclass(frozen=True)
class CursorAPIKeyEventSchema(CartographyNodeSchema):
    """
    A change to an API key or service account in the last 365 days, from the
    Cursor audit log.

    An event isn't a key. Cursor has no API that lists keys, and older events for
    personal and team keys don't say which key they are about, so a `create` event
    doesn't show whether that key still exists. Cleanup removes events older than
    365 days.
    """

    label: str = "CursorAPIKeyEvent"
    properties: CursorAPIKeyEventNodeProperties = CursorAPIKeyEventNodeProperties()
    sub_resource_relationship: CursorAPIKeyEventToTeamRel = CursorAPIKeyEventToTeamRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [CursorAPIKeyEventToUserRel()],
    )
