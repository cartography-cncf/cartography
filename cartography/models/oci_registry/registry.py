from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema


@dataclass(frozen=True)
class OCIRegistryNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="Registry host, with the port when the URL names one, such as `registry.example.com:5000`.",
    )
    url: PropertyRef = PropertyRef(
        "url",
        description="Base URL that Cartography calls the registry's distribution API on.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class OCIRegistrySchema(CartographyNodeSchema):
    """
    A container registry that implements the OCI Distribution Specification,
    such as CNCF Distribution, Harbor, Zot, or Nexus. Each sync covers one
    registry, so this node is the scope that its repositories, tags, images,
    and layers are cleaned up under.
    """

    label: str = "OCIRegistry"
    properties: OCIRegistryNodeProperties = OCIRegistryNodeProperties()
