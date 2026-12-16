from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class ZitadelAuthorizationRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    authorization_id: PropertyRef = PropertyRef(
        "authorization_id", description="ZITADEL authorization ID."
    )
    organization_id: PropertyRef = PropertyRef(
        "organization_id",
        description="ID of the organization that the authorization was granted in.",
    )
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)


@dataclass(frozen=True)
# (:ZitadelUser)-[:HAS_ROLE]->(:ZitadelProjectRole)
class ZitadelUserToProjectRoleMatchLink(CartographyRelSchema):
    """An active ZITADEL authorization gives the user this project role."""

    source_node_label: str = "ZitadelUser"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("user_node_id")},
    )
    target_node_label: str = "ZitadelProjectRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_node_id")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE"
    properties: ZitadelAuthorizationRelProperties = ZitadelAuthorizationRelProperties()


@dataclass(frozen=True)
# (:ZitadelServiceUser)-[:HAS_ROLE]->(:ZitadelProjectRole)
class ZitadelServiceUserToProjectRoleMatchLink(ZitadelUserToProjectRoleMatchLink):
    """An active ZITADEL authorization gives the service user this project role."""

    source_node_label: str = "ZitadelServiceUser"
