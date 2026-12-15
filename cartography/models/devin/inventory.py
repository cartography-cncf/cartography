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
class DevinNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinEnterpriseResourceRel(CartographyRelSchema):
    """The enterprise owns this inventory record and scopes its cleanup."""

    target_node_label: str = "DevinEnterprise"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("ENTERPRISE_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinOrganizationContainsRel(CartographyRelSchema):
    """The organization is the scope of this membership or grant."""

    target_node_label: str = "DevinOrganization"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("organization_key")},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "HAS_RECORD"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinAssignedRoleRel(CartographyRelSchema):
    """A role reported for this membership or IdP group in its scope."""

    target_node_label: str = "DevinRole"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_keys", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "HAS_ROLE"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinViaIdpGroupRel(CartographyRelSchema):
    """The IdP group that supplied this inherited membership."""

    target_node_label: str = "DevinIdpGroup"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("group_key")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "VIA_IDP_GROUP"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinUsesConnectionRel(CartographyRelSchema):
    """The repository or grant belongs to this Git connection."""

    target_node_label: str = "DevinGitConnection"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("connection_key")},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "USES_GIT_CONNECTION"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinGrantsRepositoryRel(CartographyRelSchema):
    """An exact repository grant, matched by connection and repository path."""

    target_node_label: str = "DevinRepository"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {
            "connection_key": PropertyRef("connection_key"),
            "repo_path": PropertyRef("repo_path"),
        },
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "GRANTS_REPOSITORY"
    properties: DevinRelProperties = DevinRelProperties()


@dataclass(frozen=True)
class DevinEnterpriseSchema(CartographyNodeSchema):
    """A configured enterprise; stale inventory is removed only after all reads succeed."""

    label: str = "DevinEnterprise"
    properties: DevinNodeProperties = DevinNodeProperties()


@dataclass(frozen=True)
class DevinOrganizationProperties(DevinNodeProperties):
    org_id: PropertyRef = PropertyRef(
        "org_id", extra_index=True, description="Devin organization ID."
    )
    name: PropertyRef = PropertyRef("name", description="Organization name.")


@dataclass(frozen=True)
class DevinOrganizationSchema(CartographyNodeSchema):
    """A Devin organization in the enterprise."""

    label: str = "DevinOrganization"
    properties: DevinOrganizationProperties = DevinOrganizationProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()


@dataclass(frozen=True)
class DevinRoleProperties(DevinNodeProperties):
    role_id: PropertyRef = PropertyRef(
        "role_id", extra_index=True, description="Devin role ID."
    )
    role_type: PropertyRef = PropertyRef(
        "role_type", description="Role scope: `enterprise` or `org`."
    )
    name: PropertyRef = PropertyRef("role_name", description="Role name.")
    is_default: PropertyRef = PropertyRef(
        "is_default", description="Whether this is the default member role of its type."
    )


@dataclass(frozen=True)
class DevinRoleSchema(CartographyNodeSchema):
    """A catalog role, not an enumeration of its underlying permissions."""

    label: str = "DevinRole"
    properties: DevinRoleProperties = DevinRoleProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()


@dataclass(frozen=True)
class DevinMembershipProperties(DevinNodeProperties):
    principal_id: PropertyRef = PropertyRef(
        "principal_id", extra_index=True, description="Devin user or service user ID."
    )
    name: PropertyRef = PropertyRef("name", description="Principal display name.")
    email: PropertyRef = PropertyRef(
        "email", description="Email reported for a human user."
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization ID; absent for enterprise membership."
    )
    source: PropertyRef = PropertyRef(
        "source", description="Membership source: `direct`, `idp`, or `service_user`."
    )
    group_name: PropertyRef = PropertyRef(
        "group_name", description="Name of the group that supplied this IdP membership."
    )


@dataclass(frozen=True)
class DevinMembershipSchema(CartographyNodeSchema):
    """Membership per principal, scope, and source, further split by group for IdP roles."""

    label: str = "DevinMembership"
    properties: DevinMembershipProperties = DevinMembershipProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [DevinOrganizationContainsRel(), DevinAssignedRoleRel(), DevinViaIdpGroupRel()],
    )


@dataclass(frozen=True)
class DevinIdpGroupProperties(DevinNodeProperties):
    name: PropertyRef = PropertyRef(
        "idp_group_name", description="IdP group name reported by Devin."
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization ID; absent for enterprise-level groups."
    )


@dataclass(frozen=True)
class DevinIdpGroupSchema(CartographyNodeSchema):
    """An IdP group and its configured roles in one scope."""

    label: str = "DevinIdpGroup"
    properties: DevinIdpGroupProperties = DevinIdpGroupProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [DevinOrganizationContainsRel(), DevinAssignedRoleRel()],
    )


@dataclass(frozen=True)
class DevinGitConnectionProperties(DevinNodeProperties):
    git_connection_id: PropertyRef = PropertyRef(
        "git_connection_id", extra_index=True, description="Devin Git connection ID."
    )
    name: PropertyRef = PropertyRef("name", description="Connection display name.")
    host: PropertyRef = PropertyRef("host", description="Git provider host.")
    git_provider_type: PropertyRef = PropertyRef(
        "git_provider_type", description="Provider and connection type."
    )


@dataclass(frozen=True)
class DevinGitConnectionSchema(CartographyNodeSchema):
    """A Git connection in the Devin enterprise."""

    label: str = "DevinGitConnection"
    properties: DevinGitConnectionProperties = DevinGitConnectionProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()


@dataclass(frozen=True)
class DevinRepositoryProperties(DevinNodeProperties):
    provider_repository_id: PropertyRef = PropertyRef(
        "provider_repository_id",
        extra_index=True,
        description="Repository ID from the Git provider.",
    )
    connection_key: PropertyRef = PropertyRef(
        "connection_key", description="Enterprise-scoped Git connection graph ID."
    )
    repo_path: PropertyRef = PropertyRef(
        "repo_path", description="Repository path within the Git connection."
    )
    repo_full_name: PropertyRef = PropertyRef(
        "repo_full_name", description="Devin's full repository identifier."
    )


@dataclass(frozen=True)
class DevinRepositorySchema(CartographyNodeSchema):
    """A repository visible through one Git connection, not proof of an organization grant."""

    label: str = "DevinRepository"
    properties: DevinRepositoryProperties = DevinRepositoryProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [DevinUsesConnectionRel()]
    )


@dataclass(frozen=True)
class DevinRepositoryGrantProperties(DevinNodeProperties):
    git_permission_id: PropertyRef = PropertyRef(
        "git_permission_id", extra_index=True, description="Devin Git permission ID."
    )
    org_id: PropertyRef = PropertyRef(
        "org_id", description="Organization receiving the grant."
    )
    git_connection_id: PropertyRef = PropertyRef(
        "git_connection_id", description="Devin Git connection ID named by the grant."
    )
    repo_path: PropertyRef = PropertyRef(
        "repo_path", description="Path for a repository-specific grant."
    )
    group_prefix: PropertyRef = PropertyRef(
        "group_prefix", description="Group prefix for a group grant."
    )
    prefix_path: PropertyRef = PropertyRef(
        "prefix_path", description="Path prefix reported by Devin."
    )
    depot_path: PropertyRef = PropertyRef(
        "depot_path", description="Depot path reported by Devin."
    )
    read_only: PropertyRef = PropertyRef(
        "read_only",
        description="True for read-only, false for write-enabled, and absent if unreported.",
    )


@dataclass(frozen=True)
class DevinRepositoryGrantSchema(CartographyNodeSchema):
    """A configured organization grant; prefix and depot grants aren't expanded into effective access."""

    label: str = "DevinRepositoryGrant"
    properties: DevinRepositoryGrantProperties = DevinRepositoryGrantProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
    other_relationships: OtherRelationships = OtherRelationships(
        [
            DevinOrganizationContainsRel(),
            DevinUsesConnectionRel(),
            DevinGrantsRepositoryRel(),
        ],
    )
