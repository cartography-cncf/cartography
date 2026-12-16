from dataclasses import dataclass

from cartography.models.core.common import PropertyRef
from cartography.models.core.nodes import CartographyNodeProperties
from cartography.models.core.nodes import CartographyNodeSchema
from cartography.models.core.nodes import ExtraNodeLabels
from cartography.models.ontology.labels import TENANT


@dataclass(frozen=True)
class SentryOrganizationNodeProperties(CartographyNodeProperties):
    id: PropertyRef = PropertyRef(
        "id",
        description="The API URL of the Sentry instance and the Sentry organization ID, such as `https://sentry.io/api/0/organizations/1`.",
    )
    sentry_id: PropertyRef = PropertyRef(
        "sentry_id",
        extra_index=True,
        description="The Sentry organization ID. Every self-hosted Sentry numbers organizations from 1.",
    )
    lastupdated: PropertyRef = PropertyRef("lastupdated", set_in_kwargs=True)
    name: PropertyRef = PropertyRef("name", description="Organization name.")
    slug: PropertyRef = PropertyRef(
        "slug",
        extra_index=True,
        description="URL-friendly organization identifier.",
    )
    status: PropertyRef = PropertyRef(
        "status",
        description="Current organization status.",
    )
    date_created: PropertyRef = PropertyRef(
        "date_created",
        description="ISO 8601 timestamp when the organization was created.",
    )
    require_2fa: PropertyRef = PropertyRef(
        "require2FA",
        extra_index=True,
        description="Whether the organization requires two-factor authentication.",
    )
    is_early_adopter: PropertyRef = PropertyRef(
        "isEarlyAdopter",
        description="Whether the organization is an early adopter.",
    )


@dataclass(frozen=True)
class SentryOrganizationSchema(CartographyNodeSchema):
    """A Sentry organization.

    The node ID includes the API URL of the Sentry instance, because self-hosted instances
    and sentry.io number their organizations, teams, members, projects and alert rules
    independently. Every other Sentry node ID starts with the ID of its organization.
    """

    label: str = "SentryOrganization"
    properties: SentryOrganizationNodeProperties = SentryOrganizationNodeProperties()
    extra_node_labels: ExtraNodeLabels = ExtraNodeLabels([TENANT])
