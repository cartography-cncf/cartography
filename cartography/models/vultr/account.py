from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class VultrAccountNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description=(
            "The configured `--vultr-account-id`, or else the email address of "
            "the Vultr account. The Vultr API exposes no account ID of its own."
        ),
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef("name", description="Account holder name.")
    email: PropertyRef = PropertyRef(
        "email",
        extra_index=True,
        description=(
            "Email address of the Vultr account. Null when the API key may not "
            "read the account details."
        ),
    )
    acls: PropertyRef = PropertyRef(
        "acls",
        description=(
            "Access-control permissions of the user whose API key ran the sync, "
            "for example `subscriptions_view`."
        ),
    )


@dataclass(frozen=True)
class VultrAccountSchema(CartographyNodeSchema):
    """A Vultr account, the tenant that owns every other Vultr resource."""

    label: str = "VultrAccount"
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
    properties: VultrAccountNodeProperties = VultrAccountNodeProperties()
