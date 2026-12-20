from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import TargetNodeMatcher


@dataclass(frozen=True)
class AWSPrincipalToPermissionsBoundaryRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AWSPrincipalToPermissionsBoundaryRel(CartographyRelSchema):
    """
    Links an IAM user or role to the managed policy set as its permissions boundary.

    A permissions boundary sets the maximum permissions that the identity-based
    policies of the principal can grant, and grants no permission itself. This is
    why the edge is not `POLICY`: queries that read `POLICY` to find what a
    principal can do must not count a boundary as a grant.

    Cartography reads boundaries from `GetAccountAuthorizationDetails`. When that
    call is denied (`AccessDenied`), the sync keeps the edges and the `permissions_boundary_arn`
    values that an earlier sync loaded, so a boundary set or removed since then
    shows only after a sync that can call the API. When the boundary document
    can't be read, the edge and the policy still load, and the policy keeps the
    statements that an earlier sync loaded. When the document is read, the sync
    removes the statements that earlier syncs loaded but that the document no
    longer has.

    The sync reads only the boundary policies that a user or role in the account
    uses. When no principal uses a policy as its boundary anymore, the sync stops
    reading it, so its statements stay as last loaded.

    A missing edge on a principal that no sync has read with
    `GetAccountAuthorizationDetails` means that its boundary is unknown, not that
    it has none.
    """

    target_node_label: str = "AWSPolicy"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("permissions_boundary_arn")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_PERMISSIONS_BOUNDARY"
    properties: AWSPrincipalToPermissionsBoundaryRelProperties = (
        AWSPrincipalToPermissionsBoundaryRelProperties()
    )
