from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.devin.relationships import DevinEnterpriseResourceRel
from cartography.models.ontology.labels import SERVICE_ACCOUNT
from cartography.models.ontology.labels import USER_ACCOUNT


@dataclass(frozen=True)
class DevinUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    user_id: PropertyRef = PropertyRef(
        "user_id", extra_index=True, description="Devin user ID."
    )
    name: PropertyRef = PropertyRef("name", description="User display name.")
    email: PropertyRef = PropertyRef(
        "email", extra_index=True, description="User email address."
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinUserSchema(CartographyNodeSchema):
    """A human user listed directly or through an IdP group in the enterprise or an organization."""

    label: str = "DevinUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([USER_ACCOUNT])
    properties: DevinUserNodeProperties = DevinUserNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()


@dataclass(frozen=True)
class DevinServiceUserNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="Enterprise-scoped graph ID.")
    service_user_id: PropertyRef = PropertyRef(
        "service_user_id", extra_index=True, description="Devin service user ID."
    )
    name: PropertyRef = PropertyRef("name", description="Service user name.")
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class DevinServiceUserSchema(CartographyNodeSchema):
    """An active service user in the enterprise or an organization."""

    label: str = "DevinServiceUser"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([SERVICE_ACCOUNT])
    properties: DevinServiceUserNodeProperties = DevinServiceUserNodeProperties()
    sub_resource_relationship: DevinEnterpriseResourceRel = DevinEnterpriseResourceRel()
