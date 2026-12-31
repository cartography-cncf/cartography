from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class ZitadelInstanceNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef("id", description="ZITADEL instance ID.")
    name: PropertyRef = PropertyRef("name", description="Instance name.")
    version: PropertyRef = PropertyRef(
        "version", description="ZITADEL version that serves the instance."
    )
    primary_domain: PropertyRef = PropertyRef(
        "primary_domain", description="Primary custom domain of the instance."
    )
    url: PropertyRef = PropertyRef(
        "url", description="Base URL that Cartography used to reach the instance."
    )
    creation_date: PropertyRef = PropertyRef(
        "creation_date",
        description="RFC 3339 timestamp when the instance was created.",
    )
    change_date: PropertyRef = PropertyRef(
        "change_date",
        description="RFC 3339 timestamp when the instance last changed.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class ZitadelInstanceSchema(CartographyNodeSchema):
    """A ZITADEL instance, the tenant that holds organizations, users, and projects.

    One ZITADEL installation can serve several instances. Each Cartography sync
    covers the one instance that the configured URL resolves to.
    """

    label: str = "ZitadelInstance"
    properties: ZitadelInstanceNodeProperties = ZitadelInstanceNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
