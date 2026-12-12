from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class WorkdayTenantNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "Host and tenant name of the configured report URL, the tenant name being the path "
            "segment after `customreport2/`, such as `wd5-services1.myworkday.com/example` for "
            "`https://wd5-services1.myworkday.com/ccx/service/customreport2/example/ISU/directory`. "
            "If the URL has no `customreport2/` segment, the ID is the URL without its "
            "credentials, query, and fragment."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)


@dataclass(frozen=True)
class WorkdayTenantSchema(CartographyNodeSchema):
    """A Workday tenant whose report Cartography syncs. It owns the tenant's people and organizations."""

    label: str = "WorkdayTenant"
    properties: WorkdayTenantNodeProperties = WorkdayTenantNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
