from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.core.relationships import CartographyRelProperties
from cartography.models.core.relationships import CartographyRelSchema
from cartography.models.core.relationships import LinkDirection
from cartography.models.core.relationships import make_source_node_matcher
from cartography.models.core.relationships import make_target_node_matcher
from cartography.models.core.relationships import OtherRelationships
from cartography.models.core.relationships import SourceNodeMatcher
from cartography.models.core.relationships import TargetNodeMatcher
from cartography.models.ontology.labels import COMPUTE_SERVICE


@dataclass(frozen=True)
class AzureContainerAppProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id", description="Full Azure resource ID of the container app."
    )
    name: PropertyRef = PropertyRef("name", description="Name of the container app.")
    location: PropertyRef = PropertyRef(
        "location", description="Azure region where the container app runs."
    )
    provisioning_state: PropertyRef = PropertyRef(
        "provisioning_state",
        description="Provisioning state of the container app, such as `Succeeded` or `Failed`.",
    )
    running_status: PropertyRef = PropertyRef(
        "running_status",
        description="Running status of the container app, such as `Running` or `Stopped`.",
    )
    environment_id: PropertyRef = PropertyRef(
        "environment_id",
        description="Resource ID of the Container Apps environment that hosts the app.",
    )
    environment_internal: PropertyRef = PropertyRef(
        "environment_internal",
        description="`True` when the hosting environment is only reachable from its virtual network. `None` when the environment is not a managed environment in the subscription.",
    )
    workload_profile_name: PropertyRef = PropertyRef(
        "workload_profile_name",
        description="Workload profile the app runs on.",
    )
    latest_revision_name: PropertyRef = PropertyRef(
        "latest_revision_name", description="Name of the latest revision."
    )
    latest_ready_revision_name: PropertyRef = PropertyRef(
        "latest_ready_revision_name",
        description="Name of the latest revision that is ready to serve traffic.",
    )
    ingress_external: PropertyRef = PropertyRef(
        "ingress_external",
        description="`True` when ingress accepts traffic from outside the Container Apps environment.",
    )
    ingress_fqdn: PropertyRef = PropertyRef(
        "ingress_fqdn",
        extra_index=True,
        description="Canonical hostname of the app's ingress endpoint.",
    )
    ingress_target_port: PropertyRef = PropertyRef(
        "ingress_target_port",
        description="Container port that ingress routes traffic to.",
    )
    ingress_transport: PropertyRef = PropertyRef(
        "ingress_transport",
        description="Ingress transport protocol as the API reports it: `Auto`, `Http`, `Http2` or `Tcp`.",
    )
    ingress_allow_insecure: PropertyRef = PropertyRef(
        "ingress_allow_insecure",
        description="`True` when ingress accepts plain HTTP instead of redirecting it to HTTPS.",
    )
    custom_domains: PropertyRef = PropertyRef(
        "custom_domains",
        description="Canonical custom hostnames bound to the app's ingress.",
    )
    outbound_ip_addresses: PropertyRef = PropertyRef(
        "outbound_ip_addresses",
        description="IP addresses the app uses for outbound traffic.",
    )
    identity_principal_ids: PropertyRef = PropertyRef(
        "identity_principal_ids",
        description="Object IDs of managed identity service principals assigned to the app.",
    )
    exposed_internet: PropertyRef = PropertyRef(
        "exposed_internet",
        set_by_analysis=True,
        extra_index=True,
        description="`True` when ingress is external and the environment is known to be reachable from outside its virtual network. `False` otherwise.",
    )  # Populated by the AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP analysis job.
    exposed_internet_type: PropertyRef = PropertyRef(
        "exposed_internet_type",
        set_by_analysis=True,
        extra_index=True,
        description="How it is exposed. Always `direct`.",
    )  # Populated by the AZURE_COMPUTE_ASSET_EXPOSURE_CONTAINER_APP analysis job.
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppToSubscriptionRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class AzureContainerAppToSubscriptionRel(CartographyRelSchema):
    """An Azure subscription contains the container app as a resource."""

    target_node_label: str = "AzureSubscription"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("AZURE_SUBSCRIPTION_ID", set_in_kwargs=True)},
    )
    direction: LinkDirection = LinkDirection.INWARD
    rel_label: str = "RESOURCE"
    properties: AzureContainerAppToSubscriptionRelProperties = (
        AzureContainerAppToSubscriptionRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppToServicePrincipalRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
# The app's managed identity surfaces in Entra as a service principal whose
# object id equals the identity's principalId.
class AzureContainerAppToServicePrincipalRel(CartographyRelSchema):
    """An Azure container app runs as one of its managed identities."""

    target_node_label: str = "EntraServicePrincipal"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("identity_principal_ids", one_to_many=True)},
    )
    direction: LinkDirection = LinkDirection.OUTWARD
    rel_label: str = "RUNS_AS"
    properties: AzureContainerAppToServicePrincipalRelProperties = (
        AzureContainerAppToServicePrincipalRelProperties()
    )


@dataclass(frozen=True)
class AzureContainerAppToRoleAssumesRelProperties(CartographyRelProperties):
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    _sub_resource_label: PropertyRef = PropertyRef(
        "_sub_resource_label", set_in_kwargs=True
    )
    _sub_resource_id: PropertyRef = PropertyRef("_sub_resource_id", set_in_kwargs=True)


@dataclass(frozen=True)
# Joins the identity principalId to AzureRoleAssignment -> AzureRoleDefinition,
# which only exists after the RBAC sync, so it loads as a MatchLink.
class AzureContainerAppToRoleAssumesMatchLink(CartographyRelSchema):
    """An Azure container app assumes a role assigned to its managed identity."""

    rel_label: str = "ASSUMES"
    direction: LinkDirection = LinkDirection.OUTWARD
    properties: AzureContainerAppToRoleAssumesRelProperties = (
        AzureContainerAppToRoleAssumesRelProperties()
    )
    target_node_label: str = "AzureRoleDefinition"
    target_node_matcher: TargetNodeMatcher = make_target_node_matcher(
        {"id": PropertyRef("role_definition_id")},
    )
    source_node_label: str = "AzureContainerApp"
    source_node_matcher: SourceNodeMatcher = make_source_node_matcher(
        {"id": PropertyRef("workload_id")},
    )


@dataclass(frozen=True)
class AzureContainerAppSchema(CartographyNodeSchema):
    """An application hosted by [Azure Container Apps](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps)."""

    label: str = "AzureContainerApp"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([COMPUTE_SERVICE])
    properties: AzureContainerAppProperties = AzureContainerAppProperties()
    sub_resource_relationship: AzureContainerAppToSubscriptionRel = (
        AzureContainerAppToSubscriptionRel()
    )
    other_relationships: OtherRelationships = OtherRelationships(
        [
            AzureContainerAppToServicePrincipalRel(),
        ],
    )
